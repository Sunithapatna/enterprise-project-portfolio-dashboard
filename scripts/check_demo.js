// Open the browser demo in headless Chromium and compare its numbers with docs/sample-results/expected_values.json.
// Also checks the rounding and label policy and first-load rendering (fresh browser, empty cache, and a
// data.js request that fails once, as can happen for a moment while GitHub Pages deploys).
// Usage: node scripts/check_demo.js [--screens <dir>]
const path = require("path");
const fs = require("fs");
const http = require("http");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const expected = JSON.parse(fs.readFileSync(path.join(ROOT, "docs/sample-results/expected_values.json"), "utf8"));
const screens = process.argv.includes("--screens") ? process.argv[process.argv.indexOf("--screens") + 1] : null;

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml" };
function serve() {
  const docs = path.join(ROOT, "docs");
  const server = http.createServer((req, res) => {
    let p = decodeURIComponent(req.url.split("?")[0]);
    if (p.endsWith("/")) p += "index.html";
    const file = path.join(docs, p);
    if (!file.startsWith(docs) || !fs.existsSync(file)) { res.writeHead(404); res.end("not found"); return; }
    res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve(server)));
}

async function firstLoad(browser, url, failFirstData) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage();
  let n = 0;
  if (failFirstData) await page.route("**/data.js*", (r) => (n++ === 0 ? r.fulfill({ status: 404, body: "" }) : r.continue()));
  await page.goto(url, { waitUntil: "load" });
  await page.waitForFunction(() => document.querySelectorAll("#page-overview svg").length >= 2, null, { timeout: 8000 }).catch(() => {});
  const r = await page.evaluate(() => ({
    cards: document.querySelectorAll("#page-overview [data-cards] .card").length,
    charts: document.querySelectorAll("#page-overview svg").length,
    status: document.getElementById("load-status").hidden,
  }));
  await ctx.close();
  return r;
}

(async () => {
  const server = await serve();
  const URL = `http://127.0.0.1:${server.address().port}/demo/`;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(URL);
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
  // rounding and status policy: the same cases as tests/rounding_cases.json in pytest
  const cases = JSON.parse(fs.readFileSync(path.join(ROOT, "tests/rounding_cases.json"), "utf8")).cases;
  const res = await page.evaluate((cs) => cs.map((c) => {
    const v = c.value === "inf" ? Infinity : c.value === "nan" ? NaN : c.value;
    return { v: String(c.value), r: window.EPPD.round2(v), cpi: window.EPPD.status.CPI(v), spi: window.EPPD.status.SPI(v) };
  }), cases);
  res.forEach((r, i) => {
    const c = cases[i];
    compared++;
    if (r.r !== c.rounded || r.cpi !== c.CPI || r.spi !== c.SPI) { failures++; console.log(`ROUNDING ${r.v}: got ${r.r} / ${r.cpi} / ${r.spi}`); }
  });
  // every rendered CPI and SPI card label must agree with the number shown next to it, under each filter
  const pfs = await page.$$eval("#f-portfolio option", (o) => o.map((x) => x.value));
  const months = await page.$$eval("#f-month option", (o) => o.map((x) => x.value));
  for (const pf of pfs) {
    for (const m of months) {
      await page.selectOption("#f-portfolio", pf);
      await page.selectOption("#f-month", m);
      const shown = await page.$$eval('#page-overview .card[data-measure="CPI"], #page-overview .card[data-measure="SPI"]',
        (els) => els.map((e) => [e.dataset.measure, e.querySelector(".v").textContent, (e.querySelector(".h") || {}).textContent || ""]));
      for (const [k, txt, hint] of shown) {
        const x = parseFloat(txt);
        const want = isNaN(x) ? "not available" : k === "SPI" ? (x > 1 ? "ahead of schedule" : x === 1 ? "on schedule" : "behind schedule")
          : (x > 1 ? "under budget" : x === 1 ? "on budget" : "over budget");
        compared++;
        if (hint !== want) { failures++; console.log(`LABEL ${pf || "All"} ${m || "latest"} ${k}: shows ${txt} labelled "${hint}"`); }
      }
    }
  }
  await page.selectOption("#f-portfolio", "");
  await page.selectOption("#f-month", "");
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
  for (const [name, fail] of [["fresh browser", false], ["data.js fails once", true]]) {
    const r = await firstLoad(browser, URL, fail);
    compared++;
    const ok = r.cards === 5 && r.charts >= 2 && r.status;
    if (!ok) failures++;
    console.log(`First load (${name}): ${r.cards} cards, ${r.charts} charts, status message hidden: ${r.status} ${ok ? "OK" : "PROBLEM"}`);
  }
  await browser.close();
  server.close();
  if (errors.length) { console.log("Page errors:\n" + errors.join("\n")); failures++; }
  console.log(`${compared} values compared across ${expected.length} scenarios, ${failures} problems`);
  process.exit(failures ? 1 : 0);
})();
