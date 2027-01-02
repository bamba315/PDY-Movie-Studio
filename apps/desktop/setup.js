// Installs the AI tools the studio drives. Plain Node, so it can be tested
// without Electron.
const fs = require("node:fs");
const path = require("node:path");
const { spawn } = require("node:child_process");

const COMFY_URL = "https://github.com/comfyanonymous/ComfyUI/releases/latest/download/ComfyUI_windows_portable_nvidia.7z";
const OLLAMA_URL = "https://github.com/ollama/ollama/releases/latest/download/OllamaSetup.exe";
const OLLAMA_API = "http://127.0.0.1:11434";

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

/** Downloads to `target`, continuing a partial file and retrying dropped connections. */
async function download(url, target, { token, signal, onProgress = () => {}, retries = 20, idleMs = 60000, wait = 2000 } = {}) {
  if (fs.existsSync(target)) return;
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const partial = `${target}.part`;
  let failures = 0;
  for (;;) {
    signal?.throwIfAborted();
    const have = fs.existsSync(partial) ? fs.statSync(partial).size : 0;
    const idle = new AbortController();
    let timer;
    const alive = () => {
      clearTimeout(timer);
      timer = setTimeout(() => idle.abort(new Error("The download stalled")), idleMs);
    };
    let received = have;
    try {
      alive();
      const headers = {};
      if (have) headers.Range = `bytes=${have}-`;
      if (token && new URL(url).hostname === "huggingface.co") headers.Authorization = `Bearer ${token}`;
      const response = await fetch(url, { headers, signal: signal ? AbortSignal.any([signal, idle.signal]) : idle.signal });
      // Asked for bytes past the end: the partial file is already whole.
      if (response.status === 416 && have && response.headers.get("content-range") === `bytes */${have}`) break;
      if (response.status === 401 || response.status === 403) {
        const error = new Error("Access refused. Accept the licence on the model's page and check your Hugging Face token.");
        error.final = true;
        throw error;
      }
      if (!response.ok) throw new Error(`Download failed (${response.status})`);
      const resumed = response.status === 206;
      if (!resumed) received = 0;
      const length = Number(response.headers.get("content-length")) || 0;
      const total = length ? received + length : 0;
      const file = fs.openSync(partial, resumed ? "a" : "w");
      try {
        for await (const chunk of response.body) {
          alive();
          fs.writeSync(file, chunk);
          received += chunk.length;
          onProgress(received, total);
        }
      } finally {
        fs.closeSync(file);
      }
      if (total && received < total) throw new Error("The connection closed early");
      break;
    } catch (error) {
      if (signal?.aborted || error.final) throw error;
      // Only count failures that made no progress.
      failures = received > have ? 1 : failures + 1;
      if (failures > retries) throw new Error(`${path.basename(target)}: ${error.message}`);
      await sleep(wait);
    } finally {
      clearTimeout(timer);
    }
  }
  fs.renameSync(partial, target);
}

/** Runs a program with no window. With a log file, a failure quotes its last lines. */
function run(command, args, { signal, env, cwd, log } = {}) {
  return new Promise((resolve, reject) => {
    const out = log ? fs.openSync(log, "a") : "ignore";
    const done = () => log && fs.closeSync(out);
    const child = spawn(command, args, { windowsHide: true, stdio: ["ignore", out, out], signal, env, cwd });
    child.on("error", (error) => {
      done();
      reject(error);
    });
    child.on("exit", (code) => {
      done();
      if (code === 0) return resolve();
      const tail = log ? fs.readFileSync(log, "utf8").trim().split("\n").slice(-6).join("\n") : "";
      reject(new Error(`${path.basename(command)} failed (${code})${tail && `\n${tail}`}`));
    });
  });
}

async function installComfyUI(root, sevenZip, options) {
  const folder = path.join(root, "ComfyUI_windows_portable");
  const marker = path.join(folder, ".pdy-complete");
  if (fs.existsSync(marker)) return folder;
  const archive = path.join(root, "comfyui.7z");
  await download(COMFY_URL, archive, options);
  options.onStatus?.("Unpacking ComfyUI (a few minutes)");
  await run(sevenZip, ["x", archive, `-o${root}`, "-y"], options);
  if (!fs.existsSync(path.join(folder, "python_embeded", "python.exe"))) throw new Error("ComfyUI did not unpack as expected");
  fs.writeFileSync(marker, "");
  fs.rmSync(archive);
  return folder;
}

const FETCH_MODELS = `
import json, sys
from huggingface_hub import snapshot_download
for model in json.loads(sys.argv[1]):
    snapshot_download(model["repo"], local_dir=model["to"], allow_patterns=model.get("files"), ignore_patterns=model.get("ignore"))
`;

/**
 * Installs one character tool into <root>/tools/<id>: its source at a pinned
 * commit, its own Python and packages, then its models. uv fetches Python
 * itself, so nothing else has to be on the machine.
 */
