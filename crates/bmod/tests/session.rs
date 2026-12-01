use bmod::Session;
use serde_json::{json, Value};

fn reply(text: &str) -> Value {
    json!({"kind":"answer","speech":[{"text":text,"text_without_visual":null,
        "after_visual_id":null,"evidence_ids":[]}],"visuals":[],"terminal":true})
}

#[test]
fn partial_and_unmatched_final_cannot_dispatch() {
    let mut session = Session::default();
    for event in [
        json!({"kind":"onset","id":"one"}),
        json!({"kind":"partial","id":"one","text":"search"}),
        json!({"kind":"final","id":"one","text":"search locally"}),
    ] {
        assert_eq!(session.handle(event).unwrap()["op"], "idle");
    }
    assert_eq!(
        session
            .handle(json!({"kind":"commit","id":"one","text":"search","epoch":1}))
            .unwrap()["op"],
        "idle"
    );
    assert_eq!(
        session
            .handle(json!({"kind":"commit","id":"one","text":"search locally","epoch":1}))
            .unwrap()["op"],
        "answer"
    );
}

#[test]
fn typed_turn_and_mic_restart_fence_old_results() {
    let mut session = Session::default();
    let first = session
        .handle(json!({"kind":"typed","text":"one"}))
        .unwrap();
    let second = session
        .handle(json!({"kind":"typed","text":"two"}))
        .unwrap();
    assert_eq!(
        session
            .handle(
                json!({"kind":"result","revision":first["revision"],"presentation":reply("late")})
            )
            .unwrap()["op"],
        "idle"
    );
    session.handle(json!({"kind":"reset"})).unwrap();
    assert_eq!(
        session
            .handle(
                json!({"kind":"result","revision":second["revision"],"presentation":reply("late")})
            )
            .unwrap()["op"],
        "idle"
    );
}

#[test]
fn authority_and_display_content_do_not_enter_speech() {
    let mut session = Session::default();
    let turn = session.handle(json!({"kind":"typed","text":"hi"})).unwrap();
    let mut presentation = reply("Hello.");
    presentation["reasoning"] = json!("private");
    assert!(session
        .handle(json!({"kind":"result","revision":turn["revision"],"presentation":presentation}))
        .is_err());
    let out = session
        .handle(json!({"kind":"result","revision":turn["revision"],"presentation":reply("Hello.")}))
        .unwrap();
    assert_eq!(out["speech"], "Hello.");
    assert!(out["epoch"].is_null());
    assert_eq!(
        session
            .handle(
                json!({"kind":"result","revision":turn["revision"],"presentation":reply("repeat")})
            )
            .unwrap()["op"],
        "idle"
    );
}

#[test]
fn visual_claim_uses_fallback_and_only_host_granted_sources() {
    let mut session = Session::default();
    let turn = session
        .handle(json!({"kind":"typed","text":"Which page?"}))
        .unwrap();
    let mut p = reply("The slide is on screen.");
    p["visuals"] = json!([{"id":"slide","kind":"source_view","title":"CNN",
        "markdown":null,"columns":[],"rows":[],"source_ref":"S1","artifact_ref":null,
        "evidence_ids":["S1"]}]);
    p["speech"][0]["after_visual_id"] = json!("slide");
    p["speech"][0]["text_without_visual"] = json!("See page eight.");
    let mut message = json!({"kind":"result","revision":turn["revision"],"presentation":p});
    assert!(session.handle(message.clone()).is_err());
    message["sources"] = json!(["S1"]);
    assert_eq!(
        session.handle(message).unwrap()["speech"],
        "See page eight."
    );
}

#[test]
fn only_delivered_output_enters_next_turn_history() {
    let mut s = Session::default();
    let first = s.handle(json!({"kind":"typed","text":"one"})).unwrap();
    s.handle(json!({"kind":"result","revision":first["revision"],"presentation":reply("unheard")}))
        .unwrap();
    let second = s.handle(json!({"kind":"typed","text":"two"})).unwrap();
    assert_eq!(second["history"], json!([]));
    s.handle(json!({"kind":"result","revision":second["revision"],"presentation":reply("heard")}))
        .unwrap();
    s.handle(json!({"kind":"played","revision":second["revision"]}))
        .unwrap();
    let third = s.handle(json!({"kind":"typed","text":"three"})).unwrap();
    assert_eq!(third["history"], json!([["two", "heard"]]));
}

#[test]
fn validated_first_segment_is_fenced_and_never_replayed() {
    let mut s = Session::default();
    s.handle(json!({"kind":"onset","id":"a"})).unwrap();
    s.handle(json!({"kind":"final","id":"a","text":"hello"}))
        .unwrap();
    let turn = s
        .handle(json!({"kind":"commit","id":"a","text":"hello","epoch":5}))
        .unwrap();
    let mut msg = json!({"kind":"segment","revision":turn["revision"],"epoch":4,
        "segment":reply("First.")["speech"][0],"sources":[]});
    assert_eq!(s.handle(msg.clone()).unwrap()["op"], "idle");
    msg["epoch"] = json!(5);
    msg["segment"]["text"] = json!("https://invalid");
    assert!(s.handle(msg.clone()).is_err());
    msg["segment"]["text"] = json!("First.");
    assert_eq!(s.handle(msg.clone()).unwrap()["op"], "speak");
    assert_eq!(s.handle(msg).unwrap()["op"], "idle");
    let mut p = reply("First.");
    p["speech"]
        .as_array_mut()
        .unwrap()
        .push(reply("Next.")["speech"][0].clone());
    let result = s
        .handle(json!({"kind":"result","revision":turn["revision"],"presentation":p}))
        .unwrap();
    assert_eq!(result["audio"], "Next.");
    assert_eq!(result["speech"], "First. Next.");
}

#[test]
fn interrupted_or_changed_prefix_cannot_be_delivered_as_a_complete_answer() {
    let mut s = Session::default();
    s.handle(json!({"kind":"onset","id":"a"})).unwrap();
    s.handle(json!({"kind":"final","id":"a","text":"read"}))
        .unwrap();
    let turn = s
        .handle(json!({"kind":"commit","id":"a","text":"read","epoch":1}))
        .unwrap();
    let mut msg = json!({"kind":"segment","revision":turn["revision"],"epoch":1,
        "segment":reply("A cited finding.")["speech"][0],"sources":["S1"]});
    assert!(s.handle(msg.clone()).is_err());
    msg["segment"]["evidence_ids"] = json!(["S2"]);
    assert!(s.handle(msg.clone()).is_err());
    msg["segment"]["evidence_ids"] = json!(["S1"]);
    assert_eq!(s.handle(msg.clone()).unwrap()["op"], "speak");
    let contradictory = json!({"kind":"result","revision":turn["revision"],
        "presentation":reply("A different claim."),"sources":["S1"]});
    assert!(s.handle(contradictory.clone()).is_err());
    s.handle(json!({"kind":"revoke"})).unwrap();
    assert_eq!(s.handle(msg).unwrap()["op"], "idle");
    assert_eq!(s.handle(contradictory).unwrap()["op"], "idle");
    s.handle(json!({"kind":"played","revision":turn["revision"]}))
        .unwrap();
    let next = s.handle(json!({"kind":"typed","text":"next"})).unwrap();
    assert_eq!(next["history"], json!([]));
}
