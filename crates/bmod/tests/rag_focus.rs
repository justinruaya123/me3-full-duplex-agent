mod rag_common;
use bmod::Session;
use rag_common::{fixture, setup, turn};
use serde_json::{json, Value};

fn present(s: &mut Session) -> Value {
    let f = fixture();
    turn(s, "According to my textbook, why is the slope negative?");
    s.handle(json!({"kind":"rag_packet","revision":1,"packet":f["packet"]}))
        .unwrap();
    s.handle(json!({"kind":"result","revision":1,"grounding":f["grounding"],"sources":["S1"],"presentation":f["presentation"]})).unwrap()
}

fn receipt(s: &mut Session, d: &Value, status: &str) {
    s.handle(json!({"kind":"rag_delivery","version":1,"turn_key":d["turn_key"],"packet_id":d["packet_id"],"segment_id":"seg-1","status":status,"modality":"console"})).unwrap();
}

#[test]
fn started_or_interrupted_detail_does_not_become_focus() {
    for status in ["queued", "started", "interrupted", "unknown"] {
        let mut s = setup();
        let event = present(&mut s);
        receipt(&mut s, &event["delivery"], status);
        let t = turn(&mut s, "Explain that step.");
        assert_eq!(t["intent"]["must_ground"], true);
        assert_eq!(t["intent"]["reason"], "undelivered_focus");
        assert_eq!(t["intent"]["anchors"], json!([]));
        assert_eq!(t["history"], json!([]));
    }
}

#[test]
fn completed_or_explicitly_selected_source_resolves_followup() {
    for select in [false, true] {
        let mut s = setup();
        let e = present(&mut s);
        let d = &e["delivery"];
        if select {
            s.handle(json!({"kind":"rag_select","version":1,"turn_key":d["turn_key"],"packet_id":d["packet_id"],"evidence_id":"S1"})).unwrap();
        } else {
            receipt(&mut s, d, "completed");
        }
        let t = turn(&mut s, "Why does it widen by -2.5 m?");
        assert_eq!(t["intent"]["original"], "Why does it widen by -2.5 m?");
        assert!(t["intent"]["resolved_query"]
            .as_str()
            .unwrap()
            .contains("Negative slope"));
        assert_eq!(t["intent"]["anchors"][0]["source_digest"], "a".repeat(64));
        assert_eq!(t["history"], json!([]));
    }
}

#[test]
fn explicit_year_overrides_focus_missing_year_does_not_fall_back() {
    let mut s = setup();
    let e = present(&mut s);
    receipt(&mut s, &e["delivery"], "completed");
    let t = turn(&mut s, "Use the 2025 version instead");
    assert_eq!(t["intent"]["scope_hints"], json!(["versions/2025"]));
    assert_eq!(t["intent"]["anchors"], json!([]));
    assert_eq!(t["intent"]["must_ground"], true);
    let mut packet = fixture()["packet"].clone();
    packet["turn_key"] = t["turn_key"].clone();
    assert!(s
        .handle(json!({"kind":"rag_packet","revision":2,"packet":packet}))
        .is_err());
}

#[test]
fn owner_change_clears_focus_and_ambiguous_other_arrow_clarifies() {
    let mut s = setup();
    let e = present(&mut s);
    receipt(&mut s, &e["delivery"], "completed");
    let t = turn(&mut s, "The other arrow?");
    assert_eq!(t["intent"]["reason"], "ambiguous_anchor");
    s.handle(
        json!({"kind":"rag_session","version":1,"session_id":"session","owner_scope":"other"}),
    )
    .unwrap();
    let t = turn(&mut s, "Explain that step");
    assert_eq!(t["intent"]["anchors"], json!([]));
    assert_eq!(t["history"], json!([]));
}

