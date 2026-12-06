mod config;
mod detector;
mod history;
mod playback;
mod ui;
mod youtube;

use crossterm::{
    event::{self, Event, KeyCode, KeyModifiers},
    terminal::{disable_raw_mode, enable_raw_mode, EnterAlternateScreen, LeaveAlternateScreen},
    ExecutableCommand,
};
use ratatui::{backend::CrosstermBackend, Terminal};
use serde_json::json;
use std::io::stdout;
use std::process::Command as StdCommand;
use std::time::Duration;
use tokio::sync::mpsc;

use config::{load_config, save_config};
use detector::{detect_hardware, detect_terminal};
use history::{HistoryItem, HistoryStore};
use playback::{cleanup_kitty_graphics, run_video_playback, MpvProcess};
use ui::{draw_ui, fetch_and_render_thumbnail, AppState, FocusMode, ModalMode, QUALITY_OPTIONS};
use youtube::{resolve_media, search_youtube, select_stream, ResolvedMedia, VideoResult};

enum BgMsg {
    SearchDone(Result<Vec<VideoResult>, String>),
    Resolved(Result<(ResolvedMedia, bool), String>),
}

fn check_bin(name: &str) -> Option<String> {
    StdCommand::new("which")
        .arg(name)
        .output()
        .ok()
        .filter(|o| o.status.success())
        .map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string())
}

fn run_check_deps() -> i32 {
    let hw = detect_hardware();
    let term = detect_terminal();
    println!("termTube Dependency & Capability Check:");
    let mut missing = false;
    for (name, req, hint) in [
        ("mpv", true, "sudo dnf install mpv"),
        ("yt-dlp", true, "sudo dnf install yt-dlp"),
        ("ffmpeg", false, "sudo dnf install ffmpeg"),
        ("vainfo", false, "sudo dnf install libva-utils intel-media-driver"),
    ] {
        match check_bin(name) {
            Some(p) => println!("  - {name:<8} OK  {p}"),
            None => {
                if req {
                    missing = true;
                }
                println!("  - {name:<8} MISSING  ({hint})");
            }
        }
    }
    println!(
        "  - Terminal: {} (kitty_gfx={}, shm={})",
        term.terminal_name, term.kitty_graphics, term.kitty_shm
    );
    println!(
        "  - VA-API:   {} (codecs={:?})",
        hw.vaapi_available,
        hw.decode_codecs.iter().collect::<Vec<_>>()
    );
    if missing { 1 } else { 0 }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.iter().any(|a| a == "--check-deps") {
        std::process::exit(run_check_deps());
    }

    if args.iter().any(|a| a == "--kitty") {
        if let Ok(exe) = std::env::current_exe() {
            let _ = StdCommand::new("kitty")
                .args(["--title", "termTube", "-e", &exe.to_string_lossy()])
                .spawn();
            return Ok(());
        }
    }

    for req in ["mpv", "yt-dlp"] {
        if check_bin(req).is_none() {
            eprintln!("Missing required dependency: {req}. Run `termtube --check-deps`.");
            std::process::exit(1);
        }
    }

    let mut cfg = load_config();
    if args.iter().any(|a| a == "--audio-only") {
        cfg.default_audio_only = true;
    }

    let hw = detect_hardware();
    let term = detect_terminal();
    let mut history = HistoryStore::load();
    let mut app = AppState::new(cfg, hw, term);

    enable_raw_mode()?;
    stdout().execute(EnterAlternateScreen)?;
    let backend = CrosstermBackend::new(stdout());
    let mut terminal = Terminal::new(backend)?;

    let res = run_event_loop(&mut terminal, &mut app, &mut history).await;

    cleanup_kitty_graphics();
    let _ = disable_raw_mode();
    let _ = stdout().execute(LeaveAlternateScreen);
    res
}

