const assert = require("node:assert");
const fs = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const { test } = require("node:test");

const { download, findOllama, pullModel, run } = require("../setup");

const body = Buffer.alloc(300000, 7);
const folder = () => fs.mkdtempSync(path.join(os.tmpdir(), "pdy-"));

async function serve(handler, work) {
  const server = http.createServer(handler);
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  try {
    await work(`http://127.0.0.1:${server.address().port}`);
  } finally {
    server.closeAllConnections();
    server.close();
  }
}

test("a dropped download resumes where it stopped", async () => {
  const ranges = [];
  await serve((request, response) => {
    ranges.push(request.headers.range);
    const from = Number(/bytes=(\d+)-/.exec(request.headers.range || "")?.[1] || 0);
    response.writeHead(from ? 206 : 200, { "Content-Length": body.length - from });
    if (from) response.end(body.subarray(from));
    else response.write(body.subarray(0, 100000), () => setTimeout(() => response.destroy(), 100));
  }, async (url) => {
    const target = path.join(folder(), "model.bin");
    await download(url, target, { wait: 10 });
    assert.ok(fs.readFileSync(target).equals(body));
    assert.match(ranges[1], /^bytes=\d+-$/);
  });
});

test("a refused download explains the licence and is not retried", async () => {
  let calls = 0;
  await serve((request, response) => {
    calls += 1;
    response.writeHead(401).end();
  }, async (url) => {
    await assert.rejects(download(url, path.join(folder(), "x"), { wait: 10 }), /licence/);
    assert.equal(calls, 1);
  });
});

test("a model pull that ends early is an error", async () => {
  await serve((request, response) => response.end('{"status":"pulling"}\n'), async (url) => {
    await assert.rejects(pullModel("m", { api: url }), /stopped early/);
  });
});

test("a model pull reports bytes as progress, not as a status", async () => {
  const seen = [];
  await serve((request, response) => response.end('{"status":"pulling abc","total":10,"completed":4}\n{"status":"success"}\n'), async (url) => {
    await pullModel("m", { api: url, onProgress: (r, s) => seen.push(`${r}/${s}`), onStatus: (text) => seen.push(text) });
  });
  assert.deepStrictEqual(seen, ["4/10", "m: success"]);
});

test("a model pull that stops moving is an error", async () => {
  await serve((request, response) => {
    const timer = setInterval(() => response.write('{"status":"pulling abc","total":10,"completed":4}\n'), 20);
    response.on("close", () => clearInterval(timer));
  }, async (url) => {
    await assert.rejects(pullModel("m", { api: url, stallMs: 300 }), /made no progress/);
  });
});

test("an Ollama already on the PC is found, in its usual place or on the PATH", () => {
  const local = folder();
  const elsewhere = folder();
  assert.strictEqual(findOllama({ LOCALAPPDATA: local, PATH: elsewhere }), undefined);
  fs.writeFileSync(path.join(elsewhere, "ollama.exe"), "");
  assert.strictEqual(findOllama({ LOCALAPPDATA: local, PATH: elsewhere }), path.join(elsewhere, "ollama.exe"));
  const usual = path.join(local, "Programs", "Ollama");
  fs.mkdirSync(usual, { recursive: true });
  fs.writeFileSync(path.join(usual, "ollama.exe"), "");
  assert.strictEqual(findOllama({ LOCALAPPDATA: local, PATH: elsewhere }), path.join(usual, "ollama.exe"));
});

test("every character tool is pinned and fully described", () => {
  const tools = require("../ai-components.json").filter((c) => c.tool);
  assert.deepStrictEqual(tools.map((c) => c.id).sort(), ["expression", "faceswap", "lipsync", "voice"]);
  for (const { tool } of tools) {
    assert.match(tool.commit, /^[0-9a-f]{40}$/);
    assert.ok(tool.python && tool.steps.length);
  }
});

test("a failed program reports the end of its log", async () => {
  const log = path.join(folder(), "install.log");
  await assert.rejects(run(process.execPath, ["-e", "console.error('no such package'); process.exit(2)"], { log }), /no such package/);
});
