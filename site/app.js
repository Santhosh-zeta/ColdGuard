// ColdGuard hosted web app. Plain ES modules, no build step.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// One-sentence plain-language explanations for the three result terms.
const TOOLTIPS = {
  chance: "How likely the vaccine still meets the minimum potency, based on the temperature log.",
  mkt: "MKT is one temperature that sums up the warming effect of the whole log.",
  interval: "The range where the true potency is likely to fall in 9 out of 10 similar cases.",
};
const tip = (key, label) =>
  `<span class="term">${esc(label)}<button class="tip" type="button" data-tip="${key}" aria-label="Explain ${esc(label)}" aria-expanded="false" aria-controls="tip-${key}">?</button><span class="tip-box" id="tip-${key}" role="tooltip" hidden>${esc(TOOLTIPS[key])}</span></span>`;

const SAMPLES = [
  ["demo_dpt_power_outage.csv", "DPT · 9-hour power outage", "DPT"],
  ["normal_cold_storage.csv", "Normal 2–8 °C storage", "MMR"],
  ["brief_excursion_15c.csv", "Brief excursion to 15 °C", "OPV"],
  ["extended_excursion_25c.csv", "Extended excursion to 25 °C", "OPV"],
  ["freeze_event.csv", "Freeze event", "HepB"],
  ["near_freeze.csv", "Near-freeze", "PCV"],
  ["transport_scenario.csv", "Transport by carrier", "BCG"],
  ["outreach_scenario.csv", "Outreach session", "MMR"],
  ["multiple_excursions.csv", "Several excursions", "Rotavirus"],
  ["logging_gap.csv", "Logger gap", "IPV"],
  ["worst_case.csv", "Worst case", "OPV"],
  ["je_normal_storage.csv", "JE · normal storage", "JE"],
  ["mena_normal_storage.csv", "MenA · normal storage", "MenA"],
  ["typhoid_normal_storage.csv", "Typhoid · normal storage", "Typhoid"],
  ["yf_normal_storage.csv", "Yellow fever · normal storage", "YF"],
];
const DECISION = {
  USE: { icon: '<path d="M5 12.5 10 17l9-10"/>', text: "Safe to use. Potency is very likely above the minimum." },
  INVESTIGATE: { icon: '<path d="M12 6v7"/><path d="M12 17.5v.5"/>', text: "Hold the vials and contact your cold-chain officer." },
  DISCARD: { icon: '<path d="M6 6l12 12M18 6 6 18"/>', text: "Do not administer. Potency is likely below the minimum." },
};
const NEXT = {
  USE: ["Keep the vials in 2–8 °C storage and use them as planned.", "Record this check in your cold-chain register with the audit hash below.", "Check the Vaccine Vial Monitor (VVM) too, if the vial has one."],
  INVESTIGATE: ["Keep the vials apart, labelled \"do not use\", in 2–8 °C storage.", "Share this result with your district cold-chain officer before use.", "Check the VVM and any shake test your programme requires."],
  DISCARD: ["Do not administer these vials.", "Follow your programme's procedure for discarding and reporting.", "Report the excursion so the cause (power, equipment, transport) can be fixed."],
};

let csvText = "";
let vaccines = [];
let lastResult = null;
let sb = null; // Supabase client, only when configured
let user = null;

// ---------- setup ----------
async function init() {
  const [vRes, cRes] = await Promise.all([fetch("/api/vaccines"), fetch("/api/config")]);
  vaccines = (await vRes.json()).vaccines;
  const cfg = await cRes.json();
  $("ver").textContent = "v" + cfg.version;
  $("vaccine").innerHTML = vaccines.map((v) => `<option value="${esc(v.key)}">${esc(v.name)}</option>`).join("");
  $("chips").innerHTML = SAMPLES.slice(0, 6).map(([f, l]) =>
    `<button type="button" class="chip" data-f="${esc(f)}" aria-pressed="false">${esc(l)}</button>`).join("");
  showVaccineInfo();
  if (cfg.supabase) await initSupabase(cfg.supabase);
}

