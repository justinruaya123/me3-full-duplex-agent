use super::types::{AdapterEvent, Anchor, DeliveryStatus, EvidenceItem, Modality, RetrievalIntent};
use super::Authority;
use serde_json::{json, Value};
use std::collections::HashSet;

#[derive(Default)]
pub(super) struct Focus {
    anchors: Vec<Anchor>,
    subject: String,
    visual: bool,
    document_context: bool,
}

fn course_id(word: &str, next: Option<&str>) -> Option<String> {
    let split = word
        .find(|c: char| c.is_ascii_digit())
        .unwrap_or(word.len());
    let prefix = &word[..split];
    let number = if split == word.len() {
        next?
    } else {
        &word[split..]
    };
    if !(2..=6).contains(&prefix.len())
        || !prefix.bytes().all(|b| b.is_ascii_alphabetic())
        || !(2..=3).contains(&number.len())
        || !number.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    if !prefix.bytes().all(|b| b.is_ascii_uppercase())
        && !["cs", "ee", "ai", "math", "phys", "chem", "ece", "eng"]
            .contains(&prefix.to_lowercase().as_str())
    {
        return None;
    }
    Some(format!("courses/{}{number}", prefix.to_lowercase()))
}

impl Focus {
    pub(super) fn clear_anchors(&mut self) {
        *self = Self {
            document_context: true,
            ..Default::default()
        };
    }

    pub(super) fn resolve(&mut self, text: &str) -> RetrievalIntent {
        let lower = text.to_lowercase();
        let words: Vec<_> = lower
            .split(|c: char| !c.is_alphanumeric())
            .filter(|s| !s.is_empty())
            .collect();
        let literals: Vec<_> = text
            .split(|c: char| !c.is_alphanumeric())
            .filter(|s| !s.is_empty())
            .collect();
        let has = |terms: &[&str]| words.iter().any(|w| terms.contains(w));
        let mut scopes = Vec::new();
        for (i, word) in literals.iter().enumerate() {
            let scope = if word.len() == 4
                && word.starts_with("20")
                && word.bytes().all(|b| b.is_ascii_digit())
            {
                Some(format!("versions/{word}"))
            } else {
                course_id(word, literals.get(i + 1).copied())
            };
            if let Some(s) = scope {
                if !scopes.contains(&s) {
                    scopes.push(s);
                }
            }
        }
        let new_topic = lower.starts_with("new topic")
            || lower.starts_with("switch topics")
            || lower.starts_with("/lookup ");
        let deictic = has(&[
            "that", "those", "its", "it", "there", "other", "instead", "again", "continue",
        ]) || [
            "what about",
            "why does",
            "explain further",
            "tell me more",
            "go on",
        ]
        .iter()
        .any(|p| lower.starts_with(p));
        let named_file = lower.split_whitespace().any(|word| {
            let word = word.trim_matches(|c: char| !c.is_alphanumeric());
            word.rsplit_once('.').is_some_and(|(stem, ext)| {
                !stem.is_empty()
                    && matches!(
                        ext,
                        "adoc"
                            | "csv"
                            | "docx"
                            | "htm"
                            | "html"
                            | "ipynb"
                            | "jpeg"
                            | "jpg"
                            | "json"
                            | "jsonl"
                            | "log"
                            | "markdown"
                            | "md"
                            | "org"
                            | "pdf"
                            | "png"
                            | "pptx"
                            | "rst"
                            | "tex"
                            | "text"
                            | "toml"
                            | "tsv"
                            | "txt"
                            | "xlsx"
                            | "xml"
                            | "yaml"
                            | "yml"
                    )
            })
        });
        let follows = self.document_context && deictic && !new_topic && !named_file;
        let document = has(&[
            "textbook",
            "textbooks",
            "document",
            "documents",
            "file",
            "files",
            "slide",
            "slides",
            "lecture",
            "lectures",
            "handout",
            "pdf",
            "diagram",
            "figure",
            "paper",
            "papers",
            "syllabus",
            "notes",
            "worksheet",
            "workbook",
            "chapter",
            "manual",
            "book",
            "course",
            "source",
            "sources",
            "page",
            "reference",
        ]);
        let names_collection = scopes.iter().any(|s| s.starts_with("courses/"))
            || (!scopes.is_empty() && has(&["version", "edition", "theory", "syllabus"]));
        let grounded = !lower.starts_with("/lookup ")
            && (document || named_file || follows || names_collection);
        if !grounded {
            scopes.clear();
        }
        let mut roles = vec![];
        if has(&[
            "reference",
            "references",
            "textbook",
            "textbooks",
            "book",
            "books",
        ]) {
            roles.push("reference".to_owned());
        }
        if has(&["slides", "slide", "deck", "decks"]) {
            roles.push("slides".to_owned());
        }
        let role_switch =
            follows && !roles.is_empty() && self.anchors.iter().any(|a| !roles.contains(&a.role));
        let inherit = follows && scopes.is_empty();
        let visual = has(&["diagram", "figure", "arrow", "arrows", "image", "chart"])
            || (inherit && self.visual);
        let anchors = if inherit && !role_switch {
            self.anchors.clone()
        } else {
            vec![]
        };
        if inherit {
            for a in &self.anchors {
                let mut scope = a.scope.as_str();
                if role_switch {
                    if let Some((parent, "slides" | "reference")) = scope.rsplit_once('/') {
                        scope = parent;
                    }
                }
                if !scopes.iter().any(|s| s == scope) {
                    scopes.push(scope.to_owned());
                }
            }
            if roles.is_empty() {
                for a in &anchors {
                    if !roles.contains(&a.role) {
                        roles.push(a.role.clone());
                    }
                }
            }
        }
        let reason = if grounded && lower.contains("other arrow") {
            Some("ambiguous_anchor")
        } else if inherit && self.anchors.is_empty() {
            Some("undelivered_focus")
        } else {
            None
        };
        let resolved_query = if follows && !self.subject.is_empty() {
            format!("{} {}", text, self.subject)
        } else {
            text.to_owned()
        };
        if !inherit {
            *self = Self::default();
        }
        self.document_context = grounded;
        RetrievalIntent {
            version: 1,
            original: text.into(),
            resolved_query,
            must_ground: grounded,
            scope_hints: scopes,
            required_roles: roles,
            anchors,
            visual,
            reason,
            deadline_ms: if visual { 750 } else { 250 },
        }
    }
}

