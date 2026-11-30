/* Enterprise Project Portfolio Management Dashboard: browser demo.
   Re-implements the report's DAX measures over the synthetic data in data.js.
   No libraries, no server, no tracking. */
(function () {
  "use strict";

  // ------------------------------------------------------------ rounding policy (shared with the Python reference and docs)
  // Ratios are rounded to 2 decimals, half away from zero, BEFORE they are displayed or labelled, so a card never shows
  // "1.00" next to "behind schedule". Blank or non-finite values (for example division by zero) are "not available".
  const round2 = (v) => (v == null || !Number.isFinite(v) ? null : (Math.sign(v) * Math.round((Math.abs(v) + Number.EPSILON) * 100)) / 100 || 0);
  const label3 = (above, equal, below) => (v) => { const x = round2(v); return x == null ? "not available" : x > 1 ? above : x === 1 ? equal : below; };
  const STATUS = {
    CPI: label3("under budget", "on budget", "over budget"),
    SPI: label3("ahead of schedule", "on schedule", "behind schedule"),
  };
  window.EPPD = { round2, status: STATUS };

  // ------------------------------------------------------------ loading
  // data.js is a separate file. If it is missing (for example for a moment while GitHub Pages is deploying) the
  // page retries with a fresh URL and then shows a visible message, instead of leaving empty charts.
  const statusEl = document.getElementById("load-status");
  const dataTag = document.querySelector('script[src^="data.js"]');
  const version = dataTag && dataTag.getAttribute("src").includes("?") ? dataTag.getAttribute("src").split("?")[1] : "";
  function showStatus(html) { if (statusEl) { statusEl.innerHTML = html; statusEl.hidden = false; } }
  function boot(tries) {
    const d = window.EPPD_DATA;
    if (d && d.dim_portfolio) {
      if (statusEl) statusEl.hidden = true;
      try { start(d); } catch (e) {
        console.error(e);
        showStatus('<strong>The report could not be drawn.</strong> Please <a href="">reload the page</a>. If it keeps happening, the <a href="https://github.com/Sunithapatna/enterprise-project-portfolio-dashboard">repository</a> has screenshots of every page.');
      }
      return;
    }
    if (tries >= 3) {
      showStatus('<strong>The report data did not load.</strong> Check your connection and <a href="">reload the page</a>.');
      return;
    }
    showStatus("Loading report data…");
    const s = document.createElement("script");
    s.src = "data.js?" + (version ? version + "&" : "") + "retry=" + (tries + 1) + "-" + Date.now();
    s.onload = () => boot(tries + 1);
    s.onerror = () => setTimeout(() => boot(tries + 1), 600 * (tries + 1));
    document.head.appendChild(s);
  }

  function start(raw) {
  // ------------------------------------------------------------ data
  const rows = (name) => raw[name].rows.map((r) => Object.fromEntries(raw[name].cols.map((c, i) => [c, r[i]])));
  const portfolios = rows("dim_portfolio");
  const programs = rows("dim_program");
  const dates = rows("dim_date").sort((a, b) => (a.date < b.date ? -1 : 1));
  const snaps = rows("fact_project_snapshot");
  const budget = rows("fact_budget");
  const milestones = rows("fact_milestone");
  const risks = rows("fact_risk");
  const alloc = rows("fact_resource_allocation");

  const pfByKey = Object.fromEntries(portfolios.map((p) => [p.portfolio_key, p.portfolio_name]));
  const prgByKey = Object.fromEntries(programs.map((p) => [p.program_key, p]));
  const projects = rows("dim_project").map((p) => {
    const prg = prgByKey[p.program_key];
    return Object.assign(p, { program_name: prg.program_name, portfolio_name: pfByKey[prg.portfolio_key] });
  });
  const projByKey = Object.fromEntries(projects.map((p) => [p.project_key, p]));
  const snapsByProject = {};
  snaps.forEach((s) => (snapsByProject[s.project_key] = snapsByProject[s.project_key] || []).push(s));
  Object.values(snapsByProject).forEach((list) => list.sort((a, b) => (a.snapshot_date < b.snapshot_date ? -1 : 1)));
  const ACTIVE = new Set(["Initiation", "Planning", "Execution"]);
  const latestDate = dates[dates.length - 1].date;
  const dateOf = (ym) => (ym ? dates.find((d) => d.year_month === ym).date : latestDate);

  // ------------------------------------------------------------ measures (mirror the DAX in model/measures.dax)
  const sum = (a, f) => a.reduce((t, x) => t + (f ? f(x) : x), 0);
  const div = (a, b) => (b ? a / b : null);

  function scope(portfolio) {
    const ps = portfolio ? projects.filter((p) => p.portfolio_name === portfolio) : projects;
    return { ps, keys: new Set(ps.map((p) => p.project_key)) };
  }
  // each project's latest snapshot on or before maxDate
  function lastSnaps(ps, maxDate) {
    const out = new Map();
    ps.forEach((p) => {
      const list = snapsByProject[p.project_key] || [];
      let last = null;
      for (const s of list) { if (s.snapshot_date <= maxDate) last = s; else break; }
      if (last) out.set(p.project_key, last);
    });
    return out;
  }
  function ev(ps, maxDate) {
    const last = lastSnaps(ps, maxDate);
    const L = [...last.values()];
    const pv = sum(L, (s) => s.planned_value), evv = sum(L, (s) => s.earned_value), ac = sum(L, (s) => s.actual_cost);
    const bac = sum(ps, (p) => p.budget_at_completion);
    const eac = sum(ps, (p) => {
      const s = last.get(p.project_key);
      const cpi = s ? div(s.earned_value, s.actual_cost) : null;
      return cpi ? p.budget_at_completion / cpi : p.budget_at_completion;
    });
    const rag = { Red: 0, Amber: 0, Green: 0 };
    L.forEach((s) => { if (s.overall_rag in rag) rag[s.overall_rag]++; });
    return { last, pv, ev: evv, ac, bac, eac, cpi: div(evv, ac), spi: div(evv, pv), rag };
  }

  function compute(portfolio, month) {
    const maxDate = dateOf(month);
    const { ps, keys } = scope(portfolio);
    const e = ev(ps, maxDate);
    const bud = budget.filter((b) => keys.has(b.project_key) && (!month || b.month_end === maxDate));
    const bAmt = sum(bud, (b) => b.budget_amount), aAmt = sum(bud, (b) => b.actual_amount);
    const ms = milestones.filter((m) => keys.has(m.project_key));
    const due = ms.filter((m) => m.planned_date <= maxDate && m.status !== "Cancelled");
    const onTime = ms.filter((m) => m.status === "Complete" && m.slip_days <= 7 && m.planned_date <= maxDate);
    const done = ms.filter((m) => m.status === "Complete");
    const rk = risks.filter((r) => keys.has(r.project_key) && r.status !== "Closed");
    const ra = alloc.filter((a) => keys.has(a.project_key));
    const pf = sum(ra, (a) => a.planned_fte), af = sum(ra, (a) => a.actual_fte);
    const ragN = e.rag.Red + e.rag.Amber + e.rag.Green;
    return {
      as_of: maxDate,
      "Active Projects": ps.filter((p) => ACTIVE.has(p.lifecycle_stage)).length,
      "Budget at Completion": e.bac, "Earned Value": e.ev, "Actual Cost": e.ac, "Planned Value": e.pv,
      CPI: e.cpi, SPI: e.spi, "Estimate at Completion": e.eac, "Variance at Completion": e.bac - e.eac,
      "Projects Red": e.rag.Red, "Projects Amber": e.rag.Amber, "Projects Green": e.rag.Green,
      "% Projects Red": div(e.rag.Red, ragN),
      "Budget Amount": bAmt, "Actual Spend": aAmt, "Budget Variance %": div(bAmt - aAmt, bAmt),
      "Milestones Due": due.length, "Milestones On Time": onTime.length, "Milestone On-Time %": div(onTime.length, due.length),
      "Average Slip (days)": done.length ? sum(done, (m) => m.slip_days) / done.length : null,
      "Open Risks": rk.length, "High Risks": rk.filter((r) => r.risk_score >= 15).length, "Risk Exposure": sum(rk, (r) => r.risk_score),
      "Planned FTE": pf, "Utilization %": div(af, pf),
    };
  }
  window.EPPD.compute = compute;

  // ------------------------------------------------------------ formatting
  const money = (v) => {
    if (v == null) return "–";
    const a = Math.abs(v);
    const s = a >= 1e6 ? "$" + (a / 1e6).toFixed(1) + "M" : a >= 1e3 ? "$" + Math.round(a / 1e3) + "K" : "$" + Math.round(a);
    return v < 0 ? "(" + s + ")" : s;
  };
  const moneyFull = (v) => (v == null ? "–" : (v < 0 ? "($" : "$") + Math.round(Math.abs(v)).toLocaleString("en-US") + (v < 0 ? ")" : ""));
  const pct = (v) => (v == null ? "–" : (v * 100).toFixed(1) + "%");
  const r2 = (v) => { const x = round2(v); return x == null ? "–" : x.toFixed(2); };
  const FMT = {
    "Active Projects": String, "Budget at Completion": money, CPI: r2, SPI: r2, "% Projects Red": pct,
    "Budget Amount": money, "Actual Spend": money, "Budget Variance %": pct, "Estimate at Completion": money, "Variance at Completion": money,
    "Milestones Due": String, "Milestones On Time": String, "Milestone On-Time %": pct, "Average Slip (days)": (v) => (v == null ? "–" : v.toFixed(1)),
    "Open Risks": String, "High Risks": String, "Risk Exposure": String, "Planned FTE": (v) => v.toFixed(1), "Utilization %": pct,
  };
  const HINT = {
    CPI: STATUS.CPI,
    SPI: STATUS.SPI,
    "Budget Variance %": (v) => (v == null ? "" : v < 0 ? "spent more than phased budget" : "spent less than phased budget"),
    "Variance at Completion": (v) => (v < 0 ? "forecast overrun" : "forecast underrun"),
    "Budget at Completion": (v) => moneyFull(v),
    "Estimate at Completion": (v) => moneyFull(v),
  };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const ymLabel = (ym) => { const [y, m] = ym.split("-"); return new Date(+y, +m - 1, 1).toLocaleString("en-US", { month: "short" }) + " " + y; };

  // ------------------------------------------------------------ tooltip
  const tip = document.getElementById("tip");
  document.addEventListener("mousemove", (e) => {
    const t = e.target.closest && e.target.closest("[data-tip]");
    if (!t) { tip.classList.remove("on"); return; }
    tip.innerHTML = t.getAttribute("data-tip");
    tip.classList.add("on");
    const w = tip.offsetWidth, h = tip.offsetHeight;
    let x = e.clientX + 14, y = e.clientY + 14;
    if (x + w > innerWidth - 8) x = e.clientX - w - 14;
    if (y + h > innerHeight - 8) y = e.clientY - h - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  });

  // ------------------------------------------------------------ charts (inline SVG)
  const cw = (el) => Math.max(300, Math.round(el.clientWidth || 300));
  // round axis: about 4 intervals with 1/2/2.5/5 x 10^n steps
  function scale(lo, hi) {
    lo = Math.min(0, lo); hi = Math.max(0, hi);
    const raw = (hi - lo || 1) / 4, p = Math.pow(10, Math.floor(Math.log10(raw))), n = raw / p;
    const step = (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p;
    const min = Math.floor(lo / step) * step, max = Math.ceil(hi / step) * step, t = [];
    for (let v = min; v <= max + step / 2; v += step) t.push(Math.abs(v) < step / 1e6 ? 0 : v);
    return { min, max, t };
  }
  function ticks(min, max, n) { const out = []; for (let i = 0; i <= n; i++) out.push(min + ((max - min) * i) / n); return out; }
  const legend = (items) => '<div class="legend">' + items.map((i) => `<span><i class="${i.line ? "ln" : ""}" style="background:${i.color}"></i>${esc(i.name)}</span>`).join("") + "</div>";

  // horizontal bars; items: [{label, value, tip, key}], supports negatives
  function hbars(el, items, opt) {
    const W = cw(el), rowH = opt.rowH || 30, lw = Math.min(opt.labelW || 150, W * 0.4), H = items.length * rowH + 26;
    const vals = items.map((i) => i.value);
    const sc = scale(Math.min(...vals), Math.max(...vals)), min = sc.min, max = sc.max;
    const padL = min < 0 ? 58 : 0;
    const x = (v) => lw + padL + ((v - min) / (max - min || 1)) * (W - lw - padL - 50);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opt.aria)}">`;
    sc.t.forEach((t) => { s += `<line class="gl" x1="${x(t)}" x2="${x(t)}" y1="0" y2="${H - 22}"/><text x="${x(t)}" y="${H - 6}" text-anchor="middle">${opt.axis(t)}</text>`; });
    s += `<line class="base" x1="${x(0)}" x2="${x(0)}" y1="0" y2="${H - 22}"/>`;
    items.forEach((it, i) => {
      const y = i * rowH + 5, h = rowH - 12, x0 = x(Math.min(0, it.value)), w = Math.max(1, Math.abs(x(it.value) - x(0)));
      const dim = opt.selected && opt.selected !== it.key ? " dim" : "";
      const maxc = Math.floor(lw / 6.6); const lab = it.label.length > maxc ? it.label.slice(0, maxc - 1) + "…" : it.label;
      s += `<g data-tip="${esc(it.tip)}"${opt.onClick ? ` data-key="${esc(it.key)}"` : ""} class="${dim.trim()}">`;
      s += `<rect class="hit" x="0" y="${y - 4}" width="${W}" height="${rowH}"/>`;
      s += `<text x="${lw - 8}" y="${y + h / 2 + 4}" text-anchor="end">${esc(lab)}</text>`;
      s += `<rect class="mk" x="${x0}" y="${y}" width="${w}" height="${h}" rx="4" fill="${it.color || opt.color}"/>`;
      const lx = it.value < 0 ? x0 - 6 : x0 + w + 6;
      s += `<text class="lbl" x="${lx}" y="${y + h / 2 + 4}" text-anchor="${it.value < 0 ? "end" : "start"}">${opt.label(it.value)}</text></g>`;
    });
    el.innerHTML = (opt.legend || "") + s + "</svg>";
    if (opt.onClick) el.querySelectorAll("[data-key]").forEach((g) => g.addEventListener("click", () => opt.onClick(g.getAttribute("data-key"))));
  }

  // stacked horizontal bars; series: [{name,color,values[]}]
  function stacked(el, cats, series, opt) {
    const W = cw(el), rowH = 34, lw = Math.min(150, W * 0.4), H = cats.length * rowH + 26;
    const totals = cats.map((_, i) => sum(series, (s) => s.values[i]));
    const sc = scale(0, Math.max(...totals, 1)), max = sc.max;
    const x = (v) => lw + (v / max) * (W - lw - 40);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opt.aria)}">`;
    sc.t.forEach((t) => { s += `<line class="gl" x1="${x(t)}" x2="${x(t)}" y1="0" y2="${H - 22}"/><text x="${x(t)}" y="${H - 6}" text-anchor="middle">${Math.round(t)}</text>`; });
    cats.forEach((c, i) => {
      const y = i * rowH + 6, h = rowH - 14;
      const dim = opt.selected && opt.selected !== c ? "dim" : "";
      let acc = 0;
      const tipTxt = `<b>${esc(c)}</b><br>` + series.map((se) => `${esc(se.name)}: ${se.values[i]}`).join("<br>");
      s += `<g data-tip="${tipTxt}" data-key="${esc(c)}" class="${dim}"><rect class="hit" x="0" y="${y - 6}" width="${W}" height="${rowH}"/>`;
      s += `<text x="${lw - 8}" y="${y + h / 2 + 4}" text-anchor="end">${esc(c)}</text>`;
      series.forEach((se) => {
        const v = se.values[i]; if (!v) return;
        const x0 = x(acc), w = x(acc + v) - x0;
        s += `<rect class="mk" x="${x0 + (acc ? 1 : 0)}" y="${y}" width="${Math.max(1, w - (acc ? 1 : 0) - 1)}" height="${h}" rx="3" fill="${se.color}"/>`;
        if (w > 18) s += `<text x="${x0 + w / 2}" y="${y + h / 2 + 4}" text-anchor="middle" style="fill:#fff;font-weight:600">${v}</text>`;
        acc += v;
      });
      s += `<text class="lbl" x="${x(acc) + 6}" y="${y + h / 2 + 4}">${acc}</text></g>`;
    });
    el.innerHTML = legend(series) + s + "</svg>";
    if (opt.onClick) el.querySelectorAll("[data-key]").forEach((g) => g.addEventListener("click", () => opt.onClick(g.getAttribute("data-key"))));
  }

  // clustered columns; cats: [{key,label}], series: [{name,color,values[]}]
  function columns(el, cats, series, opt) {
    const W = cw(el), H = 260, left = 52, bottom = 30, top = 8;
    const sc = scale(0, Math.max(1, ...series.flatMap((s) => s.values))), max = sc.max;
    const y = (v) => top + (1 - v / max) * (H - top - bottom);
    const band = (W - left - 8) / cats.length, gw = band * 0.72, bw = gw / series.length;
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opt.aria)}">`;
    sc.t.forEach((t) => { s += `<line class="gl" x1="${left}" x2="${W - 8}" y1="${y(t)}" y2="${y(t)}"/><text x="${left - 8}" y="${y(t) + 4}" text-anchor="end">${opt.axis(t)}</text>`; });
    s += `<line class="base" x1="${left}" x2="${W - 8}" y1="${y(0)}" y2="${y(0)}"/>`;
    const every = Math.ceil(cats.length / (W / 70));
    cats.forEach((c, i) => {
      const gx = left + i * band + (band - gw) / 2;
      const dim = opt.selected && opt.selected !== c.key ? "dim" : "";
      const tipTxt = `<b>${esc(c.label)}</b><br>` + series.map((se) => `${esc(se.name)}: ${opt.tip(se.values[i])}`).join("<br>");
      s += `<g data-tip="${tipTxt}"${opt.onClick ? ` data-key="${esc(c.key)}"` : ""} class="${dim}"><rect class="hit" x="${left + i * band}" y="0" width="${band}" height="${H - bottom}"/>`;
      series.forEach((se, k) => {
        const v = se.values[i], yy = y(Math.max(0, v));
        s += `<path class="mk" fill="${se.color}" d="M${gx + k * bw + 1} ${y(0)} V${yy + 4} q0 -4 4 -4 H${gx + (k + 1) * bw - 5} q4 0 4 4 V${y(0)} Z"/>`;
      });
      if (i % every === 0) s += `<text x="${left + i * band + band / 2}" y="${H - 10}" text-anchor="middle">${esc(c.short || c.label)}</text>`;
      s += "</g>";
    });
    el.innerHTML = legend(series) + s + "</svg>";
    if (opt.onClick) el.querySelectorAll("[data-key]").forEach((g) => g.addEventListener("click", () => opt.onClick(g.getAttribute("data-key"))));
  }

  // line chart with crosshair; cats: [{key,label,short}], series: [{name,color,values[]}]
  function lines(el, cats, series, opt) {
    const W = cw(el), H = 250, left = 40, bottom = 30, top = 10, right = 12;
    const vals = series.flatMap((s) => s.values).filter((v) => v != null);
    const lo = Math.floor(Math.min(...vals, opt.ref) * 20) / 20, hi = Math.ceil(Math.max(...vals, opt.ref) * 20) / 20;
    const y = (v) => top + (1 - (v - lo) / (hi - lo)) * (H - top - bottom);
    const step = (W - left - right) / Math.max(1, cats.length - 1);
    const x = (i) => left + i * step;
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opt.aria)}">`;
    ticks(lo, hi, 4).forEach((t) => { s += `<line class="gl" x1="${left}" x2="${W - right}" y1="${y(t)}" y2="${y(t)}"/><text x="${left - 6}" y="${y(t) + 4}" text-anchor="end">${t.toFixed(2)}</text>`; });
    s += `<line class="ref" x1="${left}" x2="${W - right}" y1="${y(opt.ref)}" y2="${y(opt.ref)}"/>`;
    const sel = cats.findIndex((c) => c.key === opt.selected);
    if (sel >= 0) s += `<rect x="${x(sel) - step / 2}" y="${top}" width="${step}" height="${H - top - bottom}" fill="var(--hl)"/>`;
    series.forEach((se) => {
      let d = "";
      se.values.forEach((v, i) => { if (v != null) d += (d ? " L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1); });
      s += `<path d="${d}" fill="none" stroke="${se.color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
      const li = se.values.length - 1;
      s += `<circle cx="${x(li)}" cy="${y(se.values[li])}" r="4" fill="${se.color}" stroke="var(--surface)" stroke-width="2"/>`;
    });
    const every = Math.ceil(cats.length / 8);
    cats.forEach((c, i) => {
      if (i % every === 0 || i === cats.length - 1) s += `<text x="${x(i)}" y="${H - 10}" text-anchor="middle">${esc(c.short)}</text>`;
      const tipTxt = `<b>${esc(c.label)}</b><br>` + series.map((se) => `${esc(se.name)}: ${r2(se.values[i])}`).join("<br>");
      s += `<rect class="hit" data-tip="${tipTxt}" data-key="${esc(c.key)}" x="${x(i) - step / 2}" y="${top}" width="${step}" height="${H - top - bottom}"/>`;
    });
    el.innerHTML = legend(series.map((s) => ({ ...s, line: true }))) + s + "</svg>";
    if (opt.onClick) el.querySelectorAll("[data-key]").forEach((g) => g.addEventListener("click", () => opt.onClick(g.getAttribute("data-key"))));
  }

  // sortable table; cols: [{key,label,num,fmt}]
  function table(el, cols, data, sortKey, dir, foot) {
    const state = { key: sortKey, dir };
    function draw() {
      const sorted = data.slice().sort((a, b) => {
        const va = a[state.key], vb = b[state.key];
        if (va == null) return 1; if (vb == null) return -1;
        return (va < vb ? -1 : va > vb ? 1 : 0) * (state.dir === "ascending" ? 1 : -1);
      });
      let h = '<div class="tablewrap"><table><thead><tr>';
      cols.forEach((c) => { h += `<th class="${c.num ? "n" : ""}" data-k="${c.key}"${state.key === c.key ? ` aria-sort="${state.dir}"` : ""} scope="col">${esc(c.label)}</th>`; });
      h += "</tr></thead><tbody>";
      sorted.forEach((r) => { h += "<tr>" + cols.map((c) => `<td class="${c.num ? "n" : ""}">${c.html ? c.html(r[c.key], r) : esc(c.fmt ? c.fmt(r[c.key]) : r[c.key] ?? "–")}</td>`).join("") + "</tr>"; });
      h += "</tbody>";
      if (foot) h += "<tfoot><tr>" + cols.map((c) => `<td class="${c.num ? "n" : ""}">${foot[c.key] != null ? esc(foot[c.key]) : ""}</td>`).join("") + "</tr></tfoot>";
      el.innerHTML = h + `</table></div><p class="sub" style="margin:8px 0 0">${data.length} rows</p>`;
      el.querySelectorAll("th").forEach((th) => th.addEventListener("click", () => {
        const k = th.getAttribute("data-k");
        state.dir = state.key === k && state.dir === "descending" ? "ascending" : state.key === k ? "descending" : (cols.find((c) => c.key === k).num ? "descending" : "ascending");
        state.key = k; draw();
      }));
    }
    draw();
  }

  // ------------------------------------------------------------ state + rendering
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const state = { page: "overview", portfolio: "", month: "" };
  const fP = document.getElementById("f-portfolio"), fM = document.getElementById("f-month"), reset = document.getElementById("reset");
  portfolios.map((p) => p.portfolio_name).sort().forEach((n) => fP.add(new Option(n, n)));
  dates.slice().reverse().forEach((d) => fM.add(new Option(ymLabel(d.year_month), d.year_month)));

  function setFilter(k, v) { state[k] = state[k] === v ? "" : v; render(); }

  function render() {
    fP.value = state.portfolio; fM.value = state.month;
    reset.hidden = !state.portfolio && !state.month;
    document.querySelectorAll(".tab").forEach((t) => t.setAttribute("aria-selected", String(t.dataset.page === state.page)));
    document.querySelectorAll("section[data-page]").forEach((s) => (s.hidden = s.dataset.page !== state.page));
    const v = compute(state.portfolio || null, state.month || null);
    const sec = document.getElementById("page-" + state.page);
    sec.querySelector("[data-asof]").textContent = (state.portfolio || "All portfolios") + " · as of " + new Date(v.as_of + "T00:00:00").toLocaleDateString("en-US", { day: "numeric", month: "long", year: "numeric" });
    const cardsEl = sec.querySelector("[data-cards]");
    cardsEl.innerHTML = cardsEl.dataset.cards.split(",").map((k) => {
      const hint = HINT[k] ? HINT[k](v[k]) : "";
      return `<div class="card" data-measure="${esc(k)}" data-value="${v[k] ?? ""}"><div class="v">${FMT[k](v[k])}</div><div class="l">${esc(k)}</div>${hint ? `<div class="h">${esc(hint)}</div>` : ""}</div>`;
    }).join("");
    try { ({ overview, financials, schedule, risks: risksPage })[state.page](v); } catch (e) {
      console.error(e);
      sec.querySelectorAll(".panel > div[id]").forEach((el) => { if (!el.innerHTML) el.innerHTML = '<p class="sub">This visual could not be drawn. Please reload the page.</p>'; });
    }
  }

  const { s1, s2 } = { s1: () => css("--s1"), s2: () => css("--s2") };
  const monthCats = () => dates.map((d) => ({ key: d.year_month, label: ymLabel(d.year_month), short: ymLabel(d.year_month).replace(" 20", " '") }));

  function overview() {
    const maxDate = dateOf(state.month);
    const pfs = portfolios.map((p) => p.portfolio_name).filter((n) => !state.portfolio || n === state.portfolio).sort();
    const per = pfs.map((n) => ev(scope(n).ps, maxDate).rag);
    stacked(document.getElementById("c-health"), pfs, [
      { name: "Green", color: css("--good"), values: per.map((r) => r.Green) },
      { name: "Amber", color: css("--warn"), values: per.map((r) => r.Amber) },
      { name: "Red", color: css("--bad"), values: per.map((r) => r.Red) },
    ], { aria: "Project health by portfolio", selected: state.portfolio, onClick: (k) => setFilter("portfolio", k) });

    const { ps } = scope(state.portfolio);
    const trend = dates.filter((d) => d.date >= "2025-04-30").map((d) => ({ d, e: ev(ps, d.date) }));
    lines(document.getElementById("c-evtrend"), trend.map((t) => ({ key: t.d.year_month, label: ymLabel(t.d.year_month), short: ymLabel(t.d.year_month).replace(" 20", " '") })), [
      { name: "CPI (cost)", color: s1(), values: trend.map((t) => t.e.cpi) },
      { name: "SPI (schedule)", color: s2(), values: trend.map((t) => t.e.spi) },
    ], { ref: 1, aria: "CPI and SPI by month", selected: state.month, onClick: (k) => setFilter("month", k) });

    const e = ev(ps, maxDate);
    const data = ps.map((p) => {
      const s = e.last.get(p.project_key);
      const cpi = s ? div(s.earned_value, s.actual_cost) : null, spi = s ? div(s.earned_value, s.planned_value) : null;
      const eac = cpi ? p.budget_at_completion / cpi : p.budget_at_completion;
      return { id: p.project_id, name: p.project_name, program: p.program_name, pm: p.project_manager, stage: p.lifecycle_stage,
        rag: s ? s.overall_rag : null, pc: s ? s.earned_value / p.budget_at_completion : null, cpi, spi, vac: p.budget_at_completion - eac };
    });
    const ragPill = (v) => (v ? `<span class="pill"><b style="background:var(--${v === "Red" ? "bad" : v === "Amber" ? "warn" : "good"})"></b>${v}</span>` : "–");
    table(document.getElementById("t-projects"), [
      { key: "id", label: "ID" }, { key: "name", label: "Project" }, { key: "program", label: "Program" }, { key: "pm", label: "Project manager" },
      { key: "stage", label: "Stage" }, { key: "rag", label: "Health", html: ragPill }, { key: "pc", label: "% complete", num: 1, fmt: pct },
      { key: "cpi", label: "CPI", num: 1, fmt: r2 }, { key: "spi", label: "SPI", num: 1, fmt: r2 }, { key: "vac", label: "Variance at completion", num: 1, fmt: moneyFull },
    ], data, "cpi", "ascending", { id: "Total", pc: pct(div(e.ev, e.bac)), cpi: r2(e.cpi), spi: r2(e.spi), vac: moneyFull(e.bac - e.eac) });
  }

  function financials() {
    const { keys, ps } = scope(state.portfolio);
    const bud = budget.filter((b) => keys.has(b.project_key));
    const cats = monthCats().filter((c) => c.key >= "2025-04");
    const byM = (f) => cats.map((c) => sum(bud.filter((b) => b.month_end.slice(0, 7) === c.key), f));
    columns(document.getElementById("c-budget"), cats, [
      { name: "Budget", color: s1(), values: byM((b) => b.budget_amount) },
      { name: "Actual spend", color: s2(), values: byM((b) => b.actual_amount) },
    ], { aria: "Budget and actual spend by month", axis: money, tip: moneyFull, selected: state.month, onClick: (k) => setFilter("month", k) });

    const inMonth = bud.filter((b) => !state.month || b.month_end === dateOf(state.month));
    const catNames = ["Labour", "Vendor", "Software", "Other"];
    hbars(document.getElementById("c-category"), catNames.map((c) => {
      const v = sum(inMonth.filter((b) => b.cost_category === c), (b) => b.actual_amount);
      return { label: c, key: c, value: v, tip: `<b>${c}</b><br>Actual spend: ${moneyFull(v)}` };
    }).sort((a, b) => b.value - a.value), { aria: "Actual spend by cost category", color: s1(), axis: money, label: money, labelW: 90 });

    const maxDate = dateOf(state.month);
    const prgs = [...new Set(ps.map((p) => p.program_name))];
    hbars(document.getElementById("c-vac"), prgs.map((n) => {
      const e = ev(ps.filter((p) => p.program_name === n), maxDate);
      return { label: n, key: n, value: e.bac - e.eac, tip: `<b>${esc(n)}</b><br>Budget at completion: ${moneyFull(e.bac)}<br>Estimate at completion: ${moneyFull(e.eac)}<br>Variance: ${moneyFull(e.bac - e.eac)}` };
    }).sort((a, b) => a.value - b.value), { aria: "Variance at completion by program", color: s2(), axis: money, label: money, labelW: 170, rowH: 26 });
  }

  function schedule() {
    const pfs = portfolios.map((p) => p.portfolio_name).filter((n) => !state.portfolio || n === state.portfolio);
    hbars(document.getElementById("c-slip"), pfs.map((n) => {
      const { keys } = scope(n);
      const done = milestones.filter((m) => keys.has(m.project_key) && m.status === "Complete");
      const v = done.length ? sum(done, (m) => m.slip_days) / done.length : 0;
      return { label: n, key: n, value: v, tip: `<b>${esc(n)}</b><br>Average slip: ${v.toFixed(1)} days<br>${done.length} completed milestones` };
    }).sort((a, b) => b.value - a.value), { aria: "Average milestone slip by portfolio", color: s1(), axis: (t) => Math.round(t), label: (v) => v.toFixed(1) + " d", rowH: 40, selected: state.portfolio, onClick: (k) => setFilter("portfolio", k) });
    const { keys } = scope(state.portfolio);
    const data = milestones.filter((m) => keys.has(m.project_key)).map((m) => ({ project: projByKey[m.project_key].project_name, ...m }));
    table(document.getElementById("t-milestones"), [
      { key: "project", label: "Project" }, { key: "milestone_name", label: "Milestone" }, { key: "planned_date", label: "Planned" },
      { key: "forecast_date", label: "Forecast" }, { key: "slip_days", label: "Slip (days)", num: 1 }, { key: "status", label: "Status" },
    ], data, "slip_days", "descending");
  }

  function risksPage() {
    const { keys } = scope(state.portfolio);
    const open = risks.filter((r) => keys.has(r.project_key) && r.status !== "Closed");
    const cats = [...new Set(risks.map((r) => r.category))];
    hbars(document.getElementById("c-riskcat"), cats.map((c) => {
      const list = open.filter((r) => r.category === c);
      return { label: c, key: c, value: list.length, tip: `<b>${esc(c)}</b><br>Open risks: ${list.length}<br>High (score 15+): ${list.filter((r) => r.risk_score >= 15).length}` };
    }).sort((a, b) => b.value - a.value), { aria: "Open risks by category", color: s1(), axis: (t) => Math.round(t), label: String, labelW: 100, rowH: 28 });
    const ra = alloc.filter((a) => keys.has(a.project_key));
    const roles = [...new Set(alloc.map((a) => a.role))].map((r) => ({ r, p: sum(ra.filter((a) => a.role === r), (a) => a.planned_fte), a: sum(ra.filter((a) => a.role === r), (a) => a.actual_fte) })).sort((x, y) => y.p - x.p);
    columns(document.getElementById("c-fte"), roles.map((x) => ({ key: x.r, label: x.r })), [
      { name: "Planned FTE", color: s1(), values: roles.map((x) => x.p) },
      { name: "Actual FTE", color: s2(), values: roles.map((x) => x.a) },
    ], { aria: "Planned and actual FTE by role", axis: (t) => Math.round(t), tip: (v) => v.toFixed(1) });
    const data = risks.filter((r) => keys.has(r.project_key)).map((r) => ({ project: projByKey[r.project_key].project_name, ...r }));
    table(document.getElementById("t-risks"), [
      { key: "risk_id", label: "Risk ID" }, { key: "project", label: "Project" }, { key: "category", label: "Category" },
      { key: "probability", label: "Probability", num: 1 }, { key: "impact", label: "Impact", num: 1 }, { key: "risk_score", label: "Score", num: 1 },
      { key: "status", label: "Status" }, { key: "owner", label: "Owner" },
    ], data, "risk_score", "descending");
  }

  // ------------------------------------------------------------ events
  document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => { state.page = t.dataset.page; render(); }));
  fP.addEventListener("change", () => { state.portfolio = fP.value; render(); });
  fM.addEventListener("change", () => { state.month = fM.value; render(); });
  reset.addEventListener("click", () => { state.portfolio = ""; state.month = ""; render(); });
  const root = document.documentElement;
  try { const t = localStorage.getItem("eppd-theme"); if (t) root.setAttribute("data-theme", t); } catch (e) { /* storage unavailable */ }
  document.getElementById("theme").addEventListener("click", () => {
    const dark = root.getAttribute("data-theme") ? root.getAttribute("data-theme") === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.setAttribute("data-theme", dark ? "light" : "dark");
    try { localStorage.setItem("eppd-theme", root.getAttribute("data-theme")); } catch (e) { /* storage unavailable */ }
    render();
  });
  // Re-render when the content width changes (window resize, or a layout that was not ready on first paint).
  let rt, lastW = 0;
  const onWidth = (w) => { if (w && Math.abs(w - lastW) > 1) { lastW = w; clearTimeout(rt); rt = setTimeout(render, 120); } };
  const mainEl = document.querySelector("main");
  if (window.ResizeObserver && mainEl) new ResizeObserver((es) => onWidth(Math.round(es[0].contentRect.width))).observe(mainEl);
  else addEventListener("resize", () => onWidth(innerWidth));
  render();
  lastW = mainEl ? Math.round(mainEl.clientWidth) : 0;
  }

  boot(0);
})();
