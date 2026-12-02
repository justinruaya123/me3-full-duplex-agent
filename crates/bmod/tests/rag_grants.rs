mod rag_common;
use rag_common::{fixture, setup, turn};
use serde_json::{json, Value};

fn release(f: &Value) -> Value {
    json!({"kind":"result","revision":1,"presentation":f["presentation"],"grounding":f["grounding"],"sources":["S1"]})
}

#[test]
fn terminal_answer_requires_exact_span_packet_and_role_coverage() {
    let f = fixture();
    let mut s = setup();
    turn(&mut s, "According to my textbook why?");
    let mut release = release(&f);
    assert!(s.handle(release.clone()).is_err());
    s.handle(json!({"kind":"rag_packet","revision":1,"packet":f["packet"]}))
        .unwrap();
    for (path, bad) in [
        ("/grounding/generation", json!("older")),
        ("/grounding/packet_id", json!("foreign")),
        ("/grounding/turn_key/owner_scope", json!("foreign")),
        (
            "/grounding/records/0/support/0/span_id",
            json!("not-served"),
        ),
        ("/grounding/records/0/speech/text", json!("Different.")),
        ("/sources/0", json!("invented")),
    ] {
        let mut msg = release.clone();
        *msg.pointer_mut(path).unwrap() = bad;
        assert!(s.handle(msg).is_err(), "{path}");
    }
    assert_eq!(
        s.handle(release.clone()).unwrap()["speech"],
        "The slope is negative."
    );
    let mut s = setup();
    turn(&mut s, "Compare my textbook and slides");
    let mut p = f["packet"].clone();
    p["required_roles"] = json!(["reference", "slides"]);
    p["missing_roles"] = json!(["slides"]);
    s.handle(json!({"kind":"rag_packet","revision":1,"packet":p}))
        .unwrap();
    assert!(s.handle(release.take()).is_err());
}

#[test]
fn duplicate_ids_and_changed_released_terminal_rejected() {
    let mut s = setup();
    s.handle(json!({"kind":"onset","id":"a"})).unwrap();
    s.handle(json!({"kind":"final","id":"a","text":"according to my textbook"}))
        .unwrap();
    s.handle(json!({"kind":"commit","id":"a","text":"according to my textbook","epoch":1}))
        .unwrap();
    let mut f = fixture();
    f["packet"]["turn_key"]["epoch"] = json!(1);
    f["grounding"]["turn_key"]["epoch"] = json!(1);
    s.handle(json!({"kind":"rag_packet","revision":1,"packet":f["packet"]}))
        .unwrap();
    let speak = json!({"kind":"segment","revision":1,"epoch":1,"segment":f["presentation"]["speech"][0],"sources":["S1"],"grounding":f["grounding"]});
    assert_eq!(s.handle(speak.clone()).unwrap()["op"], "speak");
    assert_ne!(s.handle(speak).unwrap()["op"], "speak");
    let mut changed = release(&f);
    changed["grounding"]["records"][0]["segment_id"] = json!("different");
    assert!(s.handle(changed).is_err());
    let mut dup = release(&f);
    dup["grounding"]["records"]
        .as_array_mut()
        .unwrap()
        .push(f["grounding"]["records"][0].clone());
    dup["presentation"]["speech"]
        .as_array_mut()
        .unwrap()
        .push(f["presentation"]["speech"][0].clone());
    assert!(s.handle(dup).is_err());
    assert_eq!(s.handle(release(&f)).unwrap()["audio"], "");
}

#[test]
fn source_change_after_release_revokes_audio_grants_and_does_not_seed_focus() {
    let mut s = setup();
    for message in [
        json!({"kind":"onset","id":"one"}),
        json!({"kind":"final","id":"one","text":"according to my textbook"}),
        json!({"kind":"commit","id":"one","text":"according to my textbook","epoch":2}),
    ] {
        s.handle(message).unwrap();
    }
    let mut f = fixture();
    f["packet"]["turn_key"]["epoch"] = json!(2);
    f["grounding"]["turn_key"]["epoch"] = json!(2);
    s.handle(json!({"kind":"rag_packet","revision":1,"packet":f["packet"]}))
        .unwrap();
    let e=s.handle(json!({"kind":"segment","revision":1,"epoch":2,"segment":f["presentation"]["speech"][0],"sources":["S1"],"grounding":f["grounding"]})).unwrap();
    let mut p = f["presentation"].clone();
    p["kind"] = json!("clarification");
    p["speech"][0]["evidence_ids"] = json!([]);
    p["speech"][0]["text"] = json!("The source changed.");
    let out=s.handle(json!({"kind":"result","revision":1,"presentation":p,"sources":[],"decision_reason":"source_changed"})).unwrap();
    assert_eq!(out["op"], "present");
    let d = e["delivery"].clone();
    s.handle(json!({"kind":"rag_delivery","version":1,"turn_key":d["turn_key"],"packet_id":d["packet_id"],"segment_id":"seg-1","status":"completed","modality":"cascaded_pcm"})).unwrap();
    let next = turn(&mut s, "Explain that step.");
    assert_eq!(next["intent"]["reason"], "undelivered_focus");
    assert_eq!(next["intent"]["anchors"], json!([]));
}

#[test]
fn terminal_comparison_must_actually_cite_each_requested_role() {
    let mut s = setup();
    turn(&mut s, "Compare my textbook and slides");
    let mut f = fixture();
    f["packet"]["required_roles"] = json!(["reference", "slides"]);
    let mut other = f["packet"]["items"][0].clone();
    other["role"] = json!("slides");
    other["evidence_id"] = json!("S2");
    other["span_ids"] = json!(["span-2"]);
    f["packet"]["items"].as_array_mut().unwrap().push(other);
    s.handle(json!({"kind":"rag_packet","revision":1,"packet":f["packet"]}))
        .unwrap();
    let mut message = release(&f);
    message["sources"] = json!(["S1", "S2"]);
    assert!(s.handle(message).is_err());
}

#[test]
fn only_typed_delivery_receipts_can_set_focus() {
    let mut s = setup();
    turn(&mut s, "According to my textbook");
    let f = fixture();
    s.handle(json!({"kind":"rag_packet","revision":1,"packet":f["packet"]}))
        .unwrap();
    let result = s.handle(release(&f)).unwrap();
    let d = &result["delivery"];
    let wrong = json!({"kind":"rag_delivery","version":1,"turn_key":d["turn_key"],"packet_id":d["packet_id"],
        "segment_id":"seg-1","status":"completed","modality":"console","made_up":true});
    assert!(s.handle(wrong).is_err());
}
