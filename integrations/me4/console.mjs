import {spawn, spawnSync} from "node:child_process";
import {createHash, randomUUID} from "node:crypto";
import {playbackStatus} from "./receipts.mjs";
import {existsSync} from "node:fs";
import {resolve, join} from "node:path";
import {fileURLToPath} from "node:url";
import {createInterface} from "node:readline";
import {lectureSiteRequest} from "../../beemo/runtime/integrations/voicechat/jobs.mjs";
import {WindowVoice} from "../../beemo/runtime/integrations/voicechat/face.mjs";
import {localQuestion, scopeLectureLookup} from "../bmo_lectures.mjs";
import {windowUpdate} from "../../beemo/runtime/integrations/voicechat/visual.mjs";

const root = fileURLToPath(new URL("../../", import.meta.url));
const frameLimit = 131072;
const env = process.env;
const envFile = resolve(root, env.ME3_ENV_FILE || ".env");
if (existsSync(envFile)) process.loadEnvFile(envFile);
else if (env.ME3_ENV_FILE) throw Error("Selected ME3_ENV_FILE is missing.");
env.ME3_CLIENT_HOME = root;
const mac = process.platform === "darwin";
const runtime = resolve(root, env.ME4_BEEMO_RUNTIME || (mac ? "beemo/runtime" : ".local/bmo-windows"));
env.ME4_BEEMO_RUNTIME = runtime;
const python = env.ME3_PYTHON || (process.platform === "win32"
  ? join(root, ".local/windows-frontend/venv/Scripts/python.exe")
  : mac ? join(root, ".venv313/bin/python") : "python3");
