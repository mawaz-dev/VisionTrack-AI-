"use strict";

const PAGE_SIZE = 25;
const $ = id => document.getElementById(id);
const percent = value => value == null ? "—" : (100 * value).toFixed(1) + "%";
const direction = value => value === "left_to_right" ? "Left → right" : "Right → left";
const eventCsv = rows => ["frame,track_id,label,direction", ...rows.map(e =>
  [e.frame, e.track_id, e.label, e.direction].map(value => {
    // Escape spreadsheet formulas and CSV metacharacters, even for unexpected labels.
    const str = String(value);
    return '"' + (/^[\s]*[=+\-@]/.test(str) ? "'" + str : str).replaceAll('"', '""') + '"';
  }).join(","))].join("\r\n") + "\r\n";

if (typeof module !== "undefined") module.exports = {percent, eventCsv};

if (typeof document !== "undefined") {
  let offset = 0, page = [], active = null, pageRequest = 0, detailRequest = 0;
  function status(message, error = false) {
    $("status").textContent = message;
    $("status").classList.toggle("error", error);
  }
  async function get(path) {
    const response = await fetch(path, {cache: "no-store", credentials: "same-origin"});
    if (!response.ok) throw new Error("Local API returned " + response.status);
    return response.json();
  }
  function el(tag, value, cls) {
    const node = document.createElement(tag);
    if (value != null) node.textContent = String(value);
    if (cls) node.className = cls;
    return node;
  }
  function tableRows(id, rows) {
    const body = $(id);
    body.replaceChildren();
    if (!rows.length) {
      const tr = el("tr"), td = el("td", "No events recorded.");
      td.colSpan = 4; tr.append(td); body.append(tr);
    }
    for (const row of rows) {
      const tr = el("tr");
      row.forEach(value => tr.append(el("td", value)));
      body.append(tr);
    }
  }
  function comparison(data) {
    const parent = $("comparison");
    parent.replaceChildren();
    for (const key of ["left_to_right", "right_to_left"]) {
      const observed = data[key], expected = data["expected_" + key];
      const row = el("div", null, "compare-row"), numbers = el("div", null, "numbers");
      numbers.append(el("span", direction(key)), el("strong", observed + " / " + expected));
      const track = el("div", null, "comparison-track"), fill = el("div", null, "comparison-fill");
      fill.style.width = (Math.max(observed, expected) > 0 ? observed / Math.max(observed, expected) * 100 : 0) + "%";
      track.append(fill);
      row.append(numbers, track, el("p", "Absolute count error: " + Math.abs(observed - expected), "error-label"));
      parent.append(row);
    }
    const evidence = $("evidence");
    evidence.replaceChildren();
    for (const [label, value] of [["Matched observations", data.metrics.tp], ["False positives", data.metrics.fp],
      ["Missed observations", data.metrics.fn], ["Tracks created", data.tracks_created]]) {
      evidence.append(el("dt", label), el("dd", value ?? "—"));
    }
  }
  function chart() {
    if (!active || $("experiment").hidden) return;
    const canvas = $("chart"), ctx = canvas.getContext("2d"), width = canvas.clientWidth, height = canvas.clientHeight;
    if (!width || !height) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    ctx.scale(dpr, dpr);
    const left = 34, right = width - 14, top = 12, bottom = height - 30;
    const rows = active.frames;
    const upper = Math.max(1, ...rows.map(r => Math.max(r.left_to_right, r.right_to_left)));
    const x = i => left + i / Math.max(1, rows.length - 1) * (right - left);
    const y = n => bottom - n / upper * (bottom - top);
    ctx.font = "11px system-ui"; ctx.lineWidth = 1; ctx.textAlign = "right"; ctx.fillStyle = "#9eafc4";
    for (let i = 0; i <= Math.min(4, upper); i++) {
      const n = Math.round(i * upper / Math.min(4, upper)), py = y(n);
      ctx.strokeStyle = "#2a3a4b"; ctx.beginPath(); ctx.moveTo(left, py); ctx.lineTo(right, py); ctx.stroke();
      ctx.fillText(String(n), left - 7, py + 4);
    }
    const marks = [...new Set([0, Math.floor((rows.length - 1) / 2), rows.length - 1])];
    ctx.textAlign = "center";
    for (const index of marks) if (rows[index]) ctx.fillText(String(rows[index].frame), x(index), bottom + 18);
    for (const [key, color, dash] of [["left_to_right", "#55dcd0", []], ["right_to_left", "#ffbc7c", [5, 4]]]) {
      ctx.strokeStyle = color; ctx.lineWidth = 2.5; ctx.setLineDash(dash); ctx.beginPath();
      rows.forEach((row, index) => {
        if (!index) ctx.moveTo(x(index), y(row[key]));
        else {ctx.lineTo(x(index), y(rows[index-1][key])); ctx.lineTo(x(index), y(row[key]));}
      });
      ctx.stroke();
    }
    ctx.setLineDash([]);
  }
  function render(data) {
    active = data;
    $("run-title").textContent = "Seed " + data.seed + " · line x=" + data.line_x;
    $("run-meta").textContent = data.frame_count + " frames · gate " + data.max_distance + " px · " + (data.model_sha256 ? "Learned RGB model" : "Fixed threshold detector");
    $("run-id").textContent = data.id.slice(0, 12);
    $("run-id").title = data.id;
    $("idf1").textContent = percent(data.metrics.idf1);
    $("mota").textContent = percent(data.metrics.mota);
    $("switches").textContent = data.metrics.id_switches ?? "—";
    $("crossings").textContent = data.left_to_right + data.right_to_left;
    comparison(data);
    tableRows("events", data.events.map(e => [e.frame, e.track_id, e.label, direction(e.direction)]));
    tableRows("frames", data.frames.map(r => [r.frame, r.visible_tracks, r.left_to_right, r.right_to_left]));
    $("experiment").hidden = false;
    chart();
  }
  async function selectRun(id) {
    const request = ++detailRequest;
    active = null; $("experiment").hidden = true; status("Loading selected run…");
    try {
      const data = await get("/api/runs/" + encodeURIComponent(id));
      if (request !== detailRequest) return;
      render(data);
      status("Experiment loaded.");
    } catch (error) {
      if (request === detailRequest) status(error.message, true);
    }
  }
  async function loadPage(start = 0, keep = null) {
    const request = ++pageRequest; ++detailRequest;
    active = null; $("experiment").hidden = true; $("run").disabled = true;
    $("prev").disabled = $("next").disabled = true;
    status("Loading recorded runs…");
    try {
      const response = await get("/api/runs?limit=" + (PAGE_SIZE + 1) + "&offset=" + start);
      if (request !== pageRequest) return;
      offset = start; page = response.runs.slice(0, PAGE_SIZE);
      $("run").replaceChildren();
      $("prev").disabled = offset === 0;
      $("next").disabled = response.runs.length <= PAGE_SIZE;
      $("page-status").textContent = page.length ? "Runs " + (offset + 1) + "–" + (offset + page.length) : "No runs on this page";
      for (const run of page) {
        const option = el("option", "Seed " + run.seed + " · " + run.frame_count + " frames · gate " + run.max_distance + " px · " + run.id.slice(0, 8));
        option.value = run.id; $("run").append(option);
      }
      if (!page.length) {
        $("run").append(el("option", "No runs available"));
        status("Record an experiment using the record-run command, then refresh.");
        return;
      }
      $("run").disabled = false;
      if (page.some(r => r.id === keep)) $("run").value = keep;
      await selectRun($("run").value);
    } catch (error) {
      if (request === pageRequest) status(error.message + ". Refresh to retry.", true);
    }
  }
  $("run").addEventListener("change", () => selectRun($("run").value));
  $("prev").addEventListener("click", () => loadPage(Math.max(0, offset-PAGE_SIZE)));
  $("next").addEventListener("click", () => loadPage(offset+PAGE_SIZE));
  $("refresh").addEventListener("click", () => loadPage(0, active?.id));
  $("export").addEventListener("click", () => {
    if (!active) return;
    const url = URL.createObjectURL(new Blob([eventCsv(active.events)], {type:"text/csv;charset=utf-8"}));
    const link = el("a"); link.href = url; link.download = "visiontrack-" + active.id.slice(0,12) + "-events.csv";
    document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  new ResizeObserver(chart).observe($("chart"));
  loadPage();
}
