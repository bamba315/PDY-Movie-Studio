// Desktop shell: starts the backend (and ComfyUI if configured), shows the app,
// and installs new releases from GitHub.
const { app, BrowserWindow, Menu, dialog, ipcMain, safeStorage, shell } = require("electron");
const { autoUpdater } = require("electron-updater");
const { spawn, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const net = require("node:net");
const path = require("node:path");

const setup = require("./setup");
const COMPONENTS = require("./ai-components.json");

const REPO = { owner: "bamba315", repo: "PDY-Movie-Studio" };
const SPEECH_FILES = ["kokoro-v1.0.onnx", "voices-v1.0.bin"];
const exe = process.platform === "win32" ? ".exe" : "";

const children = [];
let window = null;
let baseUrl = "";
let quitting = false;
// Where the running backend looks for the character tools.
let toolsFolder = "";

// Everything the user makes lives here, so updates never touch it.
const home = () => app.getPath("userData");
const dataDir = () => path.join(home(), "data");
const resource = (...parts) =>
  path.join(app.isPackaged ? process.resourcesPath : path.join(__dirname, "resources"), ...parts);

function readSettings() {
  try {
    return JSON.parse(fs.readFileSync(path.join(home(), "desktop.json"), "utf8"));
  } catch {
    return {};
  }
}

function writeSettings(changes) {
  fs.writeFileSync(path.join(home(), "desktop.json"), JSON.stringify({ ...readSettings(), ...changes }, null, 2));
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

function start(name, command, args, options) {
  const log = fs.openSync(path.join(home(), `${name}.log`), "w");
  const child = spawn(command, args, { ...options, windowsHide: true, stdio: ["ignore", log, log] });
  child.on("error", (error) => dialog.showErrorBox(`Could not start ${name}`, error.message));
  children.push(child);
  return child;
}

function stopAll() {
  for (const child of children.splice(0)) {
    if (child.exitCode !== null || !child.pid) continue;
    // FFmpeg and Blender are grandchildren; take the whole tree on Windows.
    if (process.platform === "win32") spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"]);
    else child.kill();
  }
}

/** A copy of the database from before each new version first opens it. */
function backupDatabase() {
  const database = path.join(dataDir(), "pdy_movies.db");
  if (!fs.existsSync(database) || readSettings().version === app.getVersion()) return;
  const folder = path.join(home(), "backups");
  fs.mkdirSync(folder, { recursive: true });
  fs.copyFileSync(database, path.join(folder, `before-${app.getVersion()}.db`));
}

async function startBackend() {
  fs.mkdirSync(path.join(dataDir(), "models"), { recursive: true });
  backupDatabase();
  writeSettings({ version: app.getVersion() });

  const port = await freePort();
  baseUrl = `http://127.0.0.1:${port}`;
  const tool = (name, fallback) => (fs.existsSync(resource("bin", name + exe)) ? resource("bin", name + exe) : fallback);
  const backend = start("backend", resource("backend", `pdy-backend${exe}`), [], {
    cwd: home(), // a .env file placed here overrides the defaults
    env: {
      ...process.env,
      PORT: String(port),
      STATIC_DIR: resource("web"),
      DATABASE_PATH: path.join(dataDir(), "pdy_movies.db"),
      MEDIA_ROOT: path.join(dataDir(), "media"),
      KOKORO_MODEL_PATH: path.join(dataDir(), "models", SPEECH_FILES[0]),
      KOKORO_VOICES_PATH: path.join(dataDir(), "models", SPEECH_FILES[1]),
      FFMPEG_PATH: tool("ffmpeg", "ffmpeg"),
      AI_TOOLS_DIR: (toolsFolder = path.join(aiRoot(), "tools")),
    },
  });

  for (let attempt = 0; attempt < 120; attempt++) {
    if (backend.exitCode !== null) break;
    try {
      if ((await fetch(`${baseUrl}/api/v1/health`)).ok) return;
    } catch {
      // Not listening yet.
    }
    await new Promise((done) => setTimeout(done, 500));
  }
  throw new Error(`The backend did not start. See ${path.join(home(), "backend.log")}`);
}

/** Starts the Windows portable build of ComfyUI, if a folder has been chosen. */
function startComfyUI() {
  const folder = readSettings().comfyFolder;
  if (!folder) return;
  const python = path.join(folder, "python_embeded", "python.exe");
  if (!fs.existsSync(python)) {
    dialog.showErrorBox("ComfyUI not found", `No python_embeded\\python.exe in ${folder}`);
    return;
  }
  start("comfyui", python, ["-s", path.join("ComfyUI", "main.py"), "--windows-standalone-build", "--disable-auto-launch"], { cwd: folder });
}

async function chooseComfyFolder() {
  const result = await dialog.showOpenDialog(window, {
    title: "Choose the ComfyUI_windows_portable folder",
    properties: ["openDirectory"],
  });
  if (result.canceled) return;
  writeSettings({ comfyFolder: result.filePaths[0] });
  await dialog.showMessageBox(window, { message: "Saved. Restart the app to start ComfyUI with it." });
}


// ---- Updates ---------------------------------------------------------------

const tokenFile = () => path.join(home(), "update-token");

function savedToken() {
  try {
    return safeStorage.decryptString(fs.readFileSync(tokenFile()));
  } catch {
    return "";
  }
}

function askForToken() {
  const prompt = new BrowserWindow({
    parent: window, modal: true, width: 520, height: 330, autoHideMenuBar: true,
    webPreferences: { preload: path.join(__dirname, "preload.js") },
  });
  prompt.loadFile(path.join(__dirname, "token.html"));
}

ipcMain.handle("save-token", (event, token) => {
  if (!safeStorage.isEncryptionAvailable()) throw new Error("Windows encryption is not available");
  fs.writeFileSync(tokenFile(), safeStorage.encryptString(token.trim()));
  BrowserWindow.fromWebContents(event.sender).close();
  checkForUpdates(true);
});

function checkForUpdates(byUser = false) {
  if (!app.isPackaged) return;
  // A token is only needed while the repository is private.
  const token = savedToken();
  autoUpdater.setFeedURL({ provider: "github", ...REPO, private: Boolean(token), ...(token && { token }) });
  autoUpdater
    .checkForUpdates()
    .then((result) => {
      if (byUser && !result?.isUpdateAvailable) {
        dialog.showMessageBox(window, { message: `Version ${app.getVersion()} is the latest.` });
      }
    })
    .catch((error) => {
      if (byUser) dialog.showErrorBox("Update check failed", error.message.slice(0, 600));
    });
}

async function jobsRunning() {
  try {
    const api = `${baseUrl}/api/v1/projects`;
    for (const project of await (await fetch(api)).json()) {
      const jobs = await (await fetch(`${api}/${project.id}/jobs`)).json();
      if (jobs.some((job) => job.status === "running" || job.status === "queued")) return true;
    }
  } catch {
    return false;
  }
  return false;
}

// A downloaded update installs when the app closes. Offer to do it now, but
// never interrupt generation work.
autoUpdater.on("update-downloaded", async (info) => {
  if (setupAbort || (await jobsRunning())) return;
  const { response } = await dialog.showMessageBox(window, {
    message: `Version ${info.version} is ready.`,
    detail: "Restart now to install it, or it installs when you next close the app.",
    buttons: ["Restart now", "Later"],
    cancelId: 1,
  });
  if (response === 0) {
    quitting = true;
    stopAll();
    autoUpdater.quitAndInstall();
  }
});

// ---- AI tools setup --------------------------------------------------------

let setupWindow = null;
let setupAbort = null;

const aiRoot = () => readSettings().aiFolder || path.join(app.getPath("home"), "PDY-AI");
const comfyFolder = () => readSettings().comfyFolder || path.join(aiRoot(), "ComfyUI_windows_portable");

function openSetup() {
  writeSettings({ setupSeen: true });
  if (setupWindow) return setupWindow.focus();
  setupWindow = new BrowserWindow({
    parent: window, width: 720, height: 760, autoHideMenuBar: true, backgroundColor: "#1c1c1e",
    title: "Set up AI tools", webPreferences: { preload: path.join(__dirname, "preload.js") },
  });
  setupWindow.loadFile(path.join(__dirname, "setup.html"));
  setupWindow.on("closed", () => {
    setupAbort?.abort();
    setupWindow = null;
  });
}

function detectGpu() {
  const result = spawnSync("nvidia-smi", ["--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], { encoding: "utf8", windowsHide: true });
  if (result.status !== 0) return null;
  const [name, memory] = result.stdout.split("\n")[0].split(",");
  return { name: name.trim(), gb: Math.round(Number(memory) / 1024) };
}

function freeGb(folder) {
  let existing = folder;
  while (!fs.existsSync(existing) && path.dirname(existing) !== existing) existing = path.dirname(existing);
  const stats = fs.statfsSync(existing);
  return Math.floor((stats.bavail * stats.bsize) / 1e9);
}

const setupState = () => ({
  components: COMPONENTS.map(({ files, tool, ...rest }) => rest),
  gpu: detectGpu(),
  folder: aiRoot(),
  freeGb: freeGb(aiRoot()),
});

ipcMain.handle("setup-state", setupState);

ipcMain.handle("setup-folder", async () => {
  const result = await dialog.showOpenDialog(setupWindow, { title: "Where should the AI tools go?", properties: ["openDirectory", "createDirectory"] });
  if (!result.canceled) writeSettings({ aiFolder: path.join(result.filePaths[0], "PDY-AI") });
  return setupState();
});

ipcMain.handle("setup-licence", (event, id) => {
  const item = COMPONENTS.find((c) => c.id === id);
  if (item?.gated) shell.openExternal(item.gated);
});

ipcMain.handle("setup-cancel", () => setupAbort?.abort());

/** Installs the chosen parts one after another behind a single progress bar. */
ipcMain.handle("setup-start", async (event, { ids, token }) => {
  if (setupAbort) throw new Error("Setup is already running");
  setupAbort = new AbortController();
  const { signal } = setupAbort;
  const chosen = COMPONENTS.filter((c) => ids.includes(c.id) || (c.id === "comfyui" && COMPONENTS.some((d) => d.files && ids.includes(d.id))));
  const total = chosen.reduce((sum, c) => sum + c.gb, 0);
  let finished = 0;
  let shown = 0;
  let reached = 0; // How far the current part has got; the bar never moves back within it.
  let current = null;
  const failed = [];
  const report = (fraction, detail) => {
    const now = Date.now();
    if (now - shown < 200 && fraction < 1) return;
    shown = now;
    reached = Math.max(reached, Math.min(fraction, 1));
    if (!event.sender.isDestroyed()) {
      event.sender.send("setup-progress", {
        percent: total ? ((finished + current.gb * reached) / total) * 100 : 0,
        name: current.name, detail,
      });
    }
  };
  const transfer = (label) => (received, size) =>
    report(size ? received / size : 0, `${label}: ${(received / 1e9).toFixed(2)} of ${(size / 1e9).toFixed(2)} GB`);

  try {
    const root = aiRoot();
    fs.mkdirSync(root, { recursive: true });
    for (current of chosen) {
      signal.throwIfAborted();
      reached = 0;
      report(0, "Starting");
      // A status message says what is happening, not how far along it is.
      const common = { signal, token, onStatus: (text) => report(reached, text) };
      try {
        if (current.id === "speech") {
          for (const [index, name] of SPEECH_FILES.entries()) {
            await setup.download(`https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/${name}`,
              path.join(dataDir(), "models", name), { ...common, onProgress: (r, s) => report((index + (s ? r / s : 0)) / SPEECH_FILES.length, name) });
          }
        } else if (current.id === "story") {
          await setup.installStoryWriter(root, "gemma4:12b", { ...common, onProgress: transfer("Story model") });
        } else if (current.id === "comfyui") {
          // The archive is deleted only after a full unpack, so one left behind means unpack it again.
          if (!fs.existsSync(path.join(comfyFolder(), "python_embeded", "python.exe")) || fs.existsSync(path.join(root, "comfyui.7z"))) {
            const folder = await setup.installComfyUI(root, resource("bin", `7za${exe}`), { ...common, onProgress: transfer("ComfyUI") });
            writeSettings({ comfyFolder: folder });
          } else {
            writeSettings({ comfyFolder: comfyFolder() });
          }
        } else if (current.tool) {
          await setup.installTool(root, current, {
            ...common, uv: resource("bin", `uv${exe}`), sevenZip: resource("bin", `7za${exe}`),
            onStatus: (text) => report(reached, text),
          });
        } else {
          const models = path.join(comfyFolder(), "ComfyUI", "models");
          for (const [index, file] of current.files.entries()) {
            await setup.download(file.url, path.join(models, file.folder, file.name), {
              ...common,
              onProgress: (r, s) => report((index + (s ? r / s : 0)) / current.files.length,
                `File ${index + 1} of ${current.files.length}: ${(r / 1e9).toFixed(2)} of ${(s / 1e9).toFixed(2)} GB`),
            });
          }
        }
      } catch (error) {
        if (signal.aborted) throw error;
        failed.push(`${current.name}: ${error.message}`);
        // Models have nowhere to go without ComfyUI.
        if (current.id === "comfyui") break;
      }
      finished += current.gb;
    }
    if (readSettings().comfyFolder && !children.some((c) => c.spawnargs.some((a) => a.includes("main.py")) && c.exitCode === null)) startComfyUI();
    if (toolsFolder !== path.join(root, "tools") && chosen.some((c) => c.tool)) {
      dialog.showMessageBox(setupWindow, { message: "Close and reopen PDY Movie Studio to use the tools in the new folder." });
    }
    return { failed };
  } catch (error) {
    return { failed, cancelled: signal.aborted, error: signal.aborted ? null : error.message };
  } finally {
    setupAbort = null;
  }
});

// ---- Window ----------------------------------------------------------------

function buildMenu() {
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    {
      label: "Studio",
      submenu: [
        { label: "Open data folder", click: () => shell.openPath(home()) },
        { label: "Choose ComfyUI folder…", click: chooseComfyFolder },
        { label: "Set up AI tools…", click: openSetup },
        { type: "separator" },
        { role: "quit" },
      ],
    },
    { label: "Edit", role: "editMenu" },
    { label: "View", role: "viewMenu" },
    {
      label: "Updates",
      submenu: [
        { label: "Check for updates", click: () => checkForUpdates(true) },
        { label: "Set GitHub token…", click: askForToken },
        { label: `Version ${app.getVersion()}`, enabled: false },
      ],
    },
  ]));
}

async function main() {
  await startBackend();
  startComfyUI();
  window = new BrowserWindow({ width: 1360, height: 900, backgroundColor: "#090b10", title: "PDY Movie Studio" });
  buildMenu();
  // Media links open inside the app; anything else goes to the real browser.
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith(baseUrl)) return { action: "allow" };
    if (url.startsWith("https://")) shell.openExternal(url);
    return { action: "deny" };
  });
  await window.loadURL(baseUrl);

  checkForUpdates();
  if (app.isPackaged && !readSettings().setupSeen) openSetup();
  setInterval(checkForUpdates, 30 * 60 * 1000);
}

// Two copies would run two job workers on one database.
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (window?.isMinimized()) window.restore();
    window?.focus();
  });
  app.whenReady().then(main).catch((error) => {
    const blocked = ["EPERM", "EACCES", "UNKNOWN"].includes(error.code);
    dialog.showErrorBox("PDY Movie Studio could not start", blocked
      ? `Windows did not let the studio's engine run (${error.message}).\n\nOpen Windows Security > Virus & threat protection > Protection history and look for "pdy-backend". File: ${resource("backend", `pdy-backend${exe}`)}`
      : error.message);
    app.quit();
  });
  app.on("window-all-closed", () => app.quit());
  app.on("before-quit", () => {
    if (!quitting) stopAll();
  });
}
