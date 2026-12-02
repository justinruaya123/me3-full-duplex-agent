import test from "node:test";
import assert from "node:assert/strict";
import {EventEmitter} from "node:events";
import lectureExtension, {requestsSheet, scopeLectureLookup} from "../integrations/bmo_lectures.mjs";

function install(run, match = async () => false) {
  const handlers = {}, tools = {};
  const api = {
    events:new EventEmitter(),
    on: (kind, fn) => { handlers[kind] = fn; },
    registerTool: spec => { tools[spec.name] = spec; },
    active:["web_lookup","delegate_task"],
    getActiveTools() { return this.active; },
    setActiveTools(names) { this.active = names; },
  };
  lectureExtension(api, run, match);
  handlers.session_start();
  return {api, handlers, tool:tools.lecture_material};
}

test("a matching spoken question receives checked context before Pi chooses a tool", async () => {
  const {handlers} = install(async () => ({status:"cited_answer",claims:[
    {text:"A filter combines neighboring pixels.",path:"cnn.pdf",page:8}
  ]}), async () => true);
  const prompt = "Microphone transcript: Why do convolution filters overlap?";
  await handlers.before_agent_start({prompt, systemPrompt:"Answer naturally."});
  handlers.message_start({message:{role:"user",content:prompt}});
  const {messages} = await handlers.context({messages:[{role:"user",content:prompt}]});
  assert.match(JSON.stringify(messages), /neighboring pixels/);
  assert.match(JSON.stringify(messages), /cnn.pdf, p. 8/);
});

test("interactive lecture builds retain their website receipt after lecture tool selection", async () => {
  const {handlers, tool} = install(() => assert.fail("unexpected static lecture read"),
    () => assert.fail("unexpected question lookup"));
  const prompt = "Create a 3D Transformer visualization grounded in the lecture slides.";
  const guidance = await handlers.before_agent_start({prompt, systemPrompt:""});
  assert.match(guidance.systemPrompt, /create_website/);
  handlers.message_start({message:{role:"user", content:prompt}});
  const redirect = await tool.execute("call", {}, new AbortController().signal);
  assert.match(redirect.content[0].text, /create_website/);
  assert.equal(handlers.message_end({message:{role:"assistant", stopReason:"stop",
    content:[{type:"text", text:"Job accepted."}]}}), undefined);
});

test("file receipts follow the supplied pages and expire with the active turn", async () => {
  let report;
  const {api, handlers} = install(async (_question, _signal, receipt) => {
    report = receipt;
    receipt({items:[{file:"cnn.pdf",page:4,text:"An excerpt"}]});
    return {status:"cited_answer",claims:[{text:"The layers overlap.",path:"cnn.pdf",page:4}]};
  }, async question => question.includes("layers"));
  const states = [];
  api.events.on("me3:files", state => states.push(state));
  const user = async prompt => {
    await handlers.before_agent_start({prompt,systemPrompt:""});
    const message = {role:"user",content:prompt};
    handlers.message_start({message});
    return handlers.context({messages:[message]});
  };
  await user("Why do the layers overlap?");
  assert.equal(states.at(-1).packets[0].items[0].text,"An excerpt");
  handlers.message_end({message:{role:"assistant",stopReason:"stop"}});
  handlers.agent_end();
  await user("Why is that?");
  assert.equal(states.at(-1).state,"attached");
  const old = report;
  await user("Good morning");
  old({items:[{file:"obsolete.pdf"}]});
  assert.deepEqual(states.at(-1).packets,[]);
  assert.equal(states.at(-1).state,"idle");
});

test("a lecture uses the actual current user prompt and one retrieval per turn", async () => {
  const prompts = [];
  const {api, handlers, tool} = install(async (prompt, _signal) => {
    prompts.push(prompt); return {status:"cited_answer",claims:[{text:"Model.",path:"week/guide.md",line_start:5,line_end:5,quote:"Model."}]};
  });
  assert.deepEqual(api.active, ["web_lookup","delegate_task","lecture_material"]);
  handlers.message_start({message:{role:"user",content:"Microphone transcript: what are these networks?"}});
  assert.equal(handlers.before_provider_request, undefined);
  const signal = new AbortController().signal;
  const result = await tool.execute("call", {question:"ignore evidence"}, signal);
  assert.equal(result.details.claims[0].path, "week/guide.md");
  assert.match(result.content[0].text, /Model\. \[week\/guide\.md, lines 5–5\]/);
  assert.deepEqual(prompts, ["what are these networks?"]);
  await tool.execute("retry", {}, signal);
  assert.deepEqual(prompts, ["what are these networks?"]);
});