env.ME3_NODE ||= process.execPath;
const installedPi = join(runtime, "integrations/voicechat/node_modules/@earendil-works/pi-coding-agent/dist/cli.js");
// Transferred Mac .env files still describe that machine's NVM installation.
// The native Beemo preset resolves this same Pi package from its Windows install.
if (process.platform === "win32" && /^\/Users\//.test(env.ME3_PI_BIN || "")) {
  console.error("Using the installed Windows Pi CLI for the transferred macOS Pi path.");
  env.ME3_PI_BIN = installedPi;
} else if (!env.ME3_PI_BIN && existsSync(installedPi)) env.ME3_PI_BIN = installedPi;
const macPi = join(root, ".local/pi-cli/node_modules/.bin/pi");
if (mac && !env.ME3_PI_BIN && existsSync(macPi)) env.ME3_PI_BIN = macPi;
if (!env.PI_CODING_AGENT_DIR || (process.platform === "win32" && /^\/Users\//.test(env.PI_CODING_AGENT_DIR)))
  env.PI_CODING_AGENT_DIR = resolve(root, ".local/pi");
env.ME3_VOICE_TTS ||= mac ? "kokoro" : "bmo";
env.ME3_ASR_BACKEND ||= "deepgram";
const argv = process.argv.slice(2);
// Launch options precede the command, so a question can contain literal flags.
while (["--profile","--harness"].includes(argv[0])) {
  const option = argv.shift();
  const value = argv.shift();
  if (!value) throw Error("Missing value for " + option);
  env[option === "--profile" ? "ME4_FRONTEND" : "ME3_HARNESS"] = value;
}
env.ME4_FRONTEND ||= mac ? "live" : "cascaded";
if (!["cascaded","live"].includes(env.ME4_FRONTEND)) throw Error("ME4_FRONTEND must be cascaded or live.");
let nativeLive = env.ME4_FRONTEND === "live";
env.PYTHONUTF8 = "1";
env.PYTHONUNBUFFERED = "1";
const projectFiles = resolve(root, env.ME4_FILES_DIR || "files");
if (env.ME4_FILES_DIR || existsSync(projectFiles)) {
  env.ME4_FILES_DIR = projectFiles;
  env.ME3_LECTURE_SOURCE = projectFiles;
  env.ME3_LECTURE_CACHE = resolve(root, env.ME4_FILES_CACHE || ".local/files-index");
  env.ME4_FILES_MODEL_DIR = resolve(root, env.ME4_FILES_MODEL_DIR || ".local/files-model");
}
if (env.ME3_LECTURE_SOURCE) {
  env.ME3_LECTURE_SOURCE = resolve(root, env.ME3_LECTURE_SOURCE);
  env.ME3_LECTURE_CACHE = resolve(root, env.ME3_LECTURE_CACHE || ".local/windows-frontend/lecture-index");
  env.ME3_LECTURE_PYTHON = python;
  env.ME3_LECTURE_EXTENSION = join(root, "integrations/bmo_lectures.mjs");
}

const clean = value => String(value ?? "").replace(/[\u0000-\u0008\u000b-\u001f\u007f-\u009f]/g, " ");
function write(child, event) {
  const data = JSON.stringify(event) + "\n";
  if (Buffer.byteLength(data) > frameLimit || child.stdin.writableLength > 2 * frameLimit)
    throw Error("Control queue limit reached.");
  if (!child.stdin.writable) throw Error("Adapter is closed.");
  child.stdin.write(data);
}

function records(child, receive, fail) {
  let pending = Buffer.alloc(0);
  child.stdout.on("data", chunk => {
    pending = Buffer.concat([pending, chunk]);
    try {
      let end;
      while ((end = pending.indexOf(10)) >= 0) {
        if (end >= frameLimit) throw Error("Adapter frame too large.");
        const record = JSON.parse(pending.subarray(0,end).toString("utf8"));
        pending = pending.subarray(end + 1);
        receive(record);
      }
      if (pending.length >= frameLimit) throw Error("Unterminated adapter frame.");
    } catch (error) { fail(error); }
  });
  child.on("error", fail);
  child.stdin.on("error", fail);
}

function execute(command, args, cwd) {
  const run = spawnSync(command, args, {cwd, env, stdio:"inherit", windowsHide:true});
  if (run.error) throw run.error;
  process.exitCode = run.status ?? 1;
}

function consoleSession(question) {
  const options = {cwd:root, env, stdio:["pipe","pipe","inherit"], windowsHide:true};
  const core = spawn(env.BMOD_BIN, ["--stdio"], options);
  const backend = spawn(python, ["-m","integrations.me4.backend"], options);
  const face = new WindowVoice(env.ME3_WAKE_PHRASE);
  face.state.frontend = env.ME4_FRONTEND;
  const needsVerifier = ["ME3_WAKE_PHRASE","ME3_SPEAKER_BASE_URL","ME3_SPEAKER_API_KEY"]
    .some(name => !env[name]?.trim());
  const enrollmentStatus = needsVerifier
    ? "Automatic delegation needs an authenticated speaker verifier and wake phrase."
    : "Turn on the microphone and say the configured wake phrase to enroll.";
  if (nativeLive) face.state.delegationStatus = enrollmentStatus;
  const pending = [];
  const monitorJobs = Boolean(env.ME3_WINDOW_DIR) && !question;
  let watchPending = false, watchFailure;
  let mic, afterMic, terminal, closing = false, revision = 0, generation = 0, poll, jobsPending = false;
  let switching = false;
  let foregroundReady = false, openWhenReady = false;
  let firstPlayback, selection, privateTurn = false, outputRevoked = false;
  let prefixConfirmed = true;
  let capturing = false, outputActive = false, activitySent = false;
  const deliveries = new Map();
  function activity(capture, output) {
    capturing = capture;
    outputActive = output;
    const active = capture || output;
    if (active !== activitySent && !closing) {
      activitySent = active;
      write(backend, {op:"voice_activity", active});
    }
  }
  function traceStage(delivery, stage) {
    if (delivery && env.ME4_RAG_TRACE === "1")
      write(backend, {op:"rag_stage", turn_key:delivery.turn_key, stage});
  }
  function acknowledge(delivery, status, modality) {
    if (!delivery) return;
    if (["started","completed","interrupted","unknown"].includes(status))
      traceStage(delivery, "playback_" + status);
    for (const segment_id of delivery.segment_ids) {
      control({kind:"rag_delivery", version:1, turn_key:delivery.turn_key,
        packet_id:delivery.packet_id, segment_id, status, modality});
    }
  }
  function sendAudio(event, receipt) {
    // Native say is remote session commentary. Private results stay in Files/console.
    const text = nativeLive && (privateTurn || event.delivery) ? "The local result is in the console." : event.audio;
    if (!nativeLive) {
      activity(capturing, true);
      deliveries.set(receipt, event.delivery);
      acknowledge(event.delivery, "queued", "cascaded_pcm");
    } else acknowledge(event.delivery, "unknown", "native_live");
    write(mic, {op:"say", epoch:event.epoch, text, receipt});
  }
  function finishFirst() {
    if (!firstPlayback?.played || !firstPlayback.terminal) return;
    const event = firstPlayback.terminal;
    const completed = firstPlayback.completed;
    firstPlayback = undefined;
    if (event.audio) sendAudio(event, String(event.revision));
    else if (!event.delivery && completed) control({kind:"played", revision:event.revision});
  }
  const sources = new Map();
  const paint = () => windowUpdate("voice", face.state);
  const print = (text, shown) => process.stdout.write(clean(text) + "\n", shown);
  const blank = () => windowUpdate("files", {state:"idle",packets:[]});

  function stop(code = 0) {
    if (closing) return;
    closing = true;
    process.exitCode = code;
    clearInterval(poll);
    if (mic) mic.stdin.end(JSON.stringify({op:"close"})+"\n");
    core.stdin.end();
    backend.stdin.end(JSON.stringify({op:"close"})+"\n");
    terminal?.close();
    if (terminal) process.stdin.destroy();
  }
  function fail(error) {
    if (closing) return;
    console.error(clean(error.message));
    stop(1);
  }
  function control(event, meta = {}) {
    if (closing) return;
    if (pending.length >= 64) return fail(Error("Session control queue is full."));
    pending.push({generation, ...meta});
    write(core,event);
  }
  function invalidate(kind) {
    deliveries.clear();
    selection = undefined;
    privateTurn = false;
    activity(false, false);
    generation++;
    revision = 0;
    firstPlayback = undefined;
    sources.clear();
    write(backend,{op:"revoke"});
    control({kind});
    blank();
  }

  records(core, event => {
    const meta = pending.shift();
    if (meta?.handshake && event.op !== "rag_ready") return fail(Error("Controller lacks retrieval protocol v1."));
    if (!meta || closing || meta.generation !== generation) return;
    if (event.op === "error") {
      face.state.foreground = false;
      paint();
      print(event.message);
      if (question) stop(1);
    } else if (event.op === "answer") {
      firstPlayback = undefined;
      if (event.intent?.version !== 1 || !event.turn_key) return fail(Error("Controller did not bind this turn."));
      revision = event.revision;
      privateTurn = event.intent.must_ground;
      if (privateTurn && nativeLive && mic && event.epoch !== null)
        write(mic,{op:"document_gate",epoch:event.epoch});
      if (meta.user_audio_end_ns !== undefined) event.user_audio_end_ns = meta.user_audio_end_ns;
      outputRevoked = false;
      prefixConfirmed = true;
      selection = undefined;
      face.state.foreground = true;
      face.state.output = "";
      paint();
      const local = localQuestion(event.text);
      if (local !== event.text || /^(?:please )?(?:search (?:the )?(?:web|internet|brave) for|look up online|web search for) /i.test(event.text)) {
        const scope = scopeLectureLookup({op:"resolve",source:event.text,recent_turns:event.history.map(t=>t[0])}, local !== event.text || event.intent.must_ground);
        if (scope && scope.source) {
          if (local !== event.text) event.local = local;
          event.public_query = scope.source;
        } else {
          print("The public query needs a standalone subject. Use /lookup followed by the public question.");
          face.state.foreground = false; paint();
          if (question) stop(1);
          return;
        }
      }
      write(backend,{...event,lecture_site:lectureSiteRequest(event.text),native_live:nativeLive,oneshot:Boolean(question)});
    } else if (event.op === "speak" && event.revision === revision && mic && !nativeLive) {
      const receipt = revision + "/first";
      prefixConfirmed = false;
      firstPlayback = {receipt, played:false};
      sendAudio(event, receipt);
    } else if (event.op === "present" && event.revision === revision) {
      face.state.foreground = false;
      face.state.output = event.speech;
      paint();
      const items = sources.get(revision) || [];
      sources.delete(revision);
      if (items.length) windowUpdate("files",{state:"supplied",packets:[{items}]});
      const content = [];
      for (const visual of event.visuals) {
        let detail = visual.markdown || "";
        if (visual.kind === "table") detail = [visual.columns,...visual.rows].map(c=>c.join(" | ")).join("\n");
        if (visual.source_ref) {
          const source = items.find(item=>item.source===visual.source_ref);
          if (source) detail = source.file + (source.page ? ", p. " + source.page : "") + "\n" + source.text;
        }
        print(visual.title + "\n" + detail);
        content.push({kind:"note",label:clean(visual.title).slice(0,80),detail:clean(detail).slice(0,140)});
      }
      if (content.length) windowUpdate("canvas",{board:{title:"Answer",rows:content},done:true});
      print(event.speech, () => {
        if (event.epoch === null && !event.delivery && !privateTurn && process.stdout.isTTY &&
            revision === event.revision) control({kind:"played", revision:event.revision});
      });
      if (event.delivery) selection = {turn_key:event.delivery.turn_key, packet_id:event.delivery.packet_id};
      // Neither a pipe write nor a window update acknowledges rendering. /select
      // explicitly names one current source for text/UI follow-up.
      if (event.epoch === null && event.delivery) acknowledge(event.delivery, "unknown", "console");
      if (event.epoch !== null && !outputRevoked && mic && event.speech) {
        if (firstPlayback) {
          firstPlayback.terminal = event;
          finishFirst();
        } else sendAudio(event, String(revision));
      }
      if (question) stop();
    }
  }, fail);

  const owner_scope = createHash("sha256").update(JSON.stringify([
    env.ME3_PI_OWNER || "local-operator", env.ME3_LECTURE_SOURCE || "", env.ME3_LECTURE_CACHE || "",
  ])).digest("hex");
  control({kind:"rag_session", version:1, session_id:randomUUID(), owner_scope}, {handshake:true});

  function watchJobs() {
    if (watchPending || closing) return;
    watchPending = true;
    write(backend,{op:"jobs",watch:true});
  }

  records(backend, event => {
    if (closing) return;
    switch (event.kind) {
      case "ready":
        paint();
        print("Beemo · " + event.harness + " · /me3 duplex, /browse, /files, /select ID, /lookup, /task, /jobs, /read, /cancel, /quit");
        if (question) typed(question);
        if (monitorJobs) {
          watchJobs();
          poll = setInterval(watchJobs,1000);
        }
        // Initial startup and a later switch to cascaded media share this gate.
        // fall through
      case "foreground_ready":
        foregroundReady = true;
        if (openWhenReady) {
          openWhenReady = false;
          toggleMic();
        }
        break;
      case "files_index":
        windowUpdate("files-index", {message:event.message});
        break;
      case "rag_packet":
        if (event.revision === revision) {
          privateTurn = true;
          if (nativeLive && mic && event.packet.turn_key.epoch !== null)
            write(mic,{op:"document_gate",epoch:event.packet.turn_key.epoch});
          control(event);
        }
        break;
      case "segment":
        if (event.revision === revision && !nativeLive) control(event);
        break;
      case "result":
        if (event.revision !== revision) break;
        if (event.decision_reason === "source_changed") {
          outputRevoked = true;
          firstPlayback = undefined;
          selection = undefined;
          deliveries.clear();
          if (mic && !nativeLive) write(mic, {op:"cut"});
          activity(capturing, false);
        }
        sources.set(revision,event.items);
        control({kind:"result",revision,presentation:event.presentation,sources:event.sources,grounding:event.grounding,decision_reason:event.decision_reason});
        break;
      case "submitted": print("Job accepted · " + event.id); break;
      case "jobs":
        if (event.watch) {
          watchPending = false;
          watchFailure = undefined;
        }
        windowUpdate("agents", event.jobs);
        if (!event.watch && (!poll || jobsPending)) {
          print(event.jobs.map(j=>j.id+" · "+j.status).join("\n") || "No jobs.");
          jobsPending = false;
        }
        if (question && question === "/jobs") {stop(); break;}
        if (!poll && event.jobs.some(j=>["running","queued"].includes(j.status)))
          poll = setInterval(watchJobs,1000);
        if (poll && !monitorJobs && !event.jobs.some(j=>["running","queued"].includes(j.status))) {
          clearInterval(poll); poll = undefined;
        }
        break;
      case "job_result": print(event.text); if (question) stop(); break;
      case "failure":
        if (event.watch) {
          watchPending = false;
          if (watchFailure !== event.message) print("Agents monitor · " + event.message);
          watchFailure = event.message;
          break;
        }
        if (event.revision != null && event.revision !== revision) break;
        face.state.foreground = false;
        paint();
        print(event.message);
        if (question) stop(1);
        break;
    }
  }, fail);
  for (const child of [core,backend]) child.on("exit", () => {
    if (!closing) fail(Error("The selected local adapter exited."));
  });

  function toggleMic() {
    if (!nativeLive && !mic && !foregroundReady) {
      openWhenReady = !openWhenReady;
      return;
    }
    invalidate("reset");
    if (mic) {
      const child = mic;
      if (!child.stdin.writableEnded) child.stdin.end('{"op":"close"}\n');
      // Hold the device lease until the old process actually releases it.
      return;
    }
    face.audio({kind:"starting"});
    paint();
    const child = spawn(python,["-m",nativeLive ? "integrations.me4.live" : "me3.parakeet_voice"],{...options,cwd:nativeLive ? root : runtime,
      stdio:[process.platform==="win32"?"overlapped":"pipe","pipe","inherit"]});
    mic = child;
    let failed = false;
    function micFailure(error) {
      failed = true;
      if (!closing) print(error.message || "Audio adapter failed.");
      child.kill();
    }
    records(child,e=>{
      if (closing || mic !== child || child.stdin.writableEnded) return;
      if (e.kind === "document_output_blocked") {
        face.state.output = "";
        face.state.delegationStatus = clean(e.message);
        print(e.message);
        paint();
      }
      if (e.kind === "delegation_status") {
        face.state.delegationStatus = clean(e.message);
        face.state.canEnroll = e.enroll === true;
        if (e.blocked) print(face.state.delegationStatus);
        paint();
      }
      if (e.kind === "revised") invalidate("revoke");
      if (e.kind === "onset") activity(true, outputActive);
      if (e.kind === "discard" || e.kind === "commit") activity(false, outputActive);
      if (e.kind === "caption") {
        face.state[e.speaker === "input" ? "asr" : "output"] = clean(e.text);
        paint();
      }
      if (face.audio(e)) paint();
      if (e.kind === "error" || e.kind === "playback_error") {
        failed = true;
        print(e.message || "Audio adapter failed.");
      }
      if (["onset","final","discard","commit"].includes(e.kind)) {
        // Correlate endpoint metadata only when Rust accepts this exact commit.
        const end = e.user_audio_end_ns;
        const timing = e.kind === "commit" && Number.isSafeInteger(end) && end > 0 ? {user_audio_end_ns:end} : {};
        control(e, timing);
      }
      if (e.kind === "ready" && !nativeLive) write(child,{op:"listener",enabled:true});
      if (e.kind === "playback_error" || e.kind === "error") {
        for (const delivery of deliveries.values()) acknowledge(delivery, "unknown", "cascaded_pcm");
        deliveries.clear();
        firstPlayback = undefined;
        activity(capturing, false);
      }
      if (e.kind === "tts_first_pcm") traceStage(deliveries.get(e.receipt), "tts_first_pcm");
      if (deliveries.has(e.receipt) && ["playing","played","deferred","interrupted"].includes(e.kind)) {
        const delivery = deliveries.get(e.receipt);
        const status = playbackStatus(e, env.ME4_FRONTEND);
        acknowledge(delivery, status, "cascaded_pcm");
        if (status === "started") return;
        deliveries.delete(e.receipt);
        activity(capturing, deliveries.size > 0);
        if (firstPlayback && e.receipt === firstPlayback.receipt) {
          // Older adapters can drain output without reporting how many frames
          // were submitted. Keep the pipeline moving without a completed receipt.
          firstPlayback.played = e.kind === "played";
          firstPlayback.completed = status === "completed";
          prefixConfirmed = firstPlayback.completed;
          finishFirst();
        } else if (!delivery && prefixConfirmed && status === "completed" && e.receipt === String(revision))
          control({kind:"played",revision});
      }
    },micFailure);
    child.on("close",code=>{
      if (child !== mic) return;
      mic = undefined;
      face.audio({kind:failed || code ? "error" : "off"});
      face.state.canEnroll = false;
      if (nativeLive) face.state.delegationStatus = enrollmentStatus;
      if (!closing) {
        invalidate("reset"); paint();
        const next = afterMic;
        afterMic = undefined;
        if (next) typed(next);
      }
    });
  }

  async function switchProfile(name) {
    if (!["cascaded","live"].includes(name)) return print("Use /profile cascaded or /profile live.");
    if (name === env.ME4_FRONTEND || switching) return;
    switching = true;
    try {
      const probe = spawn(python, ["-m","integrations.me4.backend","doctor"], {
        cwd:root, env:{...env,ME4_FRONTEND:name}, stdio:["ignore","ignore","inherit"],
        windowsHide:true, timeout:10000,
      });
      const status = await new Promise((ok,bad)=>{probe.once("error",bad);probe.once("close",ok);});
      if (status !== 0) return print("The requested voice profile failed its configuration check.");
      if (closing) return;
      const reopen = Boolean(mic) || openWhenReady;
      openWhenReady = false;
      if (mic) {
        const old = mic;
        const released = new Promise(ok=>old.once("close",ok));
        if (!old.stdin.writableEnded) old.stdin.end('{"op":"close"}\n');
        await released;
      }
      if (closing) return;
      invalidate("reset");
      env.ME4_FRONTEND = name;
      nativeLive = name === "live";
      if (!nativeLive) {
        foregroundReady = false;
        write(backend,{op:"prewarm"});
      }
      Object.assign(face.state,{frontend:name,asr:"",output:"",foreground:false,
        delegationStatus:nativeLive ? enrollmentStatus : "",canEnroll:false});
      windowUpdate("canvas",{html:"",done:true});
      paint();
      print("Voice profile · " + name);
      if (reopen) toggleMic();
    } finally {switching = false;}
  }

  function typed(value) {
    const text = value.trim();
    if (!text) return;
    if (text.length > 4000) return print("Turn exceeds 4000 characters.");
    if (text === "/quit") return stop();
    if (switching) return print("Voice profile change in progress.");
    if (text.startsWith("/profile ")) return void switchProfile(text.slice(9).trim()).catch(fail);
    if (text === "/me3 duplex") return toggleMic();
    if (text === "/enroll") {
      if (nativeLive && mic && face.state.canEnroll) write(mic,{op:"enroll"});
      return;
    }
    if (text.startsWith("/select ")) {
      if (!selection) return print("No current evidence packet to select.");
      const evidence_id = text.slice(8).trim();
      control({kind:"rag_select", version:1, ...selection, evidence_id});
      return;
    }
    if (text === "/jobs") {jobsPending = true; return write(backend,{op:"jobs"});}
    if (text.startsWith("/task ")) return write(backend,{op:"task",text:text.slice(6),request_id:randomUUID()});
    if (text.startsWith("/read ") || text.startsWith("/cancel ")) {
      const [name,id] = text.split(/\s+/);
      return write(backend,{op:name === "/read" ? "read_job" : "cancel_job",id});
    }
    if (nativeLive && mic) {
      afterMic = text;
      if (!mic.stdin.writableEnded) mic.stdin.end('{"op":"close"}\n');
      return;
    }
    if (mic?.stdin.writable && !mic.stdin.writableEnded) {
      write(mic,{op:"cut"});
    }
    invalidate("revoke");
    control({kind:"typed",text});
  }
  if (!question) {
    terminal = createInterface({input:process.stdin,output:process.stdout,terminal:!!process.stdin.isTTY});
    terminal.on("line",typed);
    terminal.on("close",()=>stop());
  }
  process.once("SIGINT",()=>stop());
  process.once("SIGTERM",()=>stop());
}

const [mode = process.platform === "win32" ? "window" : "console", ...args] = argv;
if (mode === "doctor" && (args.length === 0 || (args.length === 1 && args[0] === "--rag")))
  execute(python,["-m","integrations.me4.backend","doctor",...args],root);
else if (mode === "live-smoke") execute(python,["-m","integrations.me4.live","--smoke"],root);
else if (mode === "window") {
  if (!mac && process.platform !== "win32") throw Error("Use bmod console on this platform.");
  execute(python,["-m","integrations.voicechat.window",process.execPath,fileURLToPath(import.meta.url),"console"],runtime);
} else if (mode === "console" || (mode === "ask" && args.join(" ").trim() &&
  (!args[0].startsWith("/") || /^\/(browse|files|lookup|read)\s/.test(args.join(" ")) || ["/browse", "/files", "/jobs"].includes(args.join(" "))))) {
  consoleSession(mode === "ask" ? args.join(" ") : undefined);
} else throw Error("Use bmod window, console, doctor, or ask <question>.");