function showVaccineInfo() {
  const v = vaccines.find((x) => x.key === $("vaccine").value);
  if (!v) return;
  $("vaccineInfo").textContent = `Minimum acceptable potency ${v.min_potency_pct}%. ${v.freeze_sensitive ? "Freezing damages this vaccine." : "Not damaged by freezing."}`;
}

// ---------- input ----------
async function loadFile(file) {
  if (file.size > 1_000_000) return showError("That file is larger than 1 MB. Split the log or use the CLI.");
  csvText = await file.text();
  $("dropText").innerHTML = `<b>${esc(file.name)}</b> · ${csvText.trim().split(/\r?\n/).length - 1} readings`;
  $("drop").classList.add("has");
  setChip(null);
  hideError();
}

async function loadSample(name) {
  if (!name) return;
  setChip(name);
  const res = await fetch(`/samples/${encodeURIComponent(name)}`);
  csvText = await res.text();
  const s = SAMPLES.find((x) => x[0] === name);
  if (s) { $("vaccine").value = s[2]; showVaccineInfo(); }
  $("dropText").innerHTML = `Example: <b>${esc(s ? s[1] : name)}</b>`;
  $("drop").classList.add("has");
  hideError();
}

function setChip(name) {
  document.querySelectorAll("#chips .chip").forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.f === name)));
}

function showError(msg) { $("error").textContent = msg; $("error").hidden = false; }
function hideError() { $("error").hidden = true; }

// ---------- analysis ----------
async function analyse(ev) {
  ev.preventDefault();
  if (!csvText) return showError("Choose a temperature log or a sample first.");
  hideError();
  $("go").disabled = true; $("go").querySelector(".label").textContent = "Checking…";
  try {
    const res = await fetch("/api/analyse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ vaccine: $("vaccine").value, csv_data: csvText, tz: $("tz").value }),
    });
    const body = await res.json();
    if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "The log could not be read. Check the columns and try again.");
    lastResult = body;
    renderResult(body);
  } catch (e) {
    showError(e.message);
  } finally {
    $("go").disabled = false; $("go").querySelector(".label").textContent = "Check potency";
  }
}

function pct(x) { return `${Number(x).toFixed(1)}%`; }

function gauge(value, min, decision) {
  // Half-circle gauge from 0 to 100% potency, with a tick at the vaccine's minimum.
  const R = 44, cx = 56, cy = 54;
  const pt = (p) => { const a = Math.PI * (1 - Math.max(0, Math.min(100, p)) / 100); return [cx + R * Math.cos(a), cy - R * Math.sin(a)]; };
  const [ex, ey] = pt(value);
  const [t1x, t1y] = pt(min), a = Math.PI * (1 - min / 100);
  const color = { USE: "var(--use)", INVESTIGATE: "var(--inv)", DISCARD: "var(--dis)" }[decision];
  return `<svg class="gauge" viewBox="0 0 112 64" aria-hidden="true">
    <path class="track" d="M${cx - R},${cy} A${R},${R} 0 0 1 ${cx + R},${cy}"/>
    <path class="fill" stroke="${color}" d="M${cx - R},${cy} A${R},${R} 0 0 1 ${ex.toFixed(2)},${ey.toFixed(2)}"/>
    <line class="tick" x1="${(t1x - 8 * Math.cos(a)).toFixed(2)}" y1="${(t1y + 8 * Math.sin(a)).toFixed(2)}" x2="${(t1x + 8 * Math.cos(a)).toFixed(2)}" y2="${(t1y - 8 * Math.sin(a)).toFixed(2)}"/>
    <text x="${cx}" y="${cy - 4}">${Number(value).toFixed(1)}%</text></svg>`;
}