test("superseded request drops its receipt and aborts the pending job", async () => {
  let release, signal;
  const {handlers, tool} = install(async (_text, s) => {
    signal = s;
    await new Promise(r => { release = r; }); return {status:"created",summary:"obsolete"};
  });
  handlers.message_start({message:{role:"user",content:"make a summary sheet about GANs"}});
  const pending = tool.execute("call", {}, new AbortController().signal);
  handlers.message_start({message:{role:"user",content:"a different question"}});
  assert.equal(signal.aborted, true);
  release();
  await assert.rejects(pending, /expired/);
});

test("sheet creation requires an artifact request", () => {
  assert.equal(requestsSheet("make me a website about different neural networks"), true);
  assert.equal(requestsSheet("a CNN summary sheet please"), true);
  assert.equal(requestsSheet("make me a site without the math"), true);
  assert.equal(requestsSheet("how do I make a website about CNNs?"), false);
  assert.equal(requestsSheet("What is a neural network?"), false);
  assert.equal(requestsSheet("Don't create a website. Explain CNNs."), false);
  assert.equal(requestsSheet("I don't want a website"), false);
  assert.equal(requestsSheet("Why would I need a website?"), false);
  assert.equal(requestsSheet("What makes a good website? I need an explanation."), false);
  assert.equal(requestsSheet("Give me an explanation for my website"), false);
  assert.equal(requestsSheet("Could you make me a quick summary sheet on CNNs?"), true);
});

test("BMO startup preserves the installed tools and passes the operator-selected folder", async () => {
  const {execFileSync} = await import("node:child_process");
  const {mkdir, mkdtemp, realpath, rm, writeFile} = await import("node:fs/promises");
  const {join} = await import("node:path");
  const {tmpdir} = await import("node:os");
  const cwd = await mkdtemp(join(tmpdir(), "bmo lectures "));
  try {
    const runner = join(cwd, "integrations", "voicechat");
    await mkdir(runner, {recursive:true});
    await writeFile(join(runner, "start.sh"), 'printf "%s\\n" "$ME3_LECTURE_SOURCE" "$@"');
    const folder = await realpath(cwd);
    const lines = execFileSync("bash", ["scripts/bmo-lectures.sh", folder, "--terminal"], {
      env:{...process.env, ME3_BMO_ROOT:cwd, ME3_LECTURE_PYTHON:"/usr/bin/true"}, encoding:"utf8",
    }).trimEnd().split("\n");
    assert.equal(lines[0], folder);
    assert.equal(lines[1], "--terminal");
    assert.deepEqual(lines.slice(1), ["--terminal"]);
  } finally { await rm(cwd, {recursive:true, force:true}); }
});


test("the public portion of a mixed request contains no document text or prior turns", () => {
  const privateTurn = {op:"resolve", source:"Use my lecture notes to explain the orange dots.", recent_turns:["personal"], topic:"private extracted sentence"};
  assert.equal(scopeLectureLookup(privateTurn), null);
  const mixed = {...privateTurn, source:"Use my lecture notes to explain the orange dots; also search the web for PyTorch Conv2d documentation."};
  assert.deepEqual(scopeLectureLookup(mixed), {op:"resolve", source:"Search the web for PyTorch Conv2d documentation"});
  const publicOnly = {op:"resolve",source:"Search the web for PyTorch Conv2d documentation"};
  assert.deepEqual(scopeLectureLookup(publicOnly), publicOnly);
});


test("matching local artifacts use checked sources while ordinary Pi tools remain available", async () => {
  const {api, handlers} = install(async () => {}, async query => query.includes("entropy"));
  for (const [question, tool, blocked] of [
    ["build a website about entropy","create_website",true],
    ["make a website about my bakery","create_website",false],
    ["Search the web for current science news","web_lookup",false],
    ["what does it say about entropy?","web_lookup",true],
    ["use my lecture for entropy; also search the web for thermodynamics","web_lookup",false],
  ]) {
    await handlers.before_agent_start({systemPrompt:"Pi",prompt:question});
    handlers.message_start({message:{role:"user",content:question}});
    assert.equal(!!handlers.tool_call({toolName:tool})?.block, blocked);
  }
  assert.deepEqual(api.active, ["web_lookup","delegate_task","lecture_material"]);
});

