import {test} from "node:test";
import assert from "node:assert/strict";
import {playbackStatus} from "../integrations/me4/receipts.mjs";

test("only full cascaded PCM drain yields a software completion", () => {
  for (const [event, profile, expected] of [
    [{kind:"playing"}, "cascaded", "started"],
    [{kind:"played", frames:10, signal_frames:10}, "cascaded", "unknown"],
    [{kind:"played", frames:9, expected_frames:10, signal_frames:9}, "cascaded", "interrupted"],
    [{kind:"played", frames:10, expected_frames:10, signal_frames:10}, "cascaded", "completed"],
    [{kind:"played", frames:10, expected_frames:10, signal_frames:10}, "live", "unknown"],
    [{kind:"caption", text:"completed transcript"}, "live", "unknown"],
  ]) assert.equal(playbackStatus(event,profile),expected);
});
