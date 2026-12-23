// Exports transparent stills of the portfolio's drawn character.
// Usage: node _src/capture_figure.js <portfolio dir> <out dir>
// Needs playwright-core and its headless Chromium (set PLAYWRIGHT_CORE / CHROMIUM if they moved).
const os = require("os"), path = require("path"), fs = require("fs");
const [, , portfolio, out] = process.argv;
const { chromium } = require(process.env.PLAYWRIGHT_CORE || path.join(os.homedir(), "code/salaIntern/sala-sprint/node_modules/playwright-core"));
const executablePath = process.env.CHROMIUM || path.join(os.homedir(), ".cache/ms-playwright-local/chromium_headless_shell-1255/chrome-headless-shell-mac-arm64/chrome-headless-shell");
(async () => {
  const b = await chromium.launch({ executablePath, headless: true });
  try {
    const p = await b.newPage({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 1 });
    p.on("pageerror", (e) => { console.error(e.message); process.exitCode = 1; });
    const html = path.join(out, "figure.html");
    const url = (f) => "file://" + path.join(path.resolve(portfolio), f);
    fs.writeFileSync(html, `<html class="motion"><body><div id="stage" style="width:1200px;height:3000px"><canvas id="figure"></canvas></div>
<script src="${url("rig.js")}"></script><script src="${url("toon.js")}"></script></body></html>`);
    await p.goto("file://" + path.resolve(html));
    for (const [name, scene, outfit] of [["wave-suit", "contact", "suit"], ["wave-kit", "contact", "kit"], ["back-kit", "player", "kit"], ["work", "work", "kit"], ["highlights", "highlights", "kit"], ["skills", "skills", "suit"]]) {
      const data = await p.evaluate(([scene, outfit]) => {
        Toon.measure(); Toon._wear(outfit); Toon._freeze(scene);
        return document.getElementById("figure").toDataURL("image/png");
      }, [scene, outfit]);
      fs.writeFileSync(path.join(out, name + ".png"), Buffer.from(data.split(",")[1], "base64"));
    }
    fs.unlinkSync(html);
  } finally { await b.close(); }
})();
