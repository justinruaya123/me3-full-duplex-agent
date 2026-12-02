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