function renderResult(r) {
  const d = r.decision_output;
  const meta = DECISION[d.decision];
  const [lo, hi] = d.ci_90;
  const hours = (r.log_end - r.log_start) / 3600;
  const warns = [
    ...(r.freeze_events.length ? [`Freezing detected (${r.freeze_events.length} event${r.freeze_events.length > 1 ? "s" : ""}).`] : []),
    ...(r.logging_gaps.length ? [`${r.logging_gaps.length} gap(s) in logging. The time without readings adds uncertainty.`] : []),
    ...r.data_quality_warnings,
  ];
  // Range bar runs from a little below the lowest number shown to 100%.
  const floor = Math.max(0, Math.floor(Math.min(lo, r.min_potency_pct) / 10) * 10 - 10);
  const at = (x) => `${Math.max(0, Math.min(100, ((x - floor) / (100 - floor)) * 100)).toFixed(2)}%`;
  $("empty").hidden = true;
  $("result").innerHTML = `
    <div class="verdict v-${d.decision}">
      <div class="badge" aria-hidden="true"><svg viewBox="0 0 24 24">${meta.icon}</svg></div>
      <div>
        <p class="word">${d.decision}</p>
        <p class="meaning">${meta.text}</p>
        <p class="vax">${esc(r.vaccine_name)} · minimum potency ${r.min_potency_pct}%</p>
      </div>
      ${gauge(d.estimated_potency_pct, r.min_potency_pct, d.decision)}
    </div>
    <div class="stats">
      <div><b>${pct(d.estimated_potency_pct)}</b><span>Estimated potency</span></div>
      <div><b>${d.confidence >= 0.9995 ? "&gt;99.9%" : d.confidence <= 0.0005 ? "&lt;0.1%" : pct(100 * d.confidence)}</b><span>${tip("chance", "Chance it meets the minimum")}</span></div>
      <div><b>${Number(r.mkt_C).toFixed(1)} °C</b><span>${tip("mkt", "Mean kinetic temperature (MKT)")}</span></div>
      <div><b>${hours.toFixed(1)} h</b><span>Logged, ${r.n_readings} readings</span></div>
    </div>
    ${warns.map((w) => `<p class="warn">${esc(w)}</p>`).join("")}
    <div class="block">
      <h4>${tip("interval", "Potency, with a 90% interval")}</h4>
      <div class="range" role="img" aria-label="Estimated potency ${pct(d.estimated_potency_pct)}, 90% interval ${pct(lo)} to ${pct(hi)}, minimum ${r.min_potency_pct}%">
        <div class="ci" style="left:${at(lo)};width:calc(${at(hi)} - ${at(lo)})"></div>
        <div class="th" style="left:${at(r.min_potency_pct)}"></div>
        <div class="pt" style="left:${at(d.estimated_potency_pct)}"></div>
        <span class="lbl start" style="left:0">${floor}%</span>
        <span class="lbl" style="left:${at(r.min_potency_pct)}">minimum ${r.min_potency_pct}%</span>
        <span class="lbl end" style="left:100%">100%</span>
      </div>
      <p class="hint">Most likely ${pct(d.estimated_potency_pct)}. Nine times in ten, the true value lies between ${pct(lo)} and ${pct(hi)}.</p>
    </div>
    ${chartSvg(csvText)}
    <div class="block">
      <h4>What to do next</h4>
      <ul class="next">${NEXT[d.decision].map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    </div>
    <details>
      <summary>Why this decision</summary>
      <p class="explain">${esc(d.explanation)}</p>
      ${segTable(r.segment_attribution)}
      <p class="meta">Audit hash <code>${esc(d.audit_hash.slice(0, 16))}…</code> · seed ${esc(r.seed_str ?? r.seed)} · engine ${esc(r.engine_version ?? "")}</p>
    </details>
    <div class="actions">
      <button class="btn btn-quiet" type="button" id="dl">Download result (JSON)</button>
      ${sb ? `<button class="btn btn-quiet" type="button" id="save">${user ? "Save to my history" : "Sign in to save"}</button>` : ""}
    </div>`;
  $("result").hidden = false;
  if (window.matchMedia("(max-width: 960px)").matches) $("out").scrollIntoView({ behavior: "smooth", block: "start" });
  $("dl").onclick = () => download(r);
  if ($("save")) $("save").onclick = () => (user ? saveResult() : openSignin());
}

