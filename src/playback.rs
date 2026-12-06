use crossterm::{
    event::{self, Event, KeyCode, KeyModifiers},
    terminal::{disable_raw_mode, enable_raw_mode, EnterAlternateScreen, LeaveAlternateScreen},
    ExecutableCommand,
};
use serde_json::{json, Value};
use std::fs;
use std::io::{stdout, Write};
use std::path::PathBuf;
use std::process::Stdio;
use std::time::Duration;
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use tokio::net::UnixStream;
use tokio::process::{Child, Command};

use crate::detector::{HardwareCapabilities, TerminalCapabilities};
use crate::youtube::{select_stream, ResolvedMedia, SelectedStream};

const HELP_OSD: &str = "Controls: [Space] Pause  [Left/Right] Seek ±5s  [Up/Down] Vol ±5%  [M] Mute  [S] Subtitles  [R] Cycle Res  [H] Help  [Q / Ctrl+C] Back";

pub struct MpvProcess {
    child: Child,
    sock_dir: PathBuf,
    pub sock_path: PathBuf,
    ipc: Option<UnixStream>,
    req_id: u64,
}

impl MpvProcess {
    pub async fn spawn(
        stream: &SelectedStream,
        hw: &HardwareCapabilities,
        term: &TerminalCapabilities,
        title: &str,
        volume: u32,
        sub_url: Option<&str>,
        start_pos: f64,
    ) -> Result<Self, String> {
        let sock_dir = std::env::temp_dir().join(format!(
            "termtube_mpv_{}_{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .map(|d| d.as_millis())
                .unwrap_or(0)
        ));
        fs::create_dir_all(&sock_dir).map_err(|e| format!("Failed to create sock dir: {e}"))?;
        let sock_path = sock_dir.join("ipc.sock");

        let primary_url = if stream.audio_only {
            stream
                .audio_url
                .as_deref()
                .ok_or("Audio stream URL missing")?
        } else {
            stream
                .video_url
                .as_deref()
                .ok_or("Video stream URL missing")?
        };

        let mut cmd = Command::new("mpv");
        cmd.args([
            "--no-config".to_string(),
            format!("--input-ipc-server={}", sock_path.display()),
            "--no-input-terminal".to_string(),
            "--keep-open=no".to_string(),
            "--alang=en,eng,und".to_string(),
            "--demuxer-max-bytes=32MiB".to_string(),
            "--demuxer-max-back-bytes=16MiB".to_string(),
            format!("--volume={}", volume.min(150)),
            format!("--force-media-title={title}"),
        ]);

        if start_pos > 1.0 {
            cmd.arg(format!("--start={start_pos:.1}"));
        }

        if stream.audio_only {
            cmd.args(["--no-video", "--vid=no"]);
            cmd.stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null());
        } else {
            if !term.kitty_graphics {
                return Err(format!(
                    "Terminal '{}' does not support Kitty graphics. Use Audio-Only [a] or Kitty.",
                    term.terminal_name
                ));
            }
            cmd.args([
                "--vo=kitty".to_string(),
                "--profile=sw-fast".to_string(),
                "--framedrop=vo".to_string(),
                "--zimg-threads=2".to_string(),
                format!(
                    "--vo-kitty-use-shm={}",
                    if term.kitty_shm { "yes" } else { "no" }
                ),
                "--vo-kitty-alt-screen=yes".to_string(),
                format!("--vo-kitty-cols={}", term.cols.max(1)),
                format!("--vo-kitty-rows={}", term.rows.max(1)),
                format!("--hwdec={}", hw.preferred_hwdec()),
                "--hwdec-software-fallback=yes".to_string(),
            ]);

            if !term.kitty_shm {
                cmd.arg("--vf=fps=20");
                let w_cap = if term.width_px > 0 {
                    term.width_px.min(640)
                } else {
                    640
                };
                let h_cap = if term.height_px > 0 {
                    term.height_px.min(360)
                } else {
                    360
                };
                cmd.args([
                    format!("--vo-kitty-width={w_cap}"),
                    format!("--vo-kitty-height={h_cap}"),
                ]);
            } else if term.width_px > 0 && term.height_px > 0 {
                cmd.args([
                    format!("--vo-kitty-width={}", term.width_px),
                    format!("--vo-kitty-height={}", term.height_px),
                ]);
            }

            if let Some(aurl) = &stream.audio_url {
                cmd.arg(format!("--audio-file={aurl}"));
            }
            if let Some(surl) = sub_url {
                cmd.arg(format!("--sub-file={surl}"));
            }
            cmd.stdin(Stdio::null());
        }