pub(super) fn scope_matches(requested: &str, permitted: &str) -> bool {
    let norm = |s: &str| s.to_ascii_lowercase().replace([' ', '_', '-'], "");
    let a = norm(requested);
    let b = norm(permitted);
    a == "."
        || a == b
        || b.strip_prefix(&a)
            .is_some_and(|suffix| suffix.starts_with('/'))
}

impl Authority {
    fn focus_items(&mut self, items: Vec<EvidenceItem>, subject: &str) -> Result<(), &'static str> {
        let packet = self.packet.as_ref().ok_or("missing evidence packet")?;
        let anchors: Vec<_> = items
            .into_iter()
            .map(|i| Anchor {
                source_id: i.source_id,
                source_digest: i.source_digest,
                generation: packet.generation.clone(),
                scope: i.scope,
                page: i.page,
                section: i.section,
                role: i.role,
            })
            .collect();
        let subject = subject.chars().take(256).collect::<String>();
        let visual = self.intent.as_ref().is_some_and(|i| i.visual);
        if serde_json::to_vec(
            &json!({"anchors":&anchors,"subject":&subject,"visual":visual,"document_context":true}),
        )
        .map_err(|_| "invalid retrieval focus")?
        .len()
            > 4096
        {
            self.focus = Focus {
                document_context: true,
                ..Default::default()
            };
            return Ok(());
        }
        self.focus = Focus {
            anchors,
            subject,
            visual,
            document_context: true,
        };
        Ok(())
    }

    pub(crate) fn receipt(&mut self, e: Value) -> Result<(), &'static str> {
        let adapter: AdapterEvent =
            serde_json::from_value(e).map_err(|_| "invalid adapter receipt")?;
        let (version, key, packet_id) = match &adapter {
            AdapterEvent::Delivery {
                version,
                turn_key,
                packet_id,
                ..
            }
            | AdapterEvent::Selection {
                version,
                turn_key,
                packet_id,
                ..
            } => (*version, turn_key, packet_id),
        };
        if version != 1 {
            return Err("unsupported delivery receipt");
        }
        let Some(packet) = self.packet.as_ref() else {
            return Ok(());
        };
        if *key != packet.turn_key || packet_id != &packet.packet_id {
            return Ok(());
        }
        let (segment_id, status, modality) = match adapter {
            AdapterEvent::Selection { evidence_id, .. } => {
                let item = packet
                    .items
                    .iter()
                    .find(|i| i.evidence_id == evidence_id)
                    .ok_or("unavailable selected source")?
                    .clone();
                let topic = if item.section.is_empty()
                    || item.section.starts_with(&format!("{}.", packet.generation))
                {
                    item.source_id.clone()
                } else {
                    item.section.clone()
                };
                return self.focus_items(vec![item], &topic);
            }
            AdapterEvent::Delivery {
                segment_id,
                status,
                modality,
                ..
            } => (segment_id, status, modality),
        };
        let record = self
            .released
            .iter()
            .find(|r| r.segment_id == segment_id)
            .ok_or("unadmitted delivery segment")?;
        if self.final_receipts.contains(&segment_id) {
            return Ok(());
        }
        match status {
            DeliveryStatus::Queued | DeliveryStatus::Started => return Ok(()),
            DeliveryStatus::Interrupted | DeliveryStatus::Unknown => {
                self.final_receipts.insert(segment_id);
                return Ok(());
            }
            DeliveryStatus::Completed
                if matches!(modality, Modality::CascadedPcm | Modality::Console) => {}
            DeliveryStatus::Completed => return Err("unsupported completion capability"),
        }
        self.final_receipts.insert(segment_id);
        let ids: HashSet<_> = record.support.iter().map(|h| &h.evidence_id).collect();
        let items: Vec<_> = packet
            .items
            .iter()
            .filter(|i| ids.contains(&i.evidence_id))
            .cloned()
            .collect();
        let text = if !record.speech["after_visual_id"].is_null() {
            record.speech["text_without_visual"].as_str()
        } else {
            record.speech["text"].as_str()
        }
        .unwrap_or("");
        let mut subject = items
            .iter()
            .map(|i| i.section.as_str())
            .filter(|s| !s.is_empty() && !s.starts_with(&format!("{}.", packet.generation)))
            .collect::<Vec<_>>()
            .join(" ");
        if subject.is_empty() {
            subject = text.chars().take(256).collect();
        }
        self.focus_items(items, &subject)
    }
}
