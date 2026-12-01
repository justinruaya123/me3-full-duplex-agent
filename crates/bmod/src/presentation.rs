use serde::Deserialize;
use serde_json::Value;
use std::collections::HashSet;

// A nullable JSON field must still be present in PresentationV1.
fn nullable<'de, D: serde::Deserializer<'de>>(d: D) -> Result<Option<String>, D::Error> {
    Option::deserialize(d)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Speech {
    text: String,
    #[serde(deserialize_with = "nullable")]
    after_visual_id: Option<String>,
    #[serde(deserialize_with = "nullable")]
    text_without_visual: Option<String>,
    evidence_ids: Vec<String>,
}

#[derive(Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Visual {
    id: String,
    kind: String,
    title: String,
    #[serde(deserialize_with = "nullable")]
    markdown: Option<String>,
    columns: Vec<String>,
    rows: Vec<Vec<String>>,
    #[serde(deserialize_with = "nullable")]
    source_ref: Option<String>,
    #[serde(deserialize_with = "nullable")]
    artifact_ref: Option<String>,
    evidence_ids: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Presentation {
    kind: String,
    terminal: bool,
    speech: Vec<Speech>,
    visuals: Vec<Visual>,
}

fn plain(s: &str) -> bool {
    let lower = s.to_ascii_lowercase();
    !s.trim().is_empty()
        && s.chars().count() <= 4000
        && !s.chars().any(char::is_control)
        && !["`", "~~~", "<", ">", "://", "www.", "](", "|", "{", "}"]
            .iter()
            .any(|v| lower.contains(v))
}

pub(crate) fn validate(event: &Value) -> Result<(String, Vec<Visual>), &'static str> {
    let p: Presentation = serde_json::from_value(event["presentation"].clone())
        .map_err(|_| "invalid presentation structure")?;
    if !p.terminal
        || !matches!(
            p.kind.as_str(),
            "answer" | "clarification" | "error" | "progress"
        )
        || p.speech.len() > 8
        || p.visuals.len() > 8
        || (p.speech.is_empty() && p.visuals.is_empty())
    {
        return Err("invalid presentation limits");
    }
    // This list comes from the local retriever, outside the model-owned object.
    let evidence: Vec<String> = match event.get("sources") {
        Some(s) => serde_json::from_value(s.clone()).map_err(|_| "invalid source grants")?,
        None => Vec::new(),
    };
    let allowed = |refs: &[String]| refs.len() <= 16 && refs.iter().all(|id| evidence.contains(id));
    let mut visual_ids = HashSet::new();
    for v in &p.visuals {
        if v.id.is_empty()
            || v.id.len() > 80
            || !visual_ids.insert(&v.id)
            || !plain(&v.title)
            || !allowed(&v.evidence_ids)
            || v.artifact_ref.is_some()
        {
            return Err("invalid visual reference");
        }
        let valid = match v.kind.as_str() {
            "source_view" => {
                v.source_ref
                    .as_ref()
                    .is_some_and(|id| evidence.contains(id))
                    && v.markdown.is_none()
            }
            "markdown" => {
                v.markdown.as_ref().is_some_and(|s| s.len() <= 8192) && v.source_ref.is_none()
            }
            "table" => {
                v.source_ref.is_none()
                    && v.markdown.is_none()
                    && !v.columns.is_empty()
                    && v.columns.len() <= 12
                    && v.rows.len() <= 64
                    && v.rows.iter().all(|r| r.len() == v.columns.len())
            }
            _ => false,
        };
        if !valid {
            return Err("unsupported or invalid visual");
        }
    }
    let mut speech = Vec::new();
    for s in &p.speech {
        if !plain(&s.text)
            || !allowed(&s.evidence_ids)
            || s.text_without_visual.as_deref().is_some_and(|v| !plain(v))
        {
            return Err("invalid speech record");
        }
        // The terminal adapter has no renderer acknowledgment. Use the provided accessible version.
        let text = if let Some(id) = &s.after_visual_id {
            if !visual_ids.contains(id) {
                return Err("missing visual dependency");
            }
            s.text_without_visual
                .as_ref()
                .ok_or("missing speech for unavailable visual")?
        } else {
            &s.text
        };
        speech.push(text.trim());
    }
    let text = speech.join(" ");
    if text.chars().count() > 4000 {
        return Err("speech exceeds the playback budget");
    }
    Ok((text, p.visuals))
}
