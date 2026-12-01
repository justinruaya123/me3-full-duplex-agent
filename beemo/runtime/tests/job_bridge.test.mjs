import assert from "node:assert/strict";
import {mkdtemp, rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join, resolve} from "node:path";
import test from "node:test";
import {JobBridge, lectureSiteRequest, workerEnv} from "../integrations/voicechat/jobs.mjs";

test("committed lecture construction is distinct from Q&A and ordinary website jobs", () => {
  assert.ok(lectureSiteRequest("Create an interactive 3D Transformer visualization from the slides."));
  assert.ok(lectureSiteRequest("Beemo, using the lecture slide, create a 3-D Transformer diagram."));
  for (const text of ["Explain the Transformer diagram on the slide.", "Make a website for my portfolio.",
    "How would you create an interactive model from the slides?", "Don't build the 3D lecture diagram."]) {
    assert.equal(lectureSiteRequest(text), false);
  }
});

test("the window can poll pending job notices on a new chat", {timeout:15000}, async () => {
  const temp = await mkdtemp(join(tmpdir(), "beemo-notices-"));
  const root = resolve(import.meta.dirname, "..");
  const bridge = new JobBridge(process.env.VOICECHAT_PYTHON, root, "fresh-chat",
    workerEnv(process.env, root), () => {}, join(temp, "state"));
  try {
    assert.deepEqual(await bridge.call("notices", {}), []);
    assert.deepEqual(await bridge.call("status", {}), {status:"empty"});
  } finally {
    await bridge.close();
    await rm(temp, {recursive:true, force:true});
  }
});

test("portable website jobs inherit the packaged Chromium directory", () => {
  const env = workerEnv({PLAYWRIGHT_BROWSERS_PATH:"D:/Beemo/runtime/browsers"}, "D:/Beemo");
  assert.equal(env.PLAYWRIGHT_BROWSERS_PATH, "D:/Beemo/runtime/browsers");
});
