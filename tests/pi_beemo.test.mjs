import assert from "node:assert/strict";
import {mkdir, mkdtemp, readFile, realpath, rm, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import test from "node:test";
import {setTimeout as delay} from "node:timers/promises";

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), "me3 beemo "));
  t.after(() => rm(root, {recursive:true, force:true}));
  const launch = join(root, ".local", "bmod-target", "release");
  await mkdir(launch, {recursive:true});
  const messages = [];
  let command;
  const {default:registerBeemo} = await import("../me3/pi_beemo.mjs");
  registerBeemo({registerCommand(name, value) {
    assert.equal(name, "beemo");
    command = value;
  }}, root);
  return {root, launch, messages, invoke:args => command.handler(args, {
    ui:{notify:(text, level) => messages.push({text, level})},
  })};
}

test("/beemo starts the graphical launcher from its checkout", {skip:process.platform === "win32"}, async t => {
  const app = await fixture(t);
  await writeFile(join(app.launch, "bmod"),
    '#!/bin/sh\nprintf "%s\\n%s" "$PWD" "$1" > launch-receipt\n', {mode:0o700});
  await app.invoke("");
  const result = join(app.root, "launch-receipt");
  const deadline = Date.now() + 3000;
  for (;;) {
    try {
      assert.equal(await readFile(result, "utf8"), (await realpath(app.root)) + "\nwindow");
      break;
    } catch (error) {
      if (error.code !== "ENOENT" || Date.now() >= deadline) throw error;
      await delay(10);
    }
  }
  assert.deepEqual(app.messages.map(message => message.level), ["info"]);
});

test("/beemo reports a missing graphical launcher", async t => {
  const app = await fixture(t);
  await app.invoke("");
  assert.equal(app.messages[0].level, "error");
  assert.match(app.messages[0].text, /graphical launcher/i);
});

test("/beemo rejects arguments before launching", async t => {
  const app = await fixture(t);
  await app.invoke("--anything");
  assert.equal(app.messages[0].level, "warning");
  assert.match(app.messages[0].text, /without arguments/);
});