function segTable(segs) {
  if (!Array.isArray(segs) || !segs.length) return "";
  const top = [...segs].sort((x, y) => y.degradation_fraction - x.degradation_fraction).slice(0, 5);
  const when = (t) => new Date(t * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  const rows = top.map((g) => `<tr><td>${when(g.start_ts)}</td><td>${g.duration_hours.toFixed(1)} h</td>
    <td>${g.mean_temp_C.toFixed(1)} °C</td><td>${(100 * g.degradation_fraction).toFixed(1)}%</td></tr>`).join("");
  return `<h4 class="block">Where the potency was lost</h4>
    <table class="seg"><thead><tr><th>Started</th><th>Length</th><th>Mean temp</th><th>Share of loss</th></tr></thead>
    <tbody>${rows}</tbody></table>`;
}

function chartSvg(text) {
  const rows = text.trim().split(/\r?\n/).slice(1).map((l) => l.split(/[,;\t]/));
  const pts = rows.map((c) => [Date.parse(c[0].replace(" ", "T")), parseFloat(c[1])]).filter(([t, v]) => !isNaN(t) && !isNaN(v));
  if (pts.length < 2) return "";
  const W = 720, H = 200, P = 34;
  const t0 = pts[0][0], t1 = pts[pts.length - 1][0];
  const vs = pts.map((p) => p[1]);
  const lo = Math.min(0, ...vs) - 1, hi = Math.max(10, ...vs) + 1;
  const x = (t) => P + ((t - t0) / (t1 - t0 || 1)) * (W - P - 8);
  const y = (v) => 8 + (1 - (v - lo) / (hi - lo)) * (H - 8 - 24);
  const line = pts.map(([t, v], i) => `${i ? "L" : "M"}${x(t).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const out = pts.filter(([, v]) => v > 8 || v < 2).map(([t, v]) => `<circle cx="${x(t).toFixed(1)}" cy="${y(v).toFixed(1)}" r="2.6" fill="#b42318"/>`).join("");
  const ticks = [lo, 2, 8, hi].map((v) => Math.round(v)).filter((v, i, a) => a.indexOf(v) === i);
  const grid = ticks.map((v) => `<line x1="${P}" x2="${W - 8}" y1="${y(v)}" y2="${y(v)}" stroke="#eef1f7"/>`).join("");
  return `<div class="block"><h4>Temperature over the log</h4>
    <svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Temperature over time">
    ${grid}<rect x="${P}" y="${y(8)}" width="${W - P - 8}" height="${y(2) - y(8)}" fill="#e9f7ee"/>
    ${ticks.map((v) => `<text x="${P - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" fill="#5b6478">${v}°</text>`).join("")}
    <path d="${line}" fill="none" stroke="#0e5fd8" stroke-width="2" stroke-linejoin="round"/>${out}</svg>
    <div class="legend"><span><i style="background:#e9f7ee;border:1px solid #b7e4c7"></i>Safe range 2–8 °C</span><span><i style="background:#0e5fd8"></i>Logged temperature</span><span><i style="background:#b42318;border-radius:50%"></i>Outside the range</span></div></div>`;
}

function download(r) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(r, null, 2)], { type: "application/json" }));
  a.download = `coldguard-${r.vaccine}-${r.decision_output.decision}.json`;
  a.click();
}

// ---------- optional sign-in and history (Supabase, schema "coldguard") ----------
async function initSupabase(cfg) {
  try {
    const { createClient } = await import("https://esm.sh/@supabase/supabase-js@2");
    sb = createClient(cfg.url, cfg.publishableKey, { db: { schema: cfg.schema }, auth: { flowType: "pkce", detectSessionInUrl: true } });
  } catch { sb = null; return; }
  $("authBtn").hidden = false;
  sb.auth.onAuthStateChange((_e, session) => { user = session?.user ?? null; onAuth(); });
  const { data } = await sb.auth.getSession();
  user = data.session?.user ?? null;
  if (location.pathname.startsWith("/auth/callback")) history.replaceState(null, "", "/");
  onAuth();
}

async function onAuth() {
  $("authBtn").textContent = user ? "Sign out" : "Sign in";
  if (lastResult) renderResult(lastResult);
  if (!user) { $("history").hidden = true; return; }
  await sb.rpc("ensure_profile");
  loadHistory();
}

function openSignin() { $("signinMsg").textContent = ""; $("signin").showModal(); }

async function sendLink(ev) {
  ev.preventDefault();
  const email = $("email").value.trim();
  if (!email) return;
  $("signinSend").disabled = true;
  const { error } = await sb.auth.signInWithOtp({
    email,
    options: { emailRedirectTo: `${location.origin}/auth/callback`, data: { app: "coldguard" } },
  });
  $("signinSend").disabled = false;
  $("signinMsg").textContent = error ? `Could not send the link: ${error.message}` : "Check your email for the sign-in link.";
}

async function saveResult() {
  const r = lastResult, d = r.decision_output;
  const row = {
    client_id: crypto.randomUUID(), source: "web", vaccine: r.vaccine, decision: d.decision,
    potency_pct: +d.estimated_potency_pct.toFixed(2), ci90_low_pct: +d.ci_90[0].toFixed(2), ci90_high_pct: +d.ci_90[1].toFixed(2),
    prob_above_threshold: +d.confidence.toFixed(4), mkt_c: +r.mkt_C.toFixed(2), n_readings: r.n_readings,
    log_start: new Date(r.log_start * 1000).toISOString(), log_end: new Date(r.log_end * 1000).toISOString(),
    seed: r.seed_str, audit_hash: d.audit_hash, engine_version: r.engine_version,
  };
  const { error } = await sb.from("analyses").insert(row);
  $("save").textContent = error ? "Could not save" : "Saved";
  $("save").disabled = !error;
  if (!error) loadHistory();
}

async function loadHistory() {
  const { data, error } = await sb.from("analyses")
    .select("id,vaccine,decision,potency_pct,analysed_at").order("analysed_at", { ascending: false }).limit(20);
  if (error) return;
  $("history").hidden = false;
  $("historyList").innerHTML = data.length
    ? data.map((a) => `<li><span>${esc(a.vaccine)} · ${new Date(a.analysed_at).toLocaleString()}</span>
        <span><span class="pill p-${esc(a.decision)}">${esc(a.decision)}</span> ${pct(a.potency_pct)}</span></li>`).join("")
    : `<li class="hint">No saved checks yet.</li>`;
}

// Tooltips: native buttons work by tap and by keyboard (Enter/Space).
function closeTooltips() {
  document.querySelectorAll(".tip[aria-expanded='true']").forEach((btn) => {
    btn.setAttribute("aria-expanded", "false");
    const box = $(btn.getAttribute("aria-controls"));
    if (box) box.hidden = true;
  });
}
$("result").addEventListener("click", (e) => {
  const btn = e.target.closest("button.tip");
  if (!btn) {
    if (!e.target.closest(".term")) closeTooltips();
    return;
  }
  const open = btn.getAttribute("aria-expanded") !== "true";
  closeTooltips();
  btn.setAttribute("aria-expanded", String(open));
  const box = $(btn.getAttribute("aria-controls"));
  if (box) box.hidden = !open;
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeTooltips(); });

// ---------- events ----------
$("file").addEventListener("change", (e) => e.target.files[0] && loadFile(e.target.files[0]));
const drop = $("drop");
["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((t) => drop.addEventListener(t, () => drop.classList.remove("over")));
drop.addEventListener("drop", (e) => { e.preventDefault(); e.dataTransfer.files[0] && loadFile(e.dataTransfer.files[0]); });
$("chips").addEventListener("click", (e) => { const c = e.target.closest(".chip"); if (c) loadSample(c.dataset.f); });
$("vaccine").addEventListener("change", showVaccineInfo);
$("form").addEventListener("submit", analyse);
$("authBtn").addEventListener("click", () => (user ? sb.auth.signOut() : openSignin()));
$("signinForm").addEventListener("submit", sendLink);
$("signinCancel").addEventListener("click", () => $("signin").close());
init().catch(() => showError("ColdGuard could not load. Please refresh the page."));
