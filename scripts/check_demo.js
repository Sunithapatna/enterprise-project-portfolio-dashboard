// Open the browser demo in headless Chromium and compare its numbers with docs/sample-results/expected_values.json.
// Usage: node scripts/check_demo.js [--screens <dir>]
const path = require("path");
const fs = require("fs");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const expected = JSON.parse(fs.readFileSync(path.join(ROOT, "docs/sample-results/expected_values.json"), "utf8"));
const screens = process.argv.includes("--screens") ? process.argv[process.argv.indexOf("--screens") + 1] : null;

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto("file://" + path.join(ROOT, "docs/demo/index.html"));
  let failures = 0, compared = 0;
  for (const s of expected) {
    const got = await page.evaluate(([p, m]) => window.EPPD.compute(p, m), [s.portfolio, s.month]);
    for (const [k, want] of Object.entries(s.values)) {
      const v = got[k];
      const ok = typeof want === "number" ? Math.abs(v - want) <= Math.max(0.01, Math.abs(want) * 1e-6) : v === want;
      compared++;
      if (!ok) { failures++; console.log(`MISMATCH ${s.label} :: ${k}: demo=${v} expected=${want}`); }
    }
  }
  // the rendered cards on the default view
  const cards = await page.$$eval(".card", (els) => els.map((e) => [e.dataset.measure, e.querySelector(".v").textContent]));
  console.log("Overview cards:", cards.map((c) => c.join(" = ")).join(" | "));
  if (screens) {
    fs.mkdirSync(screens, { recursive: true });
    for (const tab of ["overview", "financials", "schedule", "risks"]) {
      await page.click(`.tab[data-page=${tab}]`);
      await page.screenshot({ path: path.join(screens, `demo-${tab}.png`), fullPage: true });
    }
  }
  await browser.close();
  if (errors.length) { console.log("Page errors:\n" + errors.join("\n")); failures++; }
  console.log(`${compared} values compared across ${expected.length} scenarios, ${failures} problems`);
  process.exit(failures ? 1 : 0);
})();
