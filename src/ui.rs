use base64::Engine;
use ratatui::{
    layout::{Alignment, Constraint, Direction, Layout, Rect},
    style::{Color, Modifier, Style},
    text::{Line, Span},
    widgets::{Block, BorderType, Borders, Clear, List, ListItem, ListState, Paragraph, Wrap},
    Frame,
};
use std::io::{stdout, Write};
use tokio::process::Command;

use crate::config::AppConfig;
use crate::detector::{HardwareCapabilities, TerminalCapabilities};
use crate::youtube::VideoResult;

pub const QUALITY_OPTIONS: &[(&str, u32)] = &[
    ("144p  (Lowest bandwidth)", 144),
    ("240p  (Low CPU)", 240),
    ("360p  (Fast in Konsole inline)", 360),
    ("480p  (Default — Balanced)", 480),
    ("720p  (HD — Best in Kitty SHM)", 720),
    ("1080p (Full HD — Kitty SHM)", 1080),
    ("Best  (Highest available)", 0),
];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FocusMode {
    SearchInput,
    ResultsList,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ModalMode {
    None,
    QualityPicker,
    Help,
}

pub struct AudioBarState {
    pub active: bool,
    pub paused: bool,
    pub muted: bool,
    pub title: String,
    pub volume: u32,
    pub pos_s: f64,
    pub dur_s: f64,
}

impl Default for AudioBarState {
    fn default() -> Self {
        Self {
            active: false,
            paused: false,
            muted: false,
            title: String::new(),
            volume: 100,
            pos_s: 0.0,
            dur_s: 0.0,
        }
    }
}

pub struct AppState {
    pub config: AppConfig,
    pub hw: HardwareCapabilities,
    pub term: TerminalCapabilities,
    pub query: String,
    pub focus: FocusMode,
    pub modal: ModalMode,
    pub quality_idx: usize,
    pub results: Vec<VideoResult>,
    pub list_state: ListState,
    pub status_msg: String,
    pub status_is_error: bool,
    pub loading: bool,
    pub spinner_tick: usize,
    pub audio_bar: AudioBarState,
    pub pending_thumb_url: Option<String>,
}

impl AppState {
    pub fn new(config: AppConfig, hw: HardwareCapabilities, term: TerminalCapabilities) -> Self {
        let q_idx = QUALITY_OPTIONS
            .iter()
            .position(|&(_, v)| v == config.preferred_resolution)
            .unwrap_or(3); // 480p default

        let (status_msg, status_is_error) = if !term.kitty_graphics {
            (
                format!(
                    "'{}' lacks Kitty graphics — Audio-Only [a] supported, or run in Kitty.",
                    term.terminal_name
                ),
                false,
            )
        } else if !term.kitty_shm {
            (
                format!(
                    "{} inline mode (15fps PTY cap). Press [K] to open in Kitty for smooth SHM!",
                    term.terminal_name
                ),
                false,
            )
        } else {
            (
                "Ready — type a search query and press Enter.".to_string(),
                false,
            )
        };

        Self {
            config,
            hw,
            term,
            query: String::new(),
            focus: FocusMode::SearchInput,
            modal: ModalMode::None,
            quality_idx: q_idx,
            results: Vec::new(),
            list_state: ListState::default(),
            status_msg,
            status_is_error,
            loading: false,
            spinner_tick: 0,
            audio_bar: AudioBarState::default(),
            pending_thumb_url: None,
        }
    }

    pub fn selected_video(&self) -> Option<&VideoResult> {
        self.list_state.selected().and_then(|i| self.results.get(i))
    }
}

const SPINNER: &[&str] = &["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"];

pub fn draw_ui(f: &mut Frame, app: &mut AppState) {
    let size = f.area();

    let mut constraints = vec![
        Constraint::Length(3), // Top bar + search
        Constraint::Min(8),    // Main split
        Constraint::Length(1), // Status / footer
    ];
    if app.audio_bar.active {
        constraints.insert(2, Constraint::Length(3));
    }

    let chunks = Layout::default()
        .direction(Direction::Vertical)
        .constraints(constraints)
        .split(size);

    // 1. Search bar + capability badge
    let top_chunks = Layout::default()
        .direction(Direction::Horizontal)
        .constraints([Constraint::Min(30), Constraint::Length(42)])
        .split(chunks[0]);

    let search_border = if app.focus == FocusMode::SearchInput {
        Style::default().fg(Color::Cyan)
    } else {
        Style::default().fg(Color::DarkGray)
    };
    let spinner = if app.loading {
        format!("{} ", SPINNER[app.spinner_tick % SPINNER.len()])
    } else {
        String::new()
    };
    let search_text = if app.query.is_empty() && app.focus != FocusMode::SearchInput {
        "Press / to search YouTube...".to_string()
    } else {
        format!("{spinner}{}", app.query)
    };
    let search_box = Paragraph::new(search_text).block(
        Block::default()
            .borders(Borders::ALL)
            .border_type(BorderType::Rounded)
            .title(" termTube Search ")
            .border_style(search_border),
    );
    f.render_widget(search_box, top_chunks[0]);

    if app.focus == FocusMode::SearchInput && app.modal == ModalMode::None {
        let cursor_x = top_chunks[0].x + 1 + spinner.chars().count() as u16 + app.query.chars().count() as u16;
        if cursor_x < top_chunks[0].x + top_chunks[0].width - 1 {
            f.set_cursor_position((cursor_x, top_chunks[0].y + 1));
        }
    }

    let term_badge = if app.term.kitty_shm {
        format!("{} SHM", app.term.terminal_name)
    } else if app.term.kitty_graphics {
        format!("{} inline", app.term.terminal_name)
    } else {
        format!("{} (no gfx)", app.term.terminal_name)
    };
    let hw_badge = if app.hw.vaapi_available {
        "VA-API"
    } else {
        "SW"
    };
    let res_label = if app.config.preferred_resolution == 0 {
        "Best".to_string()
    } else {
        format!("{}p", app.config.preferred_resolution)
    };
    let info_line = Paragraph::new(Line::from(vec![
        Span::styled(term_badge, Style::default().fg(Color::Green)),
        Span::raw(" | "),
        Span::styled(hw_badge, Style::default().fg(Color::Yellow)),
        Span::raw(" | "),
        Span::styled(res_label.clone(), Style::default().fg(Color::Cyan).add_modifier(Modifier::BOLD)),
    ]))
    .alignment(Alignment::Center)
    .block(
        Block::default()
            .borders(Borders::ALL)
            .border_type(BorderType::Rounded)
            .title(" Engine ")
            .border_style(Style::default().fg(Color::DarkGray)),
    );
    f.render_widget(info_line, top_chunks[1]);

    // 2. Main split: Results (left) + Details (right)
    let body_chunks = Layout::default()
        .direction(Direction::Horizontal)
        .constraints([Constraint::Percentage(62), Constraint::Percentage(38)])
        .split(chunks[1]);

    let list_border = if app.focus == FocusMode::ResultsList {
        Style::default().fg(Color::Cyan)
    } else {
        Style::default().fg(Color::DarkGray)
    };

    let items: Vec<ListItem> = app
        .results
        .iter()
        .map(|v| {
            ListItem::new(vec![
                Line::from(vec![
                    Span::styled(
                        format!("[{:>5}] ", v.duration_text),
                        Style::default().fg(Color::Yellow),
                    ),
                    Span::styled(&v.title, Style::default().add_modifier(Modifier::BOLD)),
                ]),
                Line::from(Span::styled(
                    format!("        {}", v.channel),
                    Style::default().fg(Color::DarkGray),
                )),
            ])
        })
        .collect();

    let results_list = List::new(items)
        .block(
            Block::default()
                .borders(Borders::ALL)
                .border_type(BorderType::Rounded)
                .title(format!(" Results ({}) ", app.results.len()))
                .border_style(list_border),
        )
        .highlight_style(
            Style::default()
                .bg(Color::Rgb(35, 55, 85))
                .fg(Color::White)
                .add_modifier(Modifier::BOLD),
        )
        .highlight_symbol("▶ ");
    f.render_stateful_widget(results_list, body_chunks[0], &mut app.list_state);

    // Details pane
    let details_text = if let Some(v) = app.selected_video() {
        vec![
            Line::from(Span::styled(
                &v.title,
                Style::default().fg(Color::White).add_modifier(Modifier::BOLD),
            )),
            Line::from(""),
            Line::from(vec![
                Span::styled("Channel:  ", Style::default().fg(Color::DarkGray)),
                Span::raw(&v.channel),
            ]),
            Line::from(vec![
                Span::styled("Duration: ", Style::default().fg(Color::DarkGray)),
                Span::raw(&v.duration_text),
            ]),
            Line::from(vec![
                Span::styled("Quality:  ", Style::default().fg(Color::DarkGray)),
                Span::styled(&res_label, Style::default().fg(Color::Cyan).add_modifier(Modifier::BOLD)),
                Span::styled("  ([r] change)", Style::default().fg(Color::DarkGray)),
            ]),
            Line::from(""),
            Line::from(Span::styled(
                "[Enter] Play Video   [a] Audio-Only",
                Style::default().fg(Color::Green),
            )),
        ]
    } else {
        vec![Line::from(Span::styled(
            "Select a video to view details.",
            Style::default().fg(Color::DarkGray),
        ))]
    };

    let details_box = Paragraph::new(details_text)
        .wrap(Wrap { trim: true })
        .block(
            Block::default()
                .borders(Borders::ALL)
                .border_type(BorderType::Rounded)
                .title(" Details ")
                .border_style(Style::default().fg(Color::DarkGray)),
        );
    f.render_widget(details_box, body_chunks[1]);

    // 3. Optional Audio-Only bar
    let footer_idx = if app.audio_bar.active {
        let ab = &app.audio_bar;
        let state_lbl = if ab.paused { "PAUSED" } else { "PLAYING" };
        let mute_lbl = if ab.muted { " [MUTED]" } else { "" };
        let bar = Paragraph::new(Line::from(vec![
            Span::styled(
                format!(" ♪ {state_lbl}{mute_lbl} "),
                Style::default().fg(Color::Black).bg(Color::Green).add_modifier(Modifier::BOLD),
            ),
            Span::raw(format!(
                " {}  |  Vol: {}%  |  [Space] Pause  [m] Mute  [x] Stop",
                ab.title, ab.volume
            )),
        ]))
        .block(
            Block::default()
                .borders(Borders::ALL)
                .border_type(BorderType::Rounded)
                .border_style(Style::default().fg(Color::Green)),
        );
        f.render_widget(bar, chunks[2]);
        3
    } else {
        2
    };

    // 4. Status / Footer line
    let status_style = if app.status_is_error {
        Style::default().fg(Color::Red).add_modifier(Modifier::BOLD)
    } else {
        Style::default().fg(Color::Gray)
    };
    let footer = Paragraph::new(Line::from(vec![
        Span::styled(
            " [/] Search  [r] Quality  [y] History  [h] Help  [q] Quit  |  ",
            Style::default().fg(Color::Cyan),
        ),
        Span::styled(&app.status_msg, status_style),
    ]));
    f.render_widget(footer, chunks[footer_idx]);

    // 5. Modals
    match app.modal {
        ModalMode::QualityPicker => {
            let area = centered_rect(52, 13, size);
            f.render_widget(Clear, area);
            let q_items: Vec<ListItem> = QUALITY_OPTIONS
                .iter()
                .enumerate()
                .map(|(i, &(label, val))| {
                    let mark = if val == app.config.preferred_resolution {
                        "● "
                    } else {
                        "  "
                    };
                    let style = if i == app.quality_idx {
                        Style::default()
                            .bg(Color::Cyan)
                            .fg(Color::Black)
                            .add_modifier(Modifier::BOLD)
                    } else {
                        Style::default()
                    };
                    ListItem::new(format!("{mark}{label}")).style(style)
                })
                .collect();
            let modal = List::new(q_items).block(
                Block::default()
                    .borders(Borders::ALL)
                    .border_type(BorderType::Double)
                    .title(" Select Quality (Enter / Esc) ")
                    .border_style(Style::default().fg(Color::Cyan)),
            );
            f.render_widget(modal, area);
        }
        ModalMode::Help => {
            let area = centered_rect(64, 18, size);
            f.render_widget(Clear, area);
            let help_lines = vec![
                Line::from(Span::styled("Browse / Search", Style::default().fg(Color::Cyan).add_modifier(Modifier::BOLD))),
                Line::from("  /            Focus search bar"),
                Line::from("  Enter        Search / Play selected video"),
                Line::from("  Up / Down    Navigate results"),
                Line::from("  a            Play Audio-Only (background)"),
                Line::from("  r            Open Quality Picker (144p..Best)"),
                Line::from("  y            Show recently played history"),
                Line::from("  q / Ctrl+C   Quit termTube"),
                Line::from(""),
                Line::from(Span::styled("Video Playback (mpv --vo=kitty)", Style::default().fg(Color::Green).add_modifier(Modifier::BOLD))),
                Line::from("  Space        Pause / Resume"),
                Line::from("  Left/Right   Seek -5s / +5s"),
                Line::from("  Up / Down    Volume +5% / -5%"),
                Line::from("  m / s / r    Mute / Subtitles / Cycle Quality"),
                Line::from("  q / Ctrl+C   Stop playback & return"),
            ];
            let modal = Paragraph::new(help_lines).block(
                Block::default()
                    .borders(Borders::ALL)
                    .border_type(BorderType::Double)
                    .title(" Keyboard Shortcuts (Esc / H to close) ")
                    .border_style(Style::default().fg(Color::Cyan)),
            );
            f.render_widget(modal, area);
        }
        ModalMode::None => {}
    }
}

fn centered_rect(width: u16, height: u16, area: Rect) -> Rect {
    let w = width.min(area.width.saturating_sub(2));
    let h = height.min(area.height.saturating_sub(2));
    let x = area.x + (area.width.saturating_sub(w)) / 2;
    let y = area.y + (area.height.saturating_sub(h)) / 2;
    Rect::new(x, y, w, h)
}

pub async fn fetch_and_render_thumbnail(url: String, term: TerminalCapabilities) {
    if !term.kitty_graphics {
        return;
    }
    let Ok(curl_out) = Command::new("curl")
        .args(["-sL", "--max-time", "4", &url])
        .output()
        .await
    else {
        return;
    };
    if !curl_out.status.success() || curl_out.stdout.is_empty() {
        return;
    }

    let mut ff = match Command::new("ffmpeg")
        .args([
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-vf",
            "scale=320:-1",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "pipe:1",
        ])
        .stdin(std::process::Stdio::piped())
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::null())
        .spawn()
    {
        Ok(c) => c,
        Err(_) => return,
    };

    if let Some(mut stdin) = ff.stdin.take() {
        use tokio::io::AsyncWriteExt;
        let _ = stdin.write_all(&curl_out.stdout).await;
    }
    let Ok(ff_out) = ff.wait_with_output().await else {
        return;
    };
    if !ff_out.status.success() || ff_out.stdout.is_empty() {
        return;
    }

    let b64 = base64::engine::general_purpose::STANDARD.encode(&ff_out.stdout);
    let col = ((term.cols as f32 * 0.64) as u16).max(2);
    let row = 13u16.min(term.rows.saturating_sub(10)).max(6);
    let cols = (term.cols.saturating_sub(col + 2)).min(28).max(12);
    let rows = 8u16;

    let mut seq = format!("\x1b[s\x1b[{row};{col}H").into_bytes();
    let bytes = b64.as_bytes();
    for (idx, chunk) in bytes.chunks(4096).enumerate() {
        let more = if (idx + 1) * 4096 < bytes.len() { 1 } else { 0 };
        if idx == 0 {
            seq.extend_from_slice(
                format!("\x1b_Ga=T,f=100,i=9001,c={cols},r={rows},t=d,q=2,m={more};").as_bytes(),
            );
        } else {
            seq.extend_from_slice(format!("\x1b_Gm={more};").as_bytes());
        }
        seq.extend_from_slice(chunk);
        seq.extend_from_slice(b"\x1b\\");
    }
    seq.extend_from_slice(b"\x1b[u");

    let mut out = stdout();
    let _ = out.write_all(&seq);
    let _ = out.flush();
}
