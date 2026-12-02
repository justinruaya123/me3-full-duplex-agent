//! One local control session. Audio and inference adapters never own an output lease.
mod presentation;
pub mod rag;

use serde_json::{json, Value};
use std::collections::VecDeque;

#[derive(Default)]
pub struct Session {
    rag: rag::Authority,
    revision: u64,
    active: bool,
    epoch: Option<u64>,
    last_epoch: Option<u64>,
    utterance: Option<String>,
    final_text: Option<String>,
    question: String,
    first_segment: Option<Value>,
    pending_delivery: Option<String>,
    history: VecDeque<(String, String)>,
}

const TURN_CHARS: usize = 4000;
const HISTORY_TURNS: usize = 6;
pub const FRAME_BYTES: usize = 131_072;

fn field<'a>(event: &'a Value, name: &str, max: usize) -> Result<&'a str, &'static str> {
    event[name]
        .as_str()
        .filter(|s| !s.trim().is_empty() && s.chars().count() <= max)
        .ok_or("invalid or missing event field")
}

impl Session {
    fn revoke(&mut self) {
        self.rag.revoke();
        self.active = false;
        self.epoch = None;
        self.pending_delivery = None;
        self.first_segment = None;
    }

    fn remember(&mut self, text: String) {
        if self.history.len() >= HISTORY_TURNS {
            self.history.pop_front();
        }
        self.history.push_back((self.question.clone(), text));
        // A UTF-8 byte is a conservative upper bound for a byte-tokenizer token.
        while serde_json::to_vec(&self.history).is_ok_and(|wire| wire.len() > 1200) {
            self.history.pop_front();
        }
    }

