// Installs every character tool the way the setup window does (CI only).
const path = require("node:path");
const { installTool } = require("../setup");

async function main() {
  const root = process.argv[2];
  const options = {
    uv: path.resolve(__dirname, "../resources/bin/uv.exe"),
    sevenZip: path.resolve(__dirname, "../node_modules/7zip-bin/win/x64/7za.exe"),
  };
  let failed = 0;
  for (const item of require("../ai-components.json").filter((c) => c.tool)) {
    console.log(`== ${item.name}`);
    try {
      await installTool(root, item, { ...options, onStatus: (text) => console.log(text) });
    } catch (error) {
      failed += 1;
      console.log(`FAILED ${item.id}: ${error.message}`);
    }
  }
  process.exit(failed ? 1 : 0);
}

main();
