import { spawnSync } from "node:child_process";
import { constants, copyFileSync, mkdirSync, realpathSync } from "node:fs";
import { resolve } from "node:path";
import { loadEnvFile } from "node:process";

const root = realpathSync(import.meta.dirname);
const client = realpathSync(resolve(root, "../.."));
const inheritedDeepgramKey = process.env.DEEPGRAM_API_KEY;
loadEnvFile(resolve(client, ".env"));

const voicechat = resolve(root, "integrations/voicechat");
const python = resolve(root, "../windows-frontend/venv/Scripts/python.exe");
const pi = resolve(voicechat, "node_modules/@earendil-works/pi-coding-agent/dist/cli.js");
const prompts = resolve(root, ".local/voice-prompts");
const profile = resolve(client, ".local/pi");
const provider = process.env.ME3_FOREGROUND_PROVIDER;
const model = process.env.ME3_FOREGROUND_MODEL;
const thinking = process.env.ME3_FOREGROUND_THINKING || "off";
if (!provider || !model) throw Error("Set the foreground provider and model in the project's .env.");

mkdirSync(prompts, { recursive: true });
for (const name of ["SYSTEM", "SOUL", "USER", "WORKER"]) {
  try {
    copyFileSync(resolve(voicechat, `templates/${name}.md`), resolve(prompts, `${name}.md`), constants.COPYFILE_EXCL);
  } catch (error) {
    if (error.code !== "EEXIST") throw error;
  }
}

const env = {
  ...process.env,
  PI_CODING_AGENT_DIR: profile,
  ME3_CLIENT_HOME: client,
  VOICECHAT_PYTHON: python,
  ME3_VOICE_PROMPT_DIR: prompts,
  ME3_VOICE_TTS: process.env.ME3_VOICE_TTS || "bmo",
  ME3_ASR_BACKEND: process.env.ME3_ASR_BACKEND || "deepgram",
  ME3_KOKORO_DIR: resolve(client, process.env.ME3_KOKORO_DIR || ".local/models/kokoro-int8-multi-lang-v1_0"),
};
delete env.PI_CODING_AGENT_SESSION_DIR;
delete env.PI_PACKAGE_DIR;
if (inheritedDeepgramKey === undefined) delete env.DEEPGRAM_API_KEY;

const trust = spawnSync(process.execPath, [resolve(voicechat, "project.mjs")], { cwd: root, env, stdio: "inherit" });
if (trust.error) throw trust.error;
if (trust.status !== 0) process.exit(trust.status ?? 1);

const tools = ["read_trial_brief", "create_website", "delegate_task", "delegated_task_status",
  "subagent", "revise_delegated_task", "web_lookup", "recall_web_search", "portfolio_research",
  "show_dashboard", "update_dashboard", "remember_detail", "publish_github_pages", "show_visual", "focus_panel"];
const lectureExtensions = [];
if (env.ME3_LECTURE_SOURCE && env.ME3_LIVE_BENCHMARK !== "1" && !env.ME3_FDBENCH_URL) {
  env.ME3_LECTURE_SOURCE = resolve(client, env.ME3_LECTURE_SOURCE);
  env.ME3_LECTURE_CACHE = resolve(client, env.ME3_LECTURE_CACHE || ".local/windows-frontend/lecture-index");
  env.ME3_LECTURE_EXTENSION = resolve(client, "integrations/bmo_lectures.mjs");
  env.ME3_LECTURE_PYTHON = env.ME3_LECTURE_PYTHON || python;
  env.ME3_PI_BIN = pi;
  env.ME3_NODE = process.execPath;
  env.PYTHONIOENCODING = "utf-8";
  lectureExtensions.push("--extension", env.ME3_LECTURE_EXTENSION);
  tools.push("lecture_material");
}
const options = ["--no-extensions", "--no-skills", "--no-context-files", "--no-prompt-templates",
  "--extension", resolve(voicechat, "pi.mjs"), ...lectureExtensions, "--tools", tools.join(","),
  "--provider", provider, "--model", model, "--thinking", thinking,
  "--system-prompt", "You are the ME3 voice assistant in the current Pi chat."];
if (`${provider}/${model}` === "openai-codex/gpt-6-luna" && thinking === "off") {
  options.push("--extension", resolve(voicechat, "luna.mjs"));
} else if (`${provider}/${model}` === "openrouter/deepseek/deepseek-v4.1-flash") {
  options.push("--extension", resolve(voicechat, "nitro.mjs"));
}

const probe = process.argv[2] === "--probe";
if (probe && !process.argv[3]) throw Error("Supply a question for the lecture probe.");
const command = probe ? [process.execPath, pi, ...options, "--no-session", "--mode", "json", "--print", process.argv[3]]
  : process.argv[2] === "--browser-check" ? [python, resolve(client,"beemo/tests/check_window.py"), process.execPath, pi, ...options, "--no-session"]
  : [python, "-m", "integrations.voicechat.window", process.execPath, pi, ...options];
const window = spawnSync(command[0], command.slice(1),
  { cwd: root, env, stdio: "inherit" });
if (window.error) throw window.error;
process.exit(window.status ?? 1);
