use super::{types::bounded, Authority};
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::HashSet;

#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Record {
    pub(super) segment_id: String,
    pub(super) speech: Value,
    claim_type: String,
    pub(super) support: Vec<Support>,
}

#[derive(Clone, Debug, PartialEq, Eq, Hash, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Support {
    pub(super) evidence_id: String,
    span_id: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Grounding {
    version: u8,
    turn_key: super::types::TurnKey,
    packet_id: String,
    generation: String,
    records: Vec<Record>,
}

impl Authority {
    pub(crate) fn admit(&mut self, event: &Value, terminal: bool) -> Result<Value, &'static str> {
        let sources = event["sources"].as_array();
        let cited = sources.is_some_and(|s| !s.is_empty());
        if !self.grounded() && event.get("grounding").is_none() {
            if cited && self.key.is_some() {
                return Err("missing packet for granted sources");
            }
            return Ok(Value::Null);
        }
        let packet = self
            .packet
            .as_ref()
            .ok_or("missing verified evidence packet")?;
        let grounding: Grounding = serde_json::from_value(event["grounding"].clone())
            .map_err(|_| "invalid grounded record wrapper")?;
        if grounding.version != 1
            || grounding.turn_key != packet.turn_key
            || grounding.packet_id != packet.packet_id
            || grounding.generation != packet.generation
            || packet.items.is_empty()
            || !packet.missing_roles.is_empty()
            || grounding.records.is_empty()
            || grounding.records.len() > 8
            || !packet
                .required_roles
                .iter()
                .all(|r| packet.items.iter().any(|i| &i.role == r))
        {
            return Err("stale or insufficient evidence packet");
        }
        let sources = sources.ok_or("missing packet sources")?;
        if sources.len() != packet.items.len()
            || packet
                .items
                .iter()
                .any(|i| !sources.iter().any(|s| s.as_str() == Some(&i.evidence_id)))
        {
            return Err("packet source list differs from granted sources");
        }
        let speech: &[Value] = if terminal {
            event["presentation"]["speech"]
                .as_array()
                .ok_or("missing speech records")?
        } else {
            std::slice::from_ref(&event["segment"])
        };
        if grounding.records.len() != speech.len()
            || (!self.released.is_empty() && !grounding.records.starts_with(&self.released))
        {
            return Err("changed or missing released record");
        }
        let mut ids = HashSet::new();
        for (r, s) in grounding.records.iter().zip(speech) {
            if !bounded(&r.segment_id, 128)
                || !ids.insert(&r.segment_id)
                || &r.speech != s
                || !matches!(r.claim_type.as_str(), "source_claim" | "derived")
                || r.support.is_empty()
                || r.support.len() > 16
                || r.support.iter().collect::<HashSet<_>>().len() != r.support.len()
            {
                return Err("invalid grounded claim");
            }
            let claims = s["evidence_ids"].as_array().ok_or("missing evidence ids")?;
            let supported: HashSet<_> = r
                .support
                .iter()
                .map(|pair| pair.evidence_id.as_str())
                .collect();
            if claims.len() != supported.len()
                || supported
                    .iter()
                    .any(|id| !claims.iter().any(|s| s.as_str() == Some(*id)))
                || r.support.iter().any(|h| {
                    !packet
                        .items
                        .iter()
                        .any(|i| i.evidence_id == h.evidence_id && i.span_ids.contains(&h.span_id))
                })
            {
                return Err("record refers to an unserved evidence span");
            }
        }
        if terminal
            && !packet.required_roles.iter().all(|role| {
                packet.items.iter().any(|item| {
                    &item.role == role
                        && grounding
                            .records
                            .iter()
                            .any(|r| r.support.iter().any(|h| h.evidence_id == item.evidence_id))
                })
            })
        {
            return Err("terminal speech left a requested evidence role unsupported");
        }
        let ids: Vec<&str> = grounding
            .records
            .iter()
            .skip(self.released.len())
            .map(|r| r.segment_id.as_str())
            .collect();
        let delivery = json!({"version":1,"turn_key":packet.turn_key,"packet_id":packet.packet_id,"segment_ids":ids});
        self.released = grounding.records;
        Ok(delivery)
    }
}