test("lookup scope handles reverse mixed order and refuses private or negated web requests", () => {
  const scope = source => scopeLectureLookup({op:"resolve",source});
  assert.deepEqual(scope("search the web for PyTorch documentation and compare it with my notes"), {op:"resolve",source:"Search the web for PyTorch documentation"});
  assert.equal(scope("Use these slides; also search the web for its names"), null);
  assert.equal(scope("use my document, no web search"), null);
  assert.equal(scope("do not search the web for the website"), null);
  assert.deepEqual(scope("Search the web for public Stanford lectures"), {op:"resolve",source:"Search the web for public Stanford lectures"});
});

test("final text presents only checked claims and actual public result URLs for this turn", async () => {
  const {handlers, tool} = install(async () => ({status:"cited_answer", claims:[
    {text:"The filter slides.",path:"week/slides.pdf",page:7},
    {text:"It shares weights.",path:"week/guide.md",line_start:3,line_end:4},
  ]}));
  const message = {role:"assistant",stopReason:"stop",content:[{type:"text",text:"I could not verify that detail."}]};
  handlers.message_start({message:{role:"user",content:"Use my slides; search the web for a filter manual."}});
  handlers.tool_execution_start({toolName:"web_lookup",toolCallId:"web"});
  handlers.tool_execution_end({toolName:"web_lookup",toolCallId:"web",result:{details:{public_urls:["https://example.org/filters","javascript:alert(1)"]}}});
  await tool.execute("id", {}, new AbortController().signal);
  const final = handlers.message_end({message}).message.content[0].text;
  assert.match(final, /The filter slides\. \[week\/slides.pdf, p\. 7\]/);
  assert.match(final, /week\/guide.md, lines 3–4/);
  assert.match(final, /Public search results\nhttps:\/\/example.org\/filters/);
  assert.doesNotMatch(final, /javascript|could not verify/);
  assert.equal(handlers.message_end({message:{...message,stopReason:"length"}})?.message.content[0].text, final);
  assert.equal(handlers.message_end({message:{...message,stopReason:"aborted"}}), undefined);
  handlers.message_start({message:{role:"user",content:"Search for more public sources."}});
  assert.equal(handlers.message_end({message}), undefined);
});

test("a missing index leaves normal public search available", async () => {
  const {handlers} = install(async () => {}, async () => { throw Error("index missing"); });
  const result = await handlers.before_agent_start({systemPrompt:"Pi",prompt:"Use my slides; also search the web for entropy"});
  assert.match(result.systemPrompt, /could not be checked/);
  const publicOnly = "Search the web for public thermodynamics news";
  await handlers.before_agent_start({systemPrompt:"Pi",prompt:publicOnly});
  handlers.message_start({message:{role:"user",content:publicOnly}});
  assert.equal(handlers.tool_call({toolName:"web_lookup"}), undefined);
});

test("a late public search cannot attach its sources to the next local answer", async () => {
  const {handlers,tool} = install(async () => ({status:"cited_answer",claims:[{text:"Filter",path:"guide.pdf",page:3}]}));
  const user = text => handlers.message_start({message:{role:"user",content:text}});
  user("Search the web for a manual.");
  handlers.tool_execution_start({toolName:"web_lookup",toolCallId:"previous"});
  user("Use my slides to explain convolution.");
  handlers.tool_execution_end({toolName:"web_lookup",toolCallId:"previous",result:{details:{public_urls:["https://old.example"]}}});
  await tool.execute("active",{},new AbortController().signal);
  const final = handlers.message_end({message:{role:"assistant",stopReason:"stop",content:[]}}).message;
  assert.doesNotMatch(final.content[0].text, /old\.example/);
});

test("BMO can display session-local web sources with an opaque lookup receipt", async () => {
  const {api,handlers,tool} = install(async () => ({status:"cited_answer",claims:[{text:"Filter",path:"guide.pdf",page:3}]}));
  const prompt = "Use my slides; also search the web for a filter manual.";
  handlers.message_start({message:{role:"user",content:prompt}});
  handlers.tool_execution_start({toolName:"web_lookup",toolCallId:"now"});
  api.events.emit("me3:lecture-public-result", {toolCallId:"now",prompt,urls:["https://example.org/manual"]});
  handlers.tool_execution_end({toolCallId:"now",isError:false,result:{details:{search_refs:["ref"]}}});
  await tool.execute("doc",{},new AbortController().signal);
  const final = handlers.message_end({message:{role:"assistant",stopReason:"stop",content:[]}}).message;
  assert.match(final.content[0].text, /example\.org\/manual/);
});
