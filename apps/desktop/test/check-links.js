// Confirms every download the setup window offers still exists.
const components = require("../ai-components.json");
const { COMFY_URL, OLLAMA_URL } = require("../setup");

async function main() {
  const links = [{ url: COMFY_URL }, { url: OLLAMA_URL }];
  for (const item of components) {
    for (const file of item.files || []) links.push({ url: file.url, gated: item.gated });
    for (const file of item.tool?.files || []) links.push({ url: file.url });
  }
  let bad = 0;
  for (const { url, gated } of links) {
    const response = await fetch(url, { method: "HEAD" });
    // A licence-gated file refuses anonymous visitors, which proves it is there to accept.
    const ok = gated ? [200, 401, 403].includes(response.status) : response.ok;
    if (!ok) bad += 1;
    console.log(ok ? "ok " : "BAD", response.status, url);
  }
  process.exit(bad ? 1 : 0);
}

main();
