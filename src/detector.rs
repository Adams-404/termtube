use std::collections::BTreeSet;
use std::env;
use std::os::unix::io::AsRawFd;
use std::process::Command;

#[derive(Debug, Clone, Default)]
pub struct HardwareCapabilities {
    pub vaapi_available: bool,
    pub decode_codecs: BTreeSet<String>,
}

impl HardwareCapabilities {
    pub fn preferred_hwdec(&self) -> &'static str {
        if self.vaapi_available && !self.decode_codecs.is_empty() {
            "vaapi-copy"
        } else {
            "no"
        }
    }

    pub fn supports(&self, codec: &str) -> bool {
        self.vaapi_available && self.decode_codecs.contains(codec)
    }
}

#[derive(Debug, Clone)]
pub struct TerminalCapabilities {
    pub terminal_name: String,
    pub kitty_graphics: bool,
    pub kitty_shm: bool,
    pub cols: u16,
    pub rows: u16,
    pub width_px: u16,
    pub height_px: u16,
}

pub fn parse_vainfo_output(output: &str) -> HardwareCapabilities {
    let mut codecs = BTreeSet::new();
    for line in output.lines() {
        if !line.contains("VAEntrypointVLD") {
            continue;
        }
        let up = line.to_uppercase();
        if up.contains("VAPROFILEH264") {
            codecs.insert("h264".to_string());
        } else if up.contains("VAPROFILEVP9") {
            codecs.insert("vp9".to_string());
        } else if up.contains("VAPROFILEHEVC") {
            codecs.insert("hevc".to_string());
        } else if up.contains("VAPROFILEAV1") {
            codecs.insert("av1".to_string());
        } else if up.contains("VAPROFILEVP8") {
            codecs.insert("vp8".to_string());
        }
    }
    HardwareCapabilities {
        vaapi_available: !codecs.is_empty(),
        decode_codecs: codecs,
    }
}

pub fn detect_hardware() -> HardwareCapabilities {
    match Command::new("vainfo").output() {
        Ok(out) => {
            let mut combined = String::from_utf8_lossy(&out.stdout).into_owned();
            combined.push('\n');
            combined.push_str(&String::from_utf8_lossy(&out.stderr));
            parse_vainfo_output(&combined)
        }
        Err(_) => HardwareCapabilities::default(),
    }
}

pub fn get_terminal_dimensions() -> (u16, u16, u16, u16) {
    let mut ws = libc::winsize {
        ws_row: 24,
        ws_col: 80,
        ws_xpixel: 0,
        ws_ypixel: 0,
    };
    let fd = std::io::stdout().as_raw_fd();
    let res = unsafe { libc::ioctl(fd, libc::TIOCGWINSZ, &mut ws) };
    if res == 0 && ws.ws_col > 0 && ws.ws_row > 0 {
        (ws.ws_col, ws.ws_row, ws.ws_xpixel, ws.ws_ypixel)
    } else if let Ok((c, r)) = crossterm::terminal::size() {
        (c, r, 0, 0)
    } else {
        (80, 24, 0, 0)
    }
}

pub fn detect_terminal() -> TerminalCapabilities {
    let (cols, rows, width_px, height_px) = get_terminal_dimensions();
    let term = env::var("TERM").unwrap_or_default();
    let term_prog = env::var("TERM_PROGRAM").unwrap_or_default();

    if env::var_os("KITTY_WINDOW_ID").is_some() || term == "xterm-kitty" {
        return TerminalCapabilities {
            terminal_name: "kitty".into(),
            kitty_graphics: true,
            kitty_shm: true,
            cols,
            rows,
            width_px,
            height_px,
        };
    }

    if env::var_os("GHOSTTY_RESOURCES_DIR").is_some()
        || term_prog.to_lowercase().contains("ghostty")
    {
        return TerminalCapabilities {
            terminal_name: "ghostty".into(),
            kitty_graphics: true,
            kitty_shm: true,
            cols,
            rows,
            width_px,
            height_px,
        };
    }

    if env::var_os("KONSOLE_VERSION").is_some() || env::var_os("KONSOLE_DBUS_SERVICE").is_some() {
        return TerminalCapabilities {
            terminal_name: "konsole".into(),
            kitty_graphics: true,
            kitty_shm: false,
            cols,
            rows,
            width_px,
            height_px,
        };
    }

    let name = if !term_prog.is_empty() {
        term_prog
    } else if !term.is_empty() {
        term
    } else {
        "unknown".into()
    };

    TerminalCapabilities {
        terminal_name: name,
        kitty_graphics: false,
        kitty_shm: false,
        cols,
        rows,
        width_px,
        height_px,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_parse_vainfo() {
        let sample = "VAProfileH264High : VAEntrypointVLD\nVAProfileVP9Profile0 : VAEntrypointVLD\n";
        let caps = parse_vainfo_output(sample);
        assert!(caps.vaapi_available);
        assert!(caps.supports("h264"));
        assert!(caps.supports("vp9"));
        assert!(!caps.supports("av1"));
        assert_eq!(caps.preferred_hwdec(), "vaapi-copy");
    }
}
