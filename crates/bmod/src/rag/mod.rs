mod grants;
pub mod types;
use types::{bounded, EvidencePacket, RetrievalIntent, TurnKey};

#[derive(Default)]
pub(crate) struct Authority {
    identity: Option<(String, String)>,
    pub(crate) key: Option<TurnKey>,
    pub(crate) intent: Option<RetrievalIntent>,
    pub(crate) packet: Option<EvidencePacket>,
    released: Vec<grants::Record>,
}

impl Authority {
    pub(crate) fn configure(&mut self, session: &str, owner: &str) -> Result<(), &'static str> {
        if !bounded(session, 128) || !bounded(owner, 128) {
            return Err("invalid retrieval identity");
        }
        *self = Self {
            identity: Some((session.into(), owner.into())),
            ..Default::default()
        };
        Ok(())
    }

    pub(crate) fn revoke(&mut self) {
        self.key = None;
        self.packet = None;
        self.released.clear();
        self.intent = None;
    }

    pub(crate) fn reset(&mut self) {
        *self = Self {
            identity: self.identity.take(),
            ..Default::default()
        };
    }

    pub(crate) fn turn(&mut self, text: &str, revision: u64, epoch: Option<u64>) {
        let Some((session_id, owner_scope)) = self.identity.clone() else {
            return;
        };
        self.key = Some(TurnKey {
            session_id,
            owner_scope,
            revision,
            epoch,
        });
        let lower = text.to_lowercase();
        let words: Vec<&str> = lower
            .split(|c: char| !c.is_alphanumeric())
            .filter(|s| !s.is_empty())
            .collect();
        let has = |terms: &[&str]| words.iter().any(|w| terms.contains(w));
        let must_ground = lower.starts_with("/files ")
            || has(&[
                "textbook",
                "textbooks",
                "document",
                "documents",
                "slides",
                "lecture",
                "lectures",
                "handout",
                "pdf",
                "theorem",
                "diagram",
                "papers",
                "syllabus",
                "files",
                "notes",
                "worksheet",
                "workbook",
                "chapter",
                "manual",
            ]);
        let mut roles = Vec::new();
        if has(&["textbook", "textbooks", "book", "reference"]) {
            roles.push("reference".into());
        }
        if has(&["slide", "slides", "deck"]) {
            roles.push("slides".into());
        }
        let visual = has(&["diagram", "figure", "arrow", "arrows", "image", "chart"]);
        self.intent = Some(RetrievalIntent {
            version: 1,
            original: text.into(),
            resolved_query: text.into(),
            must_ground,
            scope_hints: vec![],
            required_roles: roles,
            anchors: vec![],
            visual,
            reason: None,
            deadline_ms: if visual { 750 } else { 250 },
        });
    }

    pub(crate) fn accept(&mut self, value: serde_json::Value) -> Result<(), &'static str> {
        let packet: EvidencePacket =
            serde_json::from_value(value).map_err(|_| "invalid evidence packet")?;
        let key = self.key.as_ref().ok_or("no active retrieval turn")?;
        if !packet.validate(key) || self.packet.is_some() {
            return Err("evidence packet is stale, duplicate or invalid");
        }
        let intent = self.intent.as_ref().ok_or("no active intent")?;
        if !intent
            .required_roles
            .iter()
            .all(|role| packet.required_roles.contains(role))
        {
            return Err("packet omitted a requested role");
        }
        self.packet = Some(packet);
        Ok(())
    }

    pub(crate) fn grounded(&self) -> bool {
        self.packet.is_some() || self.intent.as_ref().is_some_and(|i| i.must_ground)
    }
}
