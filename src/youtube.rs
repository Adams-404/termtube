use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};
use tokio::process::Command;

use crate::detector::HardwareCapabilities;

#[derive(Debug, Clone)]
pub struct VideoResult {
    pub video_id: String,
    pub title: String,
    pub channel: String,
    pub duration_text: String,
    pub thumbnail_url: Option<String>,
    pub url: String,
}

#[derive(Debug, Clone)]
pub struct FormatOption {
    pub url: String,
    pub height: Option<u32>,
    pub fps: f64,
    pub vcodec: String,
    pub acodec: String,
    pub tbr: f64,
    pub language: Option<String>,
    pub format_note: String,
}

impl FormatOption {
    pub fn has_video(&self) -> bool {
        self.vcodec != "none" && self.height.unwrap_or(0) > 0
    }

    pub fn has_audio(&self) -> bool {
        self.acodec != "none"
    }
}

#[derive(Debug, Clone)]
pub struct SubtitleTrack {
    pub lang: String,
    pub name: String,
    pub url: String,
}

#[derive(Debug, Clone)]
pub struct ResolvedMedia {
    pub video_id: String,
    pub title: String,
    pub channel: String,
    pub formats: Vec<FormatOption>,
    pub subtitles: Vec<SubtitleTrack>,
}

impl ResolvedMedia {
    pub fn available_heights(&self) -> Vec<u32> {
        let mut set = BTreeSet::new();
        for f in &self.formats {
            if f.has_video() {
                if let Some(h) = f.height {
                    set.insert(h);
                }
            }
        }
        set.into_iter().collect()
    }
}

#[derive(Debug, Clone)]
pub struct SelectedStream {
    pub video_url: Option<String>,
    pub audio_url: Option<String>,
    pub height: Option<u32>,
    pub vcodec: String,
    pub acodec: String,
    pub audio_only: bool,
}

pub fn format_duration(sec: Option<f64>) -> String {
    match sec {
        None => "LIVE".to_string(),
        Some(s) => {
            let total = s.max(0.0) as u64;
            let h = total / 3600;
            let m = (total % 3600) / 60;
            let sec = total % 60;
            if h > 0 {
                format!("{h}:{m:02}:{sec:02}")
            } else {
                format!("{m}:{sec:02}")
            }
        }
    }
}

fn normalize_vcodec(raw: Option<&str>) -> String {
    match raw {
        None | Some("none") => "none".to_string(),
        Some(v) => {
            let low = v.to_lowercase();
            if low.starts_with("vp9") || low.starts_with("vp09") {
                "vp9".into()
            } else if low.starts_with("avc1") || low.starts_with("h264") {
                "h264".into()
            } else if low.starts_with("av01") || low.starts_with("av1") {
                "av1".into()
            } else if low.starts_with("hev1") || low.starts_with("hvc1") || low.starts_with("hevc") {
                "hevc".into()
            } else {
                low
            }
        }
    }
}

fn codec_rank(codec: &str, hw: &HardwareCapabilities) -> u32 {
    if hw.supports(codec) {
        match codec {
            "av1" => 45,
            "vp9" => 40,
            "h264" => 35,
            "hevc" => 30,
            _ => 25,
        }
    } else {
        match codec {
            "h264" => 20,
            "vp9" => 15,
            "av1" => 5,
            _ => 10,
        }
    }
}

fn audio_rank(fmt: &FormatOption, preferred_lang: &str) -> (u32, u32, u64) {
    let lang = fmt.language.as_deref().unwrap_or("").to_lowercase();
    let note = fmt.format_note.to_lowercase();
    let is_pref = lang == preferred_lang || lang.starts_with(&format!("{preferred_lang}-"));
    let is_orig = note.contains("original") || note.contains("default");

    let lang_score = if is_pref && is_orig {
        4
    } else if is_pref {
        3
    } else if is_orig || lang.is_empty() {
        2
    } else {
        0
    };

    let ac = fmt.acodec.to_lowercase();
    let codec_score = if ac.contains("opus") {
        3
    } else if ac.contains("mp4a") || ac.contains("aac") {
        2
    } else {
        1
    };

    (lang_score, codec_score, (fmt.tbr * 100.0) as u64)
}

