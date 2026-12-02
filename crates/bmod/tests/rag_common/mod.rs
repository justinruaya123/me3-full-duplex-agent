use bmod::Session;
use serde_json::{json, Value};

pub fn setup() -> Session {
    let mut s = Session::default();
    s.handle(
        json!({"kind":"rag_session","version":1,"session_id":"session","owner_scope":"owner"}),
    )
    .unwrap();
    s
}

pub fn turn(s: &mut Session, text: &str) -> Value {
    s.handle(json!({"kind":"typed","text":text})).unwrap()
}

pub fn fixture() -> Value {
    serde_json::from_str(include_str!(
        "../../../..//tests/fixtures/voice_rag/contracts/v1.json"
    ))
    .unwrap()
}
