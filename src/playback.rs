use crossterm::{
    event::{self, Event, KeyCode, KeyModifiers},
    terminal::{disable_raw_mode, enable_raw_mode},
};
use serde_json::{json, Value};
use std::fs;
use std::io::{stdout, Write};
use std::path::PathBuf;
use std::process::Stdio;
use std::sync::Mutex;
use std::time::Duration;

static STDOUT_LOCK: Mutex<()> = Mutex::new(());
use tokio::io::{AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader};
use tokio::net::UnixStream;
use tokio::process::{Child, ChildStdout, Command};

use crate::detector::{get_terminal_dimensions, HardwareCapabilities, TerminalCapabilities};
use crate::youtube::{format_duration, select_stream, ResolvedMedia, SelectedStream};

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
            "--really-quiet".to_string(),
            "--msg-level=all=no".to_string(),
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
            let (cols, rows, width_px, height_px) = get_terminal_dimensions();
            let video_rows = rows.saturating_sub(2).max(4);
            let video_h_px = if height_px > 0 && rows > 0 {
                ((height_px as u32 * video_rows as u32) / rows as u32) as u16
            } else {
                0
            };

            cmd.args([
                "--vo=kitty".to_string(),
                "--profile=sw-fast".to_string(),
                "--framedrop=vo".to_string(),
                "--zimg-threads=2".to_string(),
                format!(
                    "--vo-kitty-use-shm={}",
                    if term.kitty_shm { "yes" } else { "no" }
                ),
                "--vo-kitty-alt-screen=no".to_string(),
                "--vo-kitty-config-clear=no".to_string(),
                "--vo-kitty-left=1".to_string(),
                "--vo-kitty-top=1".to_string(),
                format!("--vo-kitty-cols={}", cols.max(1)),
                format!("--vo-kitty-rows={video_rows}"),
                format!("--hwdec={}", hw.preferred_hwdec()),
                "--hwdec-software-fallback=yes".to_string(),
            ]);

            let (target_w, target_h) = compute_kitty_render_dims(
                stream.height.unwrap_or(480),
                width_px,
                video_h_px,
            );

            if !term.kitty_shm {
                cmd.arg("--vf=fps=24");
            }
            cmd.args([
                format!("--vo-kitty-width={target_w}"),
                format!("--vo-kitty-height={target_h}"),
            ]);

            if let Some(aurl) = &stream.audio_url {
                cmd.arg(format!("--audio-file={aurl}"));
            }
            if let Some(surl) = sub_url {
                cmd.arg(format!("--sub-file={surl}"));
            }
            cmd.stdin(Stdio::null())
                .stdout(Stdio::piped())
                .stderr(Stdio::null());
        }

        cmd.arg(primary_url);

        // Guarantee kernel sends SIGKILL to mpv if termtube dies (terminal closed, SIGHUP, SIGKILL)
        unsafe {
            cmd.pre_exec(|| {
                libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL);
                Ok(())
            });
        }

        let mut child = cmd
            .spawn()
            .map_err(|e| format!("Failed to spawn mpv: {e}"))?;

        if !stream.audio_only {
            if let Some(mpv_stdout) = child.stdout.take() {
                let (c, r, _, _) = get_terminal_dimensions();
                let vr = r.saturating_sub(2).max(4);
                tokio::spawn(forward_kitty_stdout(mpv_stdout, c.max(1), vr));
            }
        }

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

pub fn compute_kitty_render_dims(stream_height: u32, pane_w_px: u16, pane_h_px: u16) -> (u16, u16) {
    let h = stream_height.clamp(144, 2160);
    let w = (h * 16) / 9;
    let out_w = if pane_w_px > 0 {
        (w as u16).min(pane_w_px)
    } else {
        w as u16
    };
    let out_h = if pane_h_px > 0 {
        (h as u16).min(pane_h_px)
    } else {
        h as u16
    };
    (out_w.max(160), out_h.max(90))
}