#[test]
fn anchored_followup_rejects_changed_source_generation_and_scope_laundering() {
    let mut s = setup();
    let e = present(&mut s);
    receipt(&mut s, &e["delivery"], "completed");
    let t = turn(&mut s, "Explain that step");
    let mut p = fixture()["packet"].clone();
    p["turn_key"] = t["turn_key"].clone();
    for (path, value) in [
        ("/generation", "other"),
        ("/items/0/source_digest", &"b".repeat(64)),
        ("/items/0/source_id", "foreign/file.md"),
    ] {
        let mut bad = p.clone();
        *bad.pointer_mut(path).unwrap() = json!(value);
        assert!(
            s.handle(json!({"kind":"rag_packet","revision":2,"packet":bad}))
                .is_err(),
            "{path}"
        );
    }
}
#[test]
fn dates_in_general_questions_do_not_auto_select_document_versions() {
    let mut s = setup();
    assert_eq!(
        turn(&mut s, "Who was president in 2025?")["intent"]["must_ground"],
        false
    );
    assert_eq!(
        turn(
            &mut s,
            "New topic: according to my textbook, what is slope?"
        )["intent"]["must_ground"],
        true
    );
}

#[test]
fn unsupported_grounded_progress_and_unnegotiated_clarification_do_not_reach_speech() {
    let mut s = setup();
    turn(&mut s, "According to my textbook, what is slope?");
    for kind in ["progress", "clarification", "error"] {
        let mut p = fixture()["presentation"].clone();
        p["kind"] = json!(kind);
        p["speech"][0]["evidence_ids"] = json!([]);
        assert!(s
            .handle(json!({"kind":"result","revision":1,"presentation":p,"sources":[]}))
            .is_err());
    }
}

#[test]
fn generic_history_obeys_six_turn_and_conservative_utf8_token_budget() {
    let mut s = setup();
    let text = "word ".repeat(140);
    for _ in 0..6 {
        let t = turn(&mut s, "Tell me something plain.");
        let mut p = fixture()["presentation"].clone();
        p["speech"][0]["text"] = json!(text.trim());
        p["speech"][0]["evidence_ids"] = json!([]);
        s.handle(json!({"kind":"result","revision":t["revision"],"presentation":p,"sources":[]}))
            .unwrap();
        s.handle(json!({"kind":"played","revision":t["revision"]}))
            .unwrap();
    }
    assert!(
        serde_json::to_vec(&turn(&mut s, "Next")["history"])
            .unwrap()
            .len()
            <= 1200
    );
}

#[test]
fn repeated_unresolved_followups_stay_grounded_after_timeout_or_missing_header() {
    let mut s = setup();
    for (i, question) in [
        "According to the document why?",
        "And what about that?",
        "Explain that step.",
    ]
    .iter()
    .enumerate()
    {
        let t = turn(&mut s, question);
        assert_eq!(t["intent"]["must_ground"], true);
        let mut p = fixture()["presentation"].clone();
        p["kind"] = json!("clarification");
        p["speech"][0]["evidence_ids"] = json!([]);
        assert_eq!(
            s.handle(
                json!({"kind":"result","revision":t["revision"],"presentation":p,"sources":[],
            "decision_reason":if i==1 {"missing_header"}else{"timeout"}})
            )
            .unwrap()["op"],
            "present"
        );
    }
}

#[test]
fn committed_asr_keeps_the_final_transcript_whitespace_and_signed_quantity() {
    let mut s = setup();
    let final_text = "  According to the file, is it −2.5 m?  ";
    s.handle(json!({"kind":"onset","id":"one"})).unwrap();
    s.handle(json!({"kind":"final","id":"one","text":final_text}))
        .unwrap();
    let event = s
        .handle(json!({"kind":"commit","id":"one","epoch":1,"text":final_text.trim()}))
        .unwrap();
    assert_eq!(event["intent"]["original"], final_text);
}

#[test]
fn a_named_file_requires_evidence_and_supersedes_prior_focus() {
    let mut s = setup();
    present(&mut s);
    for q in ["What about \"Lab limits.MD\"?", "Explain calibration.csv."] {
        let t = turn(&mut s, q);
        assert_eq!(t["intent"]["must_ground"], true);
        assert!(t["intent"]["reason"].is_null());
        assert_eq!(t["intent"]["scope_hints"], json!([]));
        assert_eq!(t["intent"]["resolved_query"], q);
    }
}