pub fn select_stream(
    media: &ResolvedMedia,
    target_height: Option<u32>,
    hw: &HardwareCapabilities,
    audio_only: bool,
    prefer_low_fps: bool,
) -> Result<SelectedStream, String> {
    let mut audio_candidates: Vec<&FormatOption> = media
        .formats
        .iter()
        .filter(|f| f.has_audio() && !f.has_video())
        .collect();
    if audio_candidates.is_empty() {
        audio_candidates = media.formats.iter().filter(|f| f.has_audio()).collect();
    }
    let best_audio = audio_candidates
        .into_iter()
        .max_by_key(|f| audio_rank(f, "en"));

    if audio_only {
        let a = best_audio.ok_or_else(|| "No audio stream available.".to_string())?;
        return Ok(SelectedStream {
            video_url: None,
            audio_url: Some(a.url.clone()),
            height: None,
            vcodec: "none".into(),
            acodec: a.acodec.clone(),
            audio_only: true,
        });
    }

    let video_candidates: Vec<&FormatOption> =
        media.formats.iter().filter(|f| f.has_video()).collect();
    if video_candidates.is_empty() {
        return Err("No video stream available.".to_string());
    }

    let pool: Vec<&FormatOption> = if let Some(target) = target_height {
        let le: Vec<&FormatOption> = video_candidates
            .iter()
            .copied()
            .filter(|f| f.height.unwrap_or(0) <= target)
            .collect();
        if le.is_empty() {
            video_candidates
        } else {
            le
        }
    } else {
        video_candidates
    };

    let best_video = pool
        .into_iter()
        .max_by_key(|f| {
            let h = f.height.unwrap_or(0);
            let c_rank = codec_rank(&f.vcodec, hw);
            let fps_ok = if !prefer_low_fps || f.fps <= 30.0 {
                1u32
            } else {
                0u32
            };
            (h, c_rank, fps_ok, (f.fps * 10.0) as u64, (f.tbr * 100.0) as u64)
        })
        .ok_or_else(|| "No matching video format found.".to_string())?;

    let (audio_url, acodec) = if !best_video.has_audio() {
        if let Some(a) = best_audio {
            (Some(a.url.clone()), a.acodec.clone())
        } else {
            (None, "none".to_string())
        }
    } else {
        (None, best_video.acodec.clone())
    };

    Ok(SelectedStream {
        video_url: Some(best_video.url.clone()),
        audio_url,
        height: best_video.height,
        vcodec: best_video.vcodec.clone(),
        acodec,
        audio_only: false,
    })
}

#[derive(Deserialize)]
struct RawThumb {
    url: Option<String>,
}

#[derive(Deserialize)]
struct RawSearchEntry {
    id: Option<String>,
    title: Option<String>,
    channel: Option<String>,
    uploader: Option<String>,
    duration: Option<f64>,
    thumbnail: Option<String>,
    thumbnails: Option<Vec<RawThumb>>,
    url: Option<String>,
}

#[derive(Deserialize)]
struct RawSearchRoot {
    entries: Option<Vec<RawSearchEntry>>,
}

#[derive(Deserialize)]
struct RawFormat {
    url: Option<String>,
    protocol: Option<String>,
    height: Option<u32>,
    fps: Option<f64>,
    vcodec: Option<String>,
    acodec: Option<String>,
    tbr: Option<f64>,
    language: Option<String>,
    format_note: Option<String>,
}

#[derive(Deserialize)]
struct RawSubItem {
    url: Option<String>,
    ext: Option<String>,
    name: Option<String>,
}

#[derive(Deserialize)]
struct RawVideoRoot {
    id: Option<String>,
    title: Option<String>,
    channel: Option<String>,
    uploader: Option<String>,
    formats: Option<Vec<RawFormat>>,
    subtitles: Option<BTreeMap<String, Vec<RawSubItem>>>,
    automatic_captions: Option<BTreeMap<String, Vec<RawSubItem>>>,
}

pub async fn search_youtube(query: &str, max_results: usize) -> Result<Vec<VideoResult>, String> {
    let expr = format!("ytsearch{max_results}:{query}");
    let out = Command::new("yt-dlp")
        .args([
            "--quiet",
            "--no-warnings",
            "--flat-playlist",
            "--skip-download",
            "--dump-single-json",
            &expr,
        ])
        .output()
        .await
        .map_err(|e| format!("Failed to run yt-dlp: {e}"))?;

    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr);
        return Err(friendly_yt_error(&err));
    }

    let root: RawSearchRoot =
        serde_json::from_slice(&out.stdout).map_err(|e| format!("Invalid search JSON: {e}"))?;

    let mut results = Vec::new();
    for entry in root.entries.unwrap_or_default() {
        let vid = entry.id.unwrap_or_default();
        if vid.is_empty() {
            continue;
        }
        let thumb = entry.thumbnail.or_else(|| {
            entry
                .thumbnails
                .and_then(|v| v.into_iter().last())
                .and_then(|t| t.url)
        });
        let url = match entry.url {
            Some(u) if u.starts_with("http") => u,
            _ => format!("https://www.youtube.com/watch?v={vid}"),
        };
        results.push(VideoResult {
            video_id: vid,
            title: entry.title.unwrap_or_else(|| "Untitled".into()),
            channel: entry
                .channel
                .or(entry.uploader)
                .unwrap_or_else(|| "Unknown".into()),
            duration_text: format_duration(entry.duration),
            thumbnail_url: thumb,
            url,
        });
    }
    Ok(results)
}