async fn run_event_loop(
    terminal: &mut Terminal<CrosstermBackend<std::io::Stdout>>,
    app: &mut AppState,
    history: &mut HistoryStore,
) -> Result<(), Box<dyn std::error::Error>> {
    let (tx, mut rx) = mpsc::unbounded_channel::<BgMsg>();
    let mut audio_mpv: Option<MpvProcess> = None;
    let mut thumb_task: Option<tokio::task::JoinHandle<()>> = None;

    loop {
        if let Some(mpv) = audio_mpv.as_mut() {
            if !mpv.is_running() {
                audio_mpv = None;
                app.audio_bar.active = false;
            }
        }

        terminal.draw(|f| draw_ui(f, app))?;

        if let Some(url) = app.pending_thumb_url.take() {
            if let Some(h) = thumb_task.take() {
                h.abort();
            }
            let t_caps = app.term.clone();
            thumb_task = Some(tokio::spawn(async move {
                fetch_and_render_thumbnail(url, t_caps).await;
            }));
        }

        while let Ok(msg) = rx.try_recv() {
            app.loading = false;
            match msg {
                BgMsg::SearchDone(Ok(list)) => {
                    app.results = list;
                    if app.results.is_empty() {
                        app.list_state.select(None);
                        app.status_msg = "No results found.".into();
                        app.status_is_error = false;
                    } else {
                        app.list_state.select(Some(0));
                        app.focus = FocusMode::ResultsList;
                        app.status_msg = format!(
                            "Found {} results. [Enter] Play  [a] Audio-Only  [r] Quality",
                            app.results.len()
                        );
                        app.status_is_error = false;
                        app.pending_thumb_url = app.results[0].thumbnail_url.clone();
                    }
                }
                BgMsg::SearchDone(Err(e)) => {
                    app.status_msg = e;
                    app.status_is_error = true;
                }
                BgMsg::Resolved(Ok((media, audio_only))) => {
                    history.add_played(HistoryItem {
                        video_id: media.video_id.clone(),
                        title: media.title.clone(),
                        channel: media.channel.clone(),
                        duration_text: "PLAYED".into(),
                        url: format!("https://www.youtube.com/watch?v={}", media.video_id),
                    });

                    let use_audio = audio_only || !app.term.kitty_graphics;
                    if use_audio {
                        if let Some(mut m) = audio_mpv.take() {
                            m.force_kill().await;
                        }
                        match select_stream(&media, None, &app.hw, true, false) {
                            Ok(stream) => {
                                match MpvProcess::spawn(
                                    &stream,
                                    &app.hw,
                                    &app.term,
                                    &media.title,
                                    app.config.default_volume,
                                    None,
                                    0.0,
                                )
                                .await
                                {
                                    Ok(m) => {
                                        app.audio_bar.active = true;
                                        app.audio_bar.paused = false;
                                        app.audio_bar.muted = false;
                                        app.audio_bar.title = media.title.clone();
                                        app.audio_bar.volume = app.config.default_volume;
                                        app.status_msg = format!("Playing audio: {}", media.title);
                                        app.status_is_error = false;
                                        audio_mpv = Some(m);
                                    }
                                    Err(e) => {
                                        app.status_msg = e;
                                        app.status_is_error = true;
                                    }
                                }
                            }
                            Err(e) => {
                                app.status_msg = e;
                                app.status_is_error = true;
                            }
                        }
                    } else {
                        if let Some(mut m) = audio_mpv.take() {
                            m.force_kill().await;
                            app.audio_bar.active = false;
                        }
                        let target_h = if app.config.preferred_resolution == 0 {
                            None
                        } else {
                            Some(app.config.preferred_resolution)
                        };
                        let mut vol = app.config.default_volume;
                        match run_video_playback(&media, target_h, &app.hw, &app.term, &mut vol)
                            .await
                        {
                            Ok(()) => {
                                app.status_msg = "Playback ended. Ready.".into();
                                app.status_is_error = false;
                            }
                            Err(e) => {
                                app.status_msg = e;
                                app.status_is_error = true;
                            }
                        }
                        app.config.default_volume = vol;
                        let _ = terminal.clear();
                        let _ = terminal.autoresize();
                    }
                }
                BgMsg::Resolved(Err(e)) => {
                    app.status_msg = e;
                    app.status_is_error = true;
                }
            }
        }

        if event::poll(Duration::from_millis(50)).unwrap_or(false) {
            if let Event::Key(key) = event::read()? {
                let ctrl_c = key.code == KeyCode::Char('c')
                    && key.modifiers.contains(KeyModifiers::CONTROL);
                if ctrl_c {
                    if let Some(mut m) = audio_mpv.take() {
                        m.force_kill().await;
                    }
                    break;
                }

                // Handle open modals first
                match app.modal {
                    ModalMode::Help => {
                        if matches!(
                            key.code,
                            KeyCode::Esc | KeyCode::Char('h' | 'H' | 'q' | 'Q')
                        ) {
                            app.modal = ModalMode::None;
                        }
                        continue;
                    }
                    ModalMode::QualityPicker => {
                        match key.code {
                            KeyCode::Esc | KeyCode::Char('q' | 'Q' | 'r' | 'R') => {
                                app.modal = ModalMode::None;
                            }
                            KeyCode::Up | KeyCode::Char('k') => {
                                app.quality_idx = app.quality_idx.saturating_sub(1);
                            }
                            KeyCode::Down | KeyCode::Char('j') => {
                                if app.quality_idx + 1 < QUALITY_OPTIONS.len() {
                                    app.quality_idx += 1;
                                }
                            }
                            KeyCode::Enter => {
                                let (_, val) = QUALITY_OPTIONS[app.quality_idx];
                                app.config.preferred_resolution = val;
                                save_config(&app.config);
                                app.modal = ModalMode::None;
                                let lbl = if val == 0 {
                                    "Best".into()
                                } else {
                                    format!("{val}p")
                                };
                                app.status_msg = format!("Default quality set to {lbl}");
                                app.status_is_error = false;
                            }
                            _ => {}
                        }
                        continue;
                    }
                    ModalMode::None => {}
                }

                // Search input mode
                if app.focus == FocusMode::SearchInput {
                    match key.code {
                        KeyCode::Enter => {
                            let q = app.query.trim().to_string();
                            if !q.is_empty() {
                                history.add_search(&q);
                                app.loading = true;
                                app.status_msg = format!("Searching YouTube for '{q}'...");
                                app.status_is_error = false;
                                let tx_c = tx.clone();
                                let max_r = app.config.max_search_results;
                                tokio::spawn(async move {
                                    let _ = tx_c.send(BgMsg::SearchDone(
                                        search_youtube(&q, max_r).await,
                                    ));
                                });
                            }
                        }
                        KeyCode::Esc | KeyCode::Down => {
                            if !app.results.is_empty() {
                                app.focus = FocusMode::ResultsList;
                            }
                        }
                        KeyCode::Backspace => {
                            app.query.pop();
                        }
                        KeyCode::Char(c) => {
                            app.query.push(c);
                        }
                        _ => {}
                    }
                    continue;
                }

                // Results list / global navigation
                match key.code {
                    KeyCode::Char('q' | 'Q') => {
                        if let Some(mut m) = audio_mpv.take() {
                            m.force_kill().await;
                        }
                        break;
                    }
                    KeyCode::Char('/') => {
                        app.focus = FocusMode::SearchInput;
                    }
                    KeyCode::Char('h' | 'H') => {
                        app.modal = ModalMode::Help;
                    }
                    KeyCode::Char('K') => {
                        if !app.term.kitty_shm && check_bin("kitty").is_some() {
                            if let Ok(exe) = std::env::current_exe() {
                                if let Some(mut m) = audio_mpv.take() {
                                    m.force_kill().await;
                                }
                                let _ = StdCommand::new("kitty")
                                    .args(["--title", "termTube", "-e", &exe.to_string_lossy()])
                                    .spawn();
                                break;
                            }
                        }
                    }
                    KeyCode::Char('r' | 'R') => {
                        app.modal = ModalMode::QualityPicker;
                    }
                    KeyCode::Char('y' | 'Y') => {
                        if history.played.is_empty() {
                            app.status_msg = "No playback history yet.".into();
                        } else {
                            app.results = history
                                .played
                                .iter()
                                .map(|h| VideoResult {
                                    video_id: h.video_id.clone(),
                                    title: h.title.clone(),
                                    channel: h.channel.clone(),
                                    duration_text: h.duration_text.clone(),
                                    thumbnail_url: None,
                                    url: h.url.clone(),
                                })
                                .collect();
                            app.list_state.select(Some(0));
                            app.status_msg =
                                format!("Showing {} recently played videos.", app.results.len());
                        }
                    }
                    KeyCode::Up | KeyCode::Char('k') => {
                        if let Some(sel) = app.list_state.selected() {
                            let next = sel.saturating_sub(1);
                            app.list_state.select(Some(next));
                            app.pending_thumb_url =
                                app.results.get(next).and_then(|v| v.thumbnail_url.clone());
                        }
                    }
                    KeyCode::Down | KeyCode::Char('j') => {
                        if let Some(sel) = app.list_state.selected() {
                            if sel + 1 < app.results.len() {
                                let next = sel + 1;
                                app.list_state.select(Some(next));
                                app.pending_thumb_url =
                                    app.results.get(next).and_then(|v| v.thumbnail_url.clone());
                            }
                        }
                    }
                    KeyCode::Enter => {
                        if let Some(v) = app.selected_video().cloned() {
                            app.loading = true;
                            app.status_msg = format!("Resolving streams for '{}'...", v.title);
                            app.status_is_error = false;
                            let tx_c = tx.clone();
                            let ao = app.config.default_audio_only;
                            tokio::spawn(async move {
                                let res = resolve_media(&v.url).await.map(|m| (m, ao));
                                let _ = tx_c.send(BgMsg::Resolved(res));
                            });
                        }
                    }
                    KeyCode::Char('a' | 'A') => {
                        if let Some(v) = app.selected_video().cloned() {
                            app.loading = true;
                            app.status_msg = format!("Resolving audio for '{}'...", v.title);
                            app.status_is_error = false;
                            let tx_c = tx.clone();
                            tokio::spawn(async move {
                                let res = resolve_media(&v.url).await.map(|m| (m, true));
                                let _ = tx_c.send(BgMsg::Resolved(res));
                            });
                        }
                    }
                    KeyCode::Char(' ') => {
                        if let Some(mpv) = audio_mpv.as_mut() {
                            let _ = mpv.command(json!(["cycle", "pause"])).await;
                            app.audio_bar.paused = !app.audio_bar.paused;
                        }
                    }
                    KeyCode::Char('m' | 'M') => {
                        if let Some(mpv) = audio_mpv.as_mut() {
                            let _ = mpv.command(json!(["cycle", "mute"])).await;
                            app.audio_bar.muted = !app.audio_bar.muted;
                        }
                    }
                    KeyCode::Char('x' | 'X') => {
                        if let Some(mut m) = audio_mpv.take() {
                            m.force_kill().await;
                            app.audio_bar.active = false;
                            app.status_msg = "Audio playback stopped.".into();
                        }
                    }
                    _ => {}
                }
            }
        }

        if app.loading {
            app.spinner_tick = app.spinner_tick.wrapping_add(1);
        }
    }

    Ok(())
}
