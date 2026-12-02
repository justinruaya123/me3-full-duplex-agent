mod rag_common;
use rag_common::{fixture, setup, turn};
use serde_json::json;

#[test]
fn document_intent_never_admits_a_naked_answer() {
    let mut s = setup();
    let original = "According to my textbook, why is x = -1.2 m?";
    let t = turn(&mut s, original);
    assert_eq!(t["intent"]["must_ground"], true);
    assert_eq!(t["intent"]["original"], original);
    assert!(s.handle(json!({"kind":"result","revision":1,"presentation":fixture()["presentation"],"sources":["S1"]})).is_err());
}
#[test]
fn unknown_version_foreign_key_and_scope_fail_closed() {
    let mut s = setup();
    turn(&mut s, "according to my textbook");
    let p = fixture()["packet"].clone();
    for (path, value) in [
        ("/version", json!(2)),
        ("/turn_key/owner_scope", json!("foreign")),
        ("/items/0/scope", json!("outside")),
        ("/items/0/span_ids/0", json!("x".repeat(bmod::FRAME_BYTES))),
    ] {
        let mut bad = p.clone();
        *bad.pointer_mut(path).unwrap() = value;
        assert!(s
            .handle(json!({"kind":"rag_packet","revision":1,"packet":bad}))
            .is_err());
    }
    assert!(s
        .handle(json!({"kind":"rag_packet","revision":1,"packet":p}))
        .is_ok());
}

#[test]
fn omitted_nullable_fields_are_not_a_version_one_grant() {
    let mut s = setup();
    turn(&mut s, "According to the textbook");
    for (pointer, field) in [("/turn_key", "epoch"), ("/items/0", "page")] {
        let mut p = fixture()["packet"].clone();
        p.pointer_mut(pointer)
            .unwrap()
            .as_object_mut()
            .unwrap()
            .remove(field);
        assert!(s
            .handle(json!({"kind":"rag_packet","revision":1,"packet":p}))
            .is_err());
    }
}
