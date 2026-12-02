use serde::{Deserialize, Serialize};
use std::collections::HashSet;

fn nullable<'de, D: serde::Deserializer<'de>, T: Deserialize<'de>>(
    deserializer: D,
) -> Result<Option<T>, D::Error> {
    Option::<T>::deserialize(deserializer)
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TurnKey {
    pub session_id: String,
    pub owner_scope: String,
    pub revision: u64,
    #[serde(deserialize_with = "nullable")]
    pub epoch: Option<u64>,
}

pub(crate) fn bounded(value: &str, max: usize) -> bool {
    !value.trim().is_empty() && value.len() <= max && !value.chars().any(char::is_control)
}

fn unique(values: &[String], limit: usize, length: usize) -> bool {
    values.len() <= limit
        && values.iter().all(|v| bounded(v, length))
        && values.iter().collect::<HashSet<_>>().len() == values.len()
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EvidenceItem {
    pub evidence_id: String,
    pub source_id: String,
    pub source_digest: String,
    pub scope: String,
    #[serde(deserialize_with = "nullable")]
    pub page: Option<u32>,
    pub section: String,
    pub role: String,
    pub span_ids: Vec<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EvidencePacket {
    pub version: u8,
    pub packet_id: String,
    pub turn_key: TurnKey,
    pub generation: String,
    pub query_scope_fingerprint: String,
    pub eligible_scopes: Vec<String>,
    pub items: Vec<EvidenceItem>,
    pub required_roles: Vec<String>,
    pub missing_roles: Vec<String>,
    pub source_verified: bool,
}

impl EvidencePacket {
    pub(crate) fn validate(&self, key: &TurnKey) -> bool {
        let mut ids = HashSet::new();
        self.version == 1
            && &self.turn_key == key
            && self.source_verified
            && bounded(&self.packet_id, 128)
            && bounded(&self.generation, 160)
            && bounded(&self.query_scope_fingerprint, 160)
            && unique(&self.eligible_scopes, 4, 512)
            && unique(&self.required_roles, 4, 80)
            && unique(&self.missing_roles, 4, 80)
            && self
                .missing_roles
                .iter()
                .all(|r| self.required_roles.contains(r))
            && self.items.len() <= 4
            && self.items.iter().all(|i| {
                bounded(&i.evidence_id, 128)
                    && ids.insert(&i.evidence_id)
                    && bounded(&i.source_id, 1024)
                    && !i.source_id.contains('\\')
                    && i.source_id.as_bytes().get(1) != Some(&b':')
                    && !i
                        .source_id
                        .split('/')
                        .any(|part| matches!(part, "" | "." | ".."))
                    && (i.scope == "."
                        || i.source_id == i.scope
                        || i.source_id
                            .strip_prefix(&i.scope)
                            .is_some_and(|s| s.starts_with('/')))
                    && i.source_digest.len() == 64
                    && i.source_digest.bytes().all(|b| b.is_ascii_hexdigit())
                    && self.eligible_scopes.contains(&i.scope)
                    && i.page != Some(0)
                    && i.section.len() <= 256
                    && !i.section.chars().any(char::is_control)
                    && bounded(&i.role, 80)
                    && !i.span_ids.is_empty()
                    && unique(&i.span_ids, 16, 160)
            })
    }
}

#[derive(Clone, Debug, Serialize)]
pub struct RetrievalIntent {
    pub version: u8,
    pub original: String,
    pub resolved_query: String,
    pub must_ground: bool,
    pub scope_hints: Vec<String>,
    pub required_roles: Vec<String>,
    pub anchors: Vec<Anchor>,
    pub visual: bool,
    pub reason: Option<&'static str>,
    pub deadline_ms: u64,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Anchor {
    pub source_id: String,
    pub source_digest: String,
    pub generation: String,
    pub scope: String,
    pub page: Option<u32>,
    pub section: String,
    pub role: String,
}

#[derive(Debug, Deserialize)]
#[serde(tag = "kind", deny_unknown_fields)]
pub(super) enum AdapterEvent {
    #[serde(rename = "rag_delivery")]
    Delivery {
        version: u8,
        turn_key: TurnKey,
        packet_id: String,
        segment_id: String,
        status: DeliveryStatus,
        modality: Modality,
    },
    #[serde(rename = "rag_select")]
    Selection {
        version: u8,
        turn_key: TurnKey,
        packet_id: String,
        evidence_id: String,
    },
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
pub(super) enum DeliveryStatus {
    Queued,
    Started,
    Completed,
    Interrupted,
    Unknown,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "snake_case")]
pub(super) enum Modality {
    CascadedPcm,
    NativeLive,
    Console,
}
