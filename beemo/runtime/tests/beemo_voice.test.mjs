import assert from "node:assert/strict";
import test from "node:test";
import * as behavior from "../integrations/voicechat/behavior.mjs";
import { WindowVoice } from "../integrations/voicechat/face.mjs";

test("standalone mic checks include the split word from speech recognition", () => {
  for (const check of ["Yo u hear me?", "Can you hear me?", "Mic check", "Hey Beemo, do you hear me?"]) {
    assert.equal(behavior.isMicrophoneCheck(check), true, check);
  }
});

test("a longer voice request can still reach normal routing", () => {
  for (const request of ["Can you hear me and write a note?", "Can you hear me? Please draft a summary.",
    "Explain how a microphone check works."]) {
    assert.equal(behavior.isMicrophoneCheck(request), false, request);
  }
});

test("speaker failure clears playback while capture stays active", () => {
  const face = new WindowVoice();
  face.audio({kind:"ready"});
  face.audio({kind:"playing"});
  assert.equal(face.audio({kind:"playback_error"}), true);
  assert.equal(face.state.speaking, false);
  assert.equal(face.state.mic, "on");
  face.audio({kind:"error"});
  assert.equal(face.state.mic, "error");
});