pub fn rewrite_kitty_bytes(input: &[u8], cols: u16, rows: u16) -> Vec<u8> {
    let needle = b"\x1b_Ga=T,";
    let replacement = format!("\x1b_Ga=T,c={cols},r={rows},").into_bytes();
    let mut out = Vec::with_capacity(input.len() + 64);
    let mut i = 0;
    while i < input.len() {
        if input[i..].starts_with(needle) {
            out.extend_from_slice(&replacement);
            i += needle.len();
        } else if input[i..].starts_with(b"\x1b[?1003h") {
            i += 8;
        } else if input[i..].starts_with(b"\x1b[2J") {
            i += 4;
        } else {
            out.push(input[i]);
            i += 1;
        }
    }
    out
}

async fn forward_kitty_stdout(mut mpv_out: ChildStdout, cols: u16, rows: u16) {
    let mut buf = vec![0u8; 65536];
    let mut carry: Vec<u8> = Vec::new();
    while let Ok(n) = mpv_out.read(&mut buf).await {
        if n == 0 {
            break;
        }
        carry.extend_from_slice(&buf[..n]);
        // Only flush up to the end of the last complete APC terminator (\x1b\)
        // so draw_playback_hud() can never interleave mid-escape-sequence.
        if let Some(pos) = carry.windows(2).rposition(|w| w == b"\x1b\\") {
            let end = pos + 2;
            let rewritten = rewrite_kitty_bytes(&carry[..end], cols, rows);
            {
                let _guard = STDOUT_LOCK.lock().unwrap_or_else(|e| e.into_inner());
                let mut out = stdout();
                if out.write_all(&rewritten).is_err() || out.flush().is_err() {
                    break;
                }
            }
            carry.drain(..end);
        }
    }
    if !carry.is_empty() {
        let rewritten = rewrite_kitty_bytes(&carry, cols, rows);
        let _guard = STDOUT_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let mut out = stdout();
        let _ = out.write_all(&rewritten);
        let _ = out.flush();
    }
}

pub fn cleanup_kitty_graphics() {
    let _guard = STDOUT_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut out = stdout();
    let _ = out.write_all(b"\x1b_Ga=d,d=A,q=2;\x1b\\\x1b[0m\x1b[?25h");
    let _ = out.flush();
}

fn draw_playback_hud(
    cols: u16,
    rows: u16,
    paused: bool,
    muted: bool,
    pos: f64,
    dur: f64,
    height: u32,
    vcodec: &str,
    volume: u32,
    sub_label: Option<&str>,
) {
    if rows < 4 {
        return;
    }
    let state_icon = if paused { "⏸" } else { "▶" };
    let mute_str = if muted { " [MUTED]" } else { "" };
    let pos_str = format_duration(Some(pos));
    let dur_str = if dur > 0.0 {
        format_duration(Some(dur))
    } else {
        "--:--".to_string()
    };
    let ratio = if dur > 0.0 {
        (pos / dur).clamp(0.0, 1.0)
    } else {
        0.0
    };
    let bar_w = 24usize;
    let filled = (ratio * bar_w as f64).round() as usize;
    let bar: String = "█".repeat(filled) + &"░".repeat(bar_w.saturating_sub(filled));
    let sub_info = sub_label
        .map(|s| format!(" | Sub: {s}"))
        .unwrap_or_default();

    let line1 = format!(
        " {state_icon} {pos_str} / {dur_str} [{bar}]  {height}p ({vcodec}) | Vol: {volume}%{mute_str}{sub_info}"
    );
    let line2 = " [Space] Pause  [←/→] Seek ±5s  [↑/↓] Vol  [M] Mute  [S] Subs  [R] Quality  [H] Help  [Q/Ctrl+C] Back";

    let w = cols as usize;
    let l1_trunc: String = line1.chars().take(w).collect();
    let l2_trunc: String = line2.chars().take(w).collect();

    let r1 = rows - 1;
    let r2 = rows;
    let _guard = STDOUT_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut out = stdout();
    let _ = write!(
        out,
        "\x1b[s\x1b[{r1};1H\x1b[48;5;236m\x1b[97m{l1_trunc:<w$}\x1b[0m\x1b[{r2};1H\x1b[48;5;234m\x1b[36m{l2_trunc:<w$}\x1b[0m\x1b[u"
    );
    let _ = out.flush();
}