    fn turn(&mut self, text: &str, epoch: Option<u64>) -> Result<Value, &'static str> {
        self.revoke();
        self.utterance = None;
        self.final_text = None;
        self.revision = self
            .revision
            .checked_add(1)
            .ok_or("session revision exhausted")?;
        self.epoch = epoch;
        self.active = true;
        self.question = text.trim().to_owned();
        self.rag.turn(text, self.revision, epoch);
        let mut event = json!({"op":"answer","revision":self.revision,"epoch":self.epoch,"text":self.question,"history":self.history});
        if self.rag.key.is_some() {
            event["turn_key"] = json!(self.rag.key);
            event["intent"] = json!(self.rag.intent);
        }
        Ok(event)
    }

    pub fn handle(&mut self, e: Value) -> Result<Value, &'static str> {
        let idle = json!({"op":"idle"});
        match field(&e, "kind", 32)? {
            "rag_session" => {
                if e["version"].as_u64() != Some(1) {
                    return Err("unsupported retrieval version");
                }
                self.rag.configure(
                    field(&e, "session_id", 128)?,
                    field(&e, "owner_scope", 128)?,
                )?;
                self.revoke();
                self.history.clear();
                self.utterance = None;
                self.final_text = None;
                return Ok(json!({"op":"rag_ready","version":1}));
            }
            "rag_delivery" | "rag_select" => self.rag.receipt(e)?,
            "rag_packet" => {
                if !self.active || e["revision"].as_u64() != Some(self.revision) {
                    return Ok(idle);
                }
                self.rag.accept(e["packet"].clone())?;
            }
            "reset" => {
                self.rag.reset();
                *self = Self {
                    revision: self.revision,
                    rag: std::mem::take(&mut self.rag),
                    ..Self::default()
                };
            }
            "revoke" => {
                self.revoke();
                self.utterance = None;
                self.final_text = None;
            }
            "onset" => {
                self.utterance = Some(field(&e, "id", 128)?.into());
                self.final_text = None;
            }
            "partial" => {}
            "discard" if self.utterance.as_deref() == e["id"].as_str() => {
                self.utterance = None;
                self.final_text = None;
            }
            "final" if self.utterance.as_deref() == Some(field(&e, "id", 128)?) => {
                self.final_text = Some(field(&e, "text", TURN_CHARS)?.into());
            }
            "commit" => {
                let id = field(&e, "id", 128)?;
                let text = field(&e, "text", TURN_CHARS)?.trim();
                let epoch = e["epoch"].as_u64().ok_or("invalid playback epoch")?;
                if self.utterance.as_deref() == Some(id)
                    && self.final_text.as_deref().map(str::trim) == Some(text)
                    && self.last_epoch.is_none_or(|last| epoch > last)
                {
                    self.last_epoch = Some(epoch);
                    let original = self
                        .final_text
                        .take()
                        .ok_or("missing committed transcript")?;
                    return self.turn(&original, Some(epoch));
                }
            }
            "discard" | "final" => {}
            "typed" => return self.turn(field(&e, "text", TURN_CHARS)?, None),
            "played" if e["revision"].as_u64() == Some(self.revision) => {
                if let Some(text) = self.pending_delivery.take() {
                    self.remember(text);
                }
            }
            "played" => {}
            "segment" => {
                if !self.active
                    || self.epoch.is_none()
                    || self.epoch != e["epoch"].as_u64()
                    || Some(self.revision) != e["revision"].as_u64()
                    || self.first_segment.is_some()
                {
                    return Ok(idle);
                }
                let segment = &e["segment"];
                let record = json!({"sources": e["sources"], "presentation":{
                    "kind":"answer","speech":[segment],"visuals":[],"terminal":true}});
                let (text, _) = presentation::validate(&record)?;
                if e["sources"].as_array().is_some_and(|s| !s.is_empty())
                    && segment["evidence_ids"].as_array().is_none_or(Vec::is_empty)
                {
                    return Err("grounded speech requires a source");
                }
                let delivery = self.rag.admit(&e, false)?;
                self.first_segment = Some(segment.clone());
                return Ok(
                    json!({"op":"speak","delivery":delivery,"epoch":self.epoch,"revision":self.revision,"audio":text}),
                );
            }
            "result" => {
                if !self.active || e["revision"].as_u64() != Some(self.revision) {
                    return Ok(idle);
                }
                let kind = e["presentation"]["kind"].as_str();
                let reason = e["decision_reason"].as_str();
                if self.rag.grounded() && kind != Some("answer") {
                    let approved = match kind {
                        Some("progress") => matches!(reason, Some("catalog" | "job_status")),
                        Some("clarification" | "error") => matches!(
                            reason,
                            Some(
                                "no_match"
                                    | "missing_role"
                                    | "missing_header"
                                    | "ambiguous_anchor"
                                    | "undelivered_focus"
                                    | "scope_unavailable"
                                    | "source_changed"
                                    | "timeout"
                                    | "provider_unavailable"
                                    | "index_not_ready"
                                    | "visual_unavailable"
                                    | "budget_exhausted"
                                    | "unsupported_claim"
                            )
                        ),
                        _ => false,
                    };
                    if !approved {
                        return Err("grounded status requires a host decision");
                    }
                }
                let (speech, visuals) = presentation::validate(&e)?;
                if reason == Some("source_changed") {
                    self.rag.forget_sources();
                    self.first_segment = None;
                }

                let audio = if let Some(first) = &self.first_segment {
                    if e["presentation"]["kind"] != "answer"
                        || &e["presentation"]["speech"][0] != first
                    {
                        return Err("terminal speech differs from the released segment");
                    }
                    speech
                        .strip_prefix(first["text"].as_str().unwrap_or("").trim())
                        .ok_or("inconsistent first segment")?
                        .trim_start()
                } else {
                    speech.as_str()
                };
                let delivery = if e["presentation"]["kind"] == "answer" {
                    self.rag.admit(&e, true)?
                } else {
                    if e.get("grounding").is_some()
                        || (self.rag.key.is_some()
                            && e["sources"].as_array().is_some_and(|s| !s.is_empty()))
                    {
                        return Err("non-answer cannot establish grounded delivery");
                    }
                    Value::Null
                };
                self.active = false;
                if delivery.is_null() && e["presentation"]["kind"] == "answer" {
                    self.pending_delivery = Some(speech.clone());
                }
                return Ok(
                    json!({"op":"present","delivery":delivery,"revision":self.revision,"epoch":self.epoch,"speech":speech,"audio":audio,"visuals":visuals}),
                );
            }
            _ => return Err("unknown session event"),
        }
        Ok(idle)
    }
}
