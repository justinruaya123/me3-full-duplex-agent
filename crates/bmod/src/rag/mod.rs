mod focus;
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
    focus: focus::Focus,
    final_receipts: std::collections::HashSet<String>,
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
        self.final_receipts.clear();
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
        self.intent = Some(self.focus.resolve(text));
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
        if intent.reason.is_some()
            || (!intent.scope_hints.is_empty()
                && (packet.eligible_scopes.iter().any(|scope| {
                    !intent
                        .scope_hints
                        .iter()
                        .any(|hint| focus::scope_matches(hint, scope))
                }) || intent.scope_hints.iter().any(|hint| {
                    !packet
                        .eligible_scopes
                        .iter()
                        .any(|scope| focus::scope_matches(hint, scope))
                })))
        {
            return Err("packet does not cover requested scope");
        }
        if intent.anchors.iter().any(|anchor| {
            anchor.generation != packet.generation
                || !packet.items.iter().any(|i| {
                    i.source_id == anchor.source_id && i.source_digest == anchor.source_digest
                })
        }) {
            return Err("inherited anchor no longer verified");
        }
        self.packet = Some(packet);
        Ok(())
    }

    pub(crate) fn forget_sources(&mut self) {
        self.focus.clear_anchors();
        self.revoke();
    }

    pub(crate) fn grounded(&self) -> bool {
        self.packet.is_some() || self.intent.as_ref().is_some_and(|i| i.must_ground)
    }
}
