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

function run(command, args, { signal } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { windowsHide: true, stdio: "ignore", signal });
    child.on("error", reject);
    child.on("exit", (code) => (code === 0 ? resolve() : reject(new Error(`${path.basename(command)} failed (${code})`))));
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

const ollamaExe = () => path.join(process.env.LOCALAPPDATA || "", "Programs", "Ollama", "ollama.exe");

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
    if (!fs.existsSync(ollamaExe())) {
      const installer = path.join(root, "OllamaSetup.exe");
      await download(OLLAMA_URL, installer, options);
      options.onStatus?.("Installing Ollama");
      await run(installer, ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], options);
      fs.rmSync(installer, { force: true });
    }
    for (let attempt = 0; attempt < 30 && !(await ollamaRunning()); attempt++) {
      if (attempt === 5) spawn(ollamaExe(), ["serve"], { detached: true, windowsHide: true, stdio: "ignore" }).on("error", () => {}).unref();
      await sleep(1000);
    }
  }
  await pullModel(model, options);
}

async function pullModel(model, { signal, onProgress = () => {}, onStatus = () => {}, api = OLLAMA_API } = {}) {
  const response = await fetch(`${api}/api/pull`, { method: "POST", body: JSON.stringify({ model }), signal });
  if (!response.ok) throw new Error(`Ollama could not fetch ${model} (${response.status})`);
  let pending = "";
  let last = "";
  const decoder = new TextDecoder();
  for await (const chunk of response.body) {
    const lines = (pending + decoder.decode(chunk, { stream: true })).split("\n");
    pending = lines.pop();
    for (const line of lines.filter(Boolean)) {
      const update = JSON.parse(line);
      if (update.error) throw new Error(update.error);
      last = update.status;
      onStatus(`${model}: ${update.status}`);
      if (update.total) onProgress(update.completed || 0, update.total);
    }
  }
  if (last !== "success") throw new Error(`The download of ${model} stopped early. Try again.`);
}

module.exports = { COMFY_URL, OLLAMA_URL, download, installComfyUI, installStoryWriter, pullModel };