pub async fn run_video_playback(
    media: &ResolvedMedia,
    initial_height: Option<u32>,
    hw: &HardwareCapabilities,
    term: &TerminalCapabilities,
    volume: &mut u32,
) -> Result<(), String> {
    cleanup_kitty_graphics();
    {
        let mut out = stdout();
        let _ = out.write_all(b"\x1b[2J\x1b[H\x1b[?25l");
        let _ = out.flush();
    }

    let heights = media.available_heights();
    let mut current_height = initial_height;
    let mut start_pos = 0.0;
    let mut sub_idx: Option<usize> = None;
    let mut result = Ok(());

    'outer: loop {
        let (cols, rows, _, _) = get_terminal_dimensions();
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

        let _ = enable_raw_mode();
        let mut paused = false;
        let mut muted = false;
        let mut pos = start_pos;
        let mut dur = 0.0;
        let mut tick = 0u32;

        draw_playback_hud(
            cols,
            rows,
            paused,
            muted,
            pos,
            dur,
            stream.height.unwrap_or(0),
            &stream.vcodec,
            *volume,
            sub_idx.and_then(|i| media.subtitles.get(i)).map(|s| s.lang.as_str()),
        );

        loop {
            if !mpv.is_running() {
                break;
            }
            if tick % 8 == 0 {
                pos = mpv.get_time_pos().await;
                if dur <= 0.0 {
                    dur = mpv.get_duration().await;
                }
                let (c_now, r_now, _, _) = get_terminal_dimensions();
                draw_playback_hud(
                    c_now,
                    r_now,
                    paused,
                    muted,
                    pos,
                    dur,
                    stream.height.unwrap_or(0),
                    &stream.vcodec,
                    *volume,
                    sub_idx.and_then(|i| media.subtitles.get(i)).map(|s| s.lang.as_str()),
                );
            }
            tick = tick.wrapping_add(1);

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
                            tick = 0;
                        }
                        KeyCode::Right => {
                            let _ = mpv.command(json!(["seek", 5, "relative"])).await;
                            tick = 0;
                        }
                        KeyCode::Left => {
                            let _ = mpv.command(json!(["seek", -5, "relative"])).await;
                            tick = 0;
                        }
                        KeyCode::Up => {
                            *volume = (*volume + 5).min(150);
                            let _ = mpv.command(json!(["set_property", "volume", *volume])).await;
                            tick = 0;
                        }
                        KeyCode::Down => {
                            *volume = volume.saturating_sub(5);
                            let _ = mpv.command(json!(["set_property", "volume", *volume])).await;
                            tick = 0;
                        }
                        KeyCode::Char('m' | 'M') => {
                            let _ = mpv.command(json!(["cycle", "mute"])).await;
                            muted = !muted;
                            tick = 0;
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
                                tick = 0;
                            }
                        }
                        KeyCode::Char('r' | 'R') => {
                            if !heights.is_empty() {
                                current_height = match current_height {
                                    Some(ch) => {
                                        if let Some(pos_i) = heights.iter().position(|&h| h == ch) {
                                            Some(heights[(pos_i + 1) % heights.len()])
                                        } else {
                                            Some(heights[0])
                                        }
                                    }
                                    None => Some(heights[0]),
                                };
                                start_pos = mpv.get_time_pos().await;
                                mpv.force_kill().await;
                                let mut out = stdout();
                                let _ = out.write_all(b"\x1b_Ga=d,d=A,q=2;\x1b\\\x1b[2J\x1b[H");
                                let _ = out.flush();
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
    let _ = enable_raw_mode();
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_rewrite_kitty_bytes_injects_cols_rows_and_strips_clear() {
        let raw = b"\x1b[?1003h\x1b[2J\x1b_Ga=T,f=24,s=426,v=240;AAAA\x1b\\";
        let out = rewrite_kitty_bytes(raw, 105, 22);
        assert_eq!(out, b"\x1b_Ga=T,c=105,r=22,f=24,s=426,v=240;AAAA\x1b\\");
    }

    #[test]
    fn test_compute_kitty_render_dims_scales_with_resolution() {
        assert_eq!(compute_kitty_render_dims(240, 1280, 720), (426, 240));
        assert_eq!(compute_kitty_render_dims(480, 1280, 720), (853, 480));
        assert_eq!(compute_kitty_render_dims(1080, 960, 500), (960, 500));
    }
}
