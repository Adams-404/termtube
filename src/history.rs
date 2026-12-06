use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HistoryItem {
    pub video_id: String,
    pub title: String,
    pub channel: String,
    pub duration_text: String,
    pub url: String,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct HistoryStore {
    pub searches: Vec<String>,
    pub played: Vec<HistoryItem>,
}

fn history_path() -> PathBuf {
    let base = dirs::data_local_dir().unwrap_or_else(|| PathBuf::from("."));
    base.join("termtube").join("history.json")
}

impl HistoryStore {
    pub fn load() -> Self {
        match fs::read_to_string(history_path()) {
            Ok(text) => serde_json::from_str(&text).unwrap_or_default(),
            Err(_) => Self::default(),
        }
    }

    pub fn save(&self) {
        let path = history_path();
        if let Some(parent) = path.parent() {
            let _ = fs::create_dir_all(parent);
        }
        if let Ok(json) = serde_json::to_string_pretty(self) {
            let _ = fs::write(path, json);
        }
    }

    pub fn add_search(&mut self, query: &str) {
        let q = query.trim().to_string();
        if q.is_empty() {
            return;
        }
        self.searches.retain(|s| s != &q);
        self.searches.insert(0, q);
        self.searches.truncate(25);
        self.save();
    }

    pub fn add_played(&mut self, item: HistoryItem) {
        self.played.retain(|p| p.video_id != item.video_id);
        self.played.insert(0, item);
        self.played.truncate(30);
        self.save();
    }
}