async function installTool(root, { id, tool }, options) {
  const { uv, sevenZip, signal, onStatus = () => {} } = options;
  const folder = path.join(root, "tools", id);
  const marker = path.join(folder, ".ready");
  if (fs.existsSync(marker)) return folder;
  const source = path.join(folder, "source");
  const venv = path.join(folder, "venv");
  fs.mkdirSync(folder, { recursive: true });
  const log = path.join(folder, "install.log");
  fs.writeFileSync(log, "");
  const env = {
    ...process.env,
    PYTHONUTF8: "1",
    UV_CACHE_DIR: path.join(root, "uv-cache"),
    UV_PYTHON_INSTALL_DIR: path.join(root, "python"),
    UV_PYTHON_PREFERENCE: "only-managed",
    UV_HTTP_TIMEOUT: "300",
  };

  if (!fs.existsSync(path.join(source, ".extracted"))) {
    onStatus("Downloading the program");
    const archive = path.join(folder, "source.zip");
    await download(`https://codeload.github.com/${tool.repo}/zip/${tool.commit}`, archive, options);
    const unpacked = path.join(folder, `${tool.repo.split("/")[1]}-${tool.commit}`);
    fs.rmSync(unpacked, { recursive: true, force: true });
    await run(sevenZip, ["x", archive, `-o${folder}`, "-y"], { signal, log });
    fs.rmSync(source, { recursive: true, force: true });
    fs.renameSync(unpacked, source);
    fs.writeFileSync(path.join(source, ".extracted"), "");
    fs.rmSync(archive);
  }

  // A half-built environment from an interrupted run is started again; uv's cache makes it quick.
  onStatus(`Getting Python ${tool.python}`);
  fs.rmSync(venv, { recursive: true, force: true });
  await run(uv, ["venv", "--python", tool.python, venv], { signal, env, log });
  const python = path.join(venv, ...(process.platform === "win32" ? ["Scripts", "python.exe"] : ["bin", "python"]));

  const requirements = path.join(folder, "requirements.txt");
  if (tool.without) {
    const kept = fs.readFileSync(path.join(source, "requirements.txt"), "utf8")
      .split(/\r?\n/).filter((line) => !line.startsWith(tool.without));
    fs.writeFileSync(requirements, kept.join("\n"));
  }
  const fill = (text) => text.replace("{source}", source).replace("{requirements}", requirements);
  for (const [index, step] of tool.steps.entries()) {
    onStatus(`Installing its libraries, step ${index + 1} of ${tool.steps.length} (several minutes)`);
    await run(uv, ["pip", "install", "--python", python, ...step.map(fill)], { signal, env, log, cwd: source });
  }

  // Single files the program would otherwise fetch in the middle of its first job.
  for (const file of tool.files || []) {
    onStatus(`Downloading ${path.basename(file.to)}`);
    await download(file.url, path.join(source, file.to), options);
  }
  if (tool.models) {
    onStatus("Downloading its models (several GB)");
    await run(python, ["-c", FETCH_MODELS, JSON.stringify(tool.models)], { signal, env, log, cwd: source });
  }
  fs.writeFileSync(marker, "");
  return folder;
}

/** An Ollama that is already on this PC, wherever it was put, or undefined. */
function findOllama(env = process.env) {
  const usual = path.join(env.LOCALAPPDATA || "", "Programs", "Ollama");
  return [usual, ...(env.PATH || env.Path || "").split(path.delimiter)]
    .filter(Boolean).map((folder) => path.join(folder, "ollama.exe")).find((file) => fs.existsSync(file));
}

async function ollamaRunning() {
  try {
    return (await fetch(`${OLLAMA_API}/api/version`, { signal: AbortSignal.timeout(3000) })).ok;
  } catch {
    return false;
  }
}

/** Installs Ollama if needed, makes sure it is serving, and fetches the model. */
async function installStoryWriter(root, model, options) {
  if (!(await ollamaRunning())) {
    if (!findOllama()) {
      const installer = path.join(root, "OllamaSetup.exe");
      await download(OLLAMA_URL, installer, options);
      options.onStatus?.("Installing Ollama");
      await run(installer, ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], options);
      fs.rmSync(installer, { force: true });
    }
    for (let attempt = 0; attempt < 30 && !(await ollamaRunning()); attempt++) {
      if (attempt === 5) spawn(findOllama() || "ollama", ["serve"], { detached: true, windowsHide: true, stdio: "ignore" }).on("error", () => {}).unref();
      await sleep(1000);
    }
  }
  await pullModel(model, options);
}

async function pullModel(model, { signal, onProgress = () => {}, onStatus = () => {}, api = OLLAMA_API, stallMs = 600000 } = {}) {
  // Ollama can keep reporting the same byte count forever, so watch for change, not for lines.
  const stall = new AbortController();
  let timer;
  const alive = () => {
    clearTimeout(timer);
    timer = setTimeout(() => stall.abort(new Error(
      `The download of ${model} made no progress. Check the internet connection, then press Install to continue.`)), stallMs);
  };
  let pending = "";
  let last = "";
  let seen = "";
  const decoder = new TextDecoder();
  try {
    alive();
    const response = await fetch(`${api}/api/pull`, {
      method: "POST", body: JSON.stringify({ model }), signal: signal ? AbortSignal.any([signal, stall.signal]) : stall.signal,
    });
    if (!response.ok) throw new Error(`Ollama could not fetch ${model} (${response.status})`);
    for await (const chunk of response.body) {
      const lines = (pending + decoder.decode(chunk, { stream: true })).split("\n");
      pending = lines.pop();
      for (const line of lines.filter(Boolean)) {
        const update = JSON.parse(line);
        if (update.error) throw new Error(update.error);
        last = update.status;
        const now = `${update.status} ${update.completed || 0}`;
        if (now !== seen) alive();
        seen = now;
        // One or the other: the window drops a second report that follows at once.
        if (update.total) onProgress(update.completed || 0, update.total);
        else onStatus(`${model}: ${update.status}`);
      }
    }
  } finally {
    clearTimeout(timer);
  }
  if (last !== "success") throw new Error(`The download of ${model} stopped early. Try again.`);
}

module.exports = { COMFY_URL, OLLAMA_URL, download, findOllama, run, installComfyUI, installStoryWriter, installTool, pullModel };