        cmd.arg(primary_url);

        // Guarantee kernel sends SIGKILL to mpv if termtube dies (terminal closed, SIGHUP, SIGKILL)
        unsafe {
            cmd.pre_exec(|| {
                libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL);
                Ok(())
            });
        }

        let child = cmd
            .spawn()
            .map_err(|e| format!("Failed to spawn mpv: {e}"))?;

        let mut proc = Self {
            child,
            sock_dir,
            sock_path,
            ipc: None,
            req_id: 0,
        };

        proc.connect_ipc().await;
        Ok(proc)
    }

    async fn connect_ipc(&mut self) {
        for _ in 0..80 {
            if self.sock_path.exists() {
                if let Ok(stream) = UnixStream::connect(&self.sock_path).await {
                    self.ipc = Some(stream);
                    return;
                }
            }
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
    }

    pub async fn command(&mut self, args: Value) -> Option<Value> {
        let stream = self.ipc.as_mut()?;
        self.req_id += 1;
        let id = self.req_id;
        let payload = json!({ "command": args, "request_id": id });
        let mut line = serde_json::to_vec(&payload).ok()?;
        line.push(b'\n');
        if stream.write_all(&line).await.is_err() {
            return None;
        }

        let mut reader = BufReader::new(stream);
        let deadline = tokio::time::Instant::now() + Duration::from_millis(400);
        loop {
            let mut buf = String::new();
            match tokio::time::timeout_at(deadline, reader.read_line(&mut buf)).await {
                Ok(Ok(n)) if n > 0 => {
                    if let Ok(v) = serde_json::from_str::<Value>(&buf) {
                        if v.get("request_id").and_then(|x| x.as_u64()) == Some(id) {
                            return v.get("data").cloned();
                        }
                    }
                }
                _ => return None,
            }
        }
    }

    pub async fn show_osd(&mut self, text: &str, ms: u32) {
        let _ = self.command(json!(["show-text", text, ms])).await;
    }

    pub async fn get_time_pos(&mut self) -> f64 {
        self.command(json!(["get_property", "time-pos"]))
            .await
            .and_then(|v| v.as_f64())
            .unwrap_or(0.0)
    }

    pub async fn get_duration(&mut self) -> f64 {
        self.command(json!(["get_property", "duration"]))
            .await
            .and_then(|v| v.as_f64())
            .unwrap_or(0.0)
    }

    pub fn is_running(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }

    pub async fn force_kill(&mut self) {
        self.ipc = None;
        let _ = self.child.kill().await;
        let _ = self.child.wait().await;
        let _ = fs::remove_dir_all(&self.sock_dir);
    }
}

impl Drop for MpvProcess {
    fn drop(&mut self) {
        let _ = self.child.start_kill();
        let _ = fs::remove_dir_all(&self.sock_dir);
    }
}

pub fn cleanup_kitty_graphics() {
    let mut out = stdout();
    let _ = out.write_all(b"\x1b_Ga=d,d=A,q=2;\x1b\\\x1b[0m\x1b[?25h");
    let _ = out.flush();
}