pub async fn resolve_media(video_url: &str) -> Result<ResolvedMedia, String> {
    let out = Command::new("yt-dlp")
        .args([
            "--quiet",
            "--no-warnings",
            "--no-playlist",
            "--skip-download",
            "--dump-single-json",
            video_url,
        ])
        .output()
        .await
        .map_err(|e| format!("Failed to run yt-dlp: {e}"))?;

    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr);
        return Err(friendly_yt_error(&err));
    }

    let root: RawVideoRoot =
        serde_json::from_slice(&out.stdout).map_err(|e| format!("Invalid video JSON: {e}"))?;

    let mut formats = Vec::new();
    for f in root.formats.unwrap_or_default() {
        let Some(url) = f.url else { continue };
        if f.protocol.as_deref().unwrap_or("").starts_with("mhtml") {
            continue;
        }
        formats.push(FormatOption {
            url,
            height: f.height,
            fps: f.fps.unwrap_or(0.0),
            vcodec: normalize_vcodec(f.vcodec.as_deref()),
            acodec: f.acodec.unwrap_or_else(|| "none".into()),
            tbr: f.tbr.unwrap_or(0.0),
            language: f.language,
            format_note: f.format_note.unwrap_or_default(),
        });
    }

    let mut subtitles = Vec::new();
    for map in [root.subtitles, root.automatic_captions]
        .into_iter()
        .flatten()
    {
        for (lang, items) in map {
            let chosen = items
                .iter()
                .find(|it| {
                    matches!(it.ext.as_deref(), Some("vtt" | "srt")) && it.url.is_some()
                })
                .or_else(|| items.iter().find(|it| it.url.is_some()));
            if let Some(it) = chosen {
                if let Some(url) = &it.url {
                    subtitles.push(SubtitleTrack {
                        lang: lang.clone(),
                        name: it.name.clone().unwrap_or_else(|| lang.clone()),
                        url: url.clone(),
                    });
                }
            }
        }
    }

    Ok(ResolvedMedia {
        video_id: root.id.unwrap_or_default(),
        title: root.title.unwrap_or_else(|| "Untitled".into()),
        channel: root
            .channel
            .or(root.uploader)
            .unwrap_or_else(|| "Unknown".into()),
        formats,
        subtitles,
    })
}

fn friendly_yt_error(raw: &str) -> String {
    let low = raw.to_lowercase();
    if low.contains("sign in to confirm your age") {
        "This video is age-restricted and requires authentication.".into()
    } else if low.contains("video unavailable") || low.contains("private video") {
        "This video is unavailable or private.".into()
    } else if low.contains("network") || low.contains("name or service not known") {
        "Network error: check your internet connection.".into()
    } else {
        raw.lines().last().unwrap_or("yt-dlp failed").to_string()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_select_stream_prefers_english_and_vp9() {
        let mut codecs = BTreeSet::new();
        codecs.insert("vp9".into());
        codecs.insert("h264".into());
        let hw = HardwareCapabilities {
            vaapi_available: true,
            decode_codecs: codecs,
        };
        let media = ResolvedMedia {
            video_id: "1".into(),
            title: "Test".into(),
            channel: "Ch".into(),
            subtitles: vec![],
            formats: vec![
                FormatOption {
                    url: "https://v-av1".into(),
                    height: Some(480),
                    fps: 30.0,
                    vcodec: "av1".into(),
                    acodec: "none".into(),
                    tbr: 500.0,
                    language: None,
                    format_note: "".into(),
                },
                FormatOption {
                    url: "https://v-vp9".into(),
                    height: Some(480),
                    fps: 30.0,
                    vcodec: "vp9".into(),
                    acodec: "none".into(),
                    tbr: 400.0,
                    language: None,
                    format_note: "".into(),
                },
                FormatOption {
                    url: "https://a-es".into(),
                    height: None,
                    fps: 0.0,
                    vcodec: "none".into(),
                    acodec: "opus".into(),
                    tbr: 160.0,
                    language: Some("es".into()),
                    format_note: "Spanish".into(),
                },
                FormatOption {
                    url: "https://a-en".into(),
                    height: None,
                    fps: 0.0,
                    vcodec: "none".into(),
                    acodec: "opus".into(),
                    tbr: 128.0,
                    language: Some("en".into()),
                    format_note: "English original".into(),
                },
            ],
        };

        let sel = select_stream(&media, Some(480), &hw, false, false).unwrap();
        assert_eq!(sel.video_url.as_deref(), Some("https://v-vp9"));
        assert_eq!(sel.audio_url.as_deref(), Some("https://a-en"));
    }
}