pub async fn run_video_playback(
    media: &ResolvedMedia,
    initial_height: Option<u32>,
    hw: &HardwareCapabilities,
    term: &TerminalCapabilities,
    volume: &mut u32,
) -> Result<(), String> {
    // Suspend Ratatui TUI cleanly
    let _ = disable_raw_mode();
    let _ = stdout().execute(LeaveAlternateScreen);
    cleanup_kitty_graphics();

    let heights = media.available_heights();
    let mut current_height = initial_height;
    let mut start_pos = 0.0;
    let mut sub_idx: Option<usize> = None;
    let mut result = Ok(());

    'outer: loop {
        let sub_url = sub_idx.and_then(|i| media.subtitles.get(i)).map(|s| s.url.as_str());
        let stream = select_stream(media, current_height, hw, false, !term.kitty_shm)?;
        let mut mpv = MpvProcess::spawn(
            &stream,
            hw,
            term,
            &media.title,
            *volume,
            sub_url,
            start_pos,
        )
        .await?;

        mpv.show_osd(
            &format!(
                "{} [{}p {}] — Press H for help, Q/Ctrl+C to exit",
                media.title,
                stream.height.unwrap_or(0),
                stream.vcodec
            ),
            2500,
        )
        .await;

        let _ = enable_raw_mode();
        let mut paused = false;

        loop {
            if !mpv.is_running() {
                break;
            }
            if event::poll(Duration::from_millis(30)).unwrap_or(false) {
                if let Ok(Event::Key(key)) = event::read() {
                    let ctrl_c = key.code == KeyCode::Char('c')
                        && key.modifiers.contains(KeyModifiers::CONTROL);
                    if ctrl_c || matches!(key.code, KeyCode::Char('q' | 'Q')) {
                        mpv.force_kill().await;
                        break 'outer;
                    }
                    match key.code {
                        KeyCode::Char(' ') => {
                            let _ = mpv.command(json!(["cycle", "pause"])).await;
                            paused = !paused;
                            mpv.show_osd(if paused { "Paused" } else { "Playing" }, 1000)
                                .await;
                        }
                        KeyCode::Right => {
                            let _ = mpv.command(json!(["seek", 5, "relative"])).await;
                        }
                        KeyCode::Left => {
                            let _ = mpv.command(json!(["seek", -5, "relative"])).await;
                        }
                        KeyCode::Up => {
                            *volume = (*volume + 5).min(150);
                            let _ = mpv.command(json!(["set_property", "volume", *volume])).await;
                            mpv.show_osd(&format!("Volume: {}%", *volume), 1000).await;
                        }
                        KeyCode::Down => {
                            *volume = volume.saturating_sub(5);
                            let _ = mpv.command(json!(["set_property", "volume", *volume])).await;
                            mpv.show_osd(&format!("Volume: {}%", *volume), 1000).await;
                        }
                        KeyCode::Char('m' | 'M') => {
                            let _ = mpv.command(json!(["cycle", "mute"])).await;
                            mpv.show_osd("Toggled Mute", 1000).await;
                        }
                        KeyCode::Char('h' | 'H') => {
                            mpv.show_osd(HELP_OSD, 4000).await;
                        }
                        KeyCode::Char('s' | 'S') => {
                            if media.subtitles.is_empty() {
                                mpv.show_osd("No subtitles available", 1500).await;
                            } else {
                                sub_idx = match sub_idx {
                                    None => Some(0),
                                    Some(i) if i + 1 < media.subtitles.len() => Some(i + 1),
                                    Some(_) => None,
                                };
                                match sub_idx {
                                    None => {
                                        let _ = mpv.command(json!(["set_property", "sid", "no"])).await;
                                        mpv.show_osd("Subtitles: Off", 1500).await;
                                    }
                                    Some(i) => {
                                        let tr = &media.subtitles[i];
                                        let _ = mpv
                                            .command(json!(["sub-add", tr.url, "select", tr.name, tr.lang]))
                                            .await;
                                        mpv.show_osd(&format!("Subtitles: {}", tr.name), 1500).await;
                                    }
                                }
                            }
                        }
                        KeyCode::Char('r' | 'R') => {
                            if !heights.is_empty() {
                                current_height = match current_height {
                                    Some(ch) => {
                                        if let Some(pos) = heights.iter().position(|&h| h == ch) {
                                            Some(heights[(pos + 1) % heights.len()])
                                        } else {
                                            Some(heights[0])
                                        }
                                    }
                                    None => Some(heights[0]),
                                };
                                start_pos = mpv.get_time_pos().await;
                                mpv.show_osd(
                                    &format!("Switching to {}p...", current_height.unwrap_or(480)),
                                    1200,
                                )
                                .await;
                                mpv.force_kill().await;
                                continue 'outer;
                            }
                        }
                        _ => {}
                    }
                }
            } else {
                tokio::time::sleep(Duration::from_millis(20)).await;
            }
        }

        // Normal EOF or exit
        let status = mpv.child.wait().await;
        mpv.force_kill().await;
        if let Ok(st) = status {
            if !st.success() {
                result = Err(format!("mpv exited with status {st}"));
            }
        }
        break;
    }

    let _ = disable_raw_mode();
    cleanup_kitty_graphics();
    let _ = stdout().execute(EnterAlternateScreen);
    let _ = enable_raw_mode();
    result
}
