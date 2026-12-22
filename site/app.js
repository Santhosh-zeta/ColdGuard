// ColdGuard hosted web app. Plain ES modules, no build step.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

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
  USE: { icon: "✓", text: "Safe to use" },
  INVESTIGATE: { icon: "!", text: "Hold and contact your cold-chain officer" },
  DISCARD: { icon: "✕", text: "Do not administer" },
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
  $("sample").insertAdjacentHTML("beforeend", SAMPLES.map(([f, l]) => `<option value="${f}">${esc(l)}</option>`).join(""));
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
  $("dropText").textContent = `${file.name} · ${csvText.trim().split(/\r?\n/).length - 1} readings`;
  $("sample").value = "";
  hideError();
}

async function loadSample(name) {
  if (!name) return;
  const res = await fetch(`/samples/${encodeURIComponent(name)}`);
  csvText = await res.text();
  const s = SAMPLES.find((x) => x[0] === name);
  if (s) { $("vaccine").value = s[2]; showVaccineInfo(); }
  $("dropText").textContent = `Sample: ${s ? s[1] : name}`;
  hideError();
}

function showError(msg) { $("error").textContent = msg; $("error").hidden = false; }
function hideError() { $("error").hidden = true; }

// ---------- analysis ----------
async function analyse(ev) {
  ev.preventDefault();
  if (!csvText) return showError("Choose a temperature log or a sample first.");
  hideError();
  $("go").disabled = true; $("go").querySelector(".label").textContent = "Analysing…";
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
    $("go").disabled = false; $("go").querySelector(".label").textContent = "Analyse";
  }
}

function pct(x) { return `${Number(x).toFixed(1)}%`; }

function renderResult(r) {
  const d = r.decision_output;
  const meta = DECISION[d.decision];
  const [lo, hi] = d.ci_90;
  const hours = (r.log_end - r.log_start) / 3600;
  const warns = [
    ...r.freeze_events.map(() => "Freeze event detected in the log."),
    ...(r.logging_gaps.length ? [`${r.logging_gaps.length} gap(s) in logging. Unmonitored time is uncertain.`] : []),
    ...r.data_quality_warnings,
  ];
  const at = (x) => `${Math.max(0, Math.min(100, x))}%`;
  $("result").innerHTML = `
    <div class="decision d-${d.decision}">
      <div class="icon" aria-hidden="true">${meta.icon}</div>
      <div><h3>${d.decision}</h3><p>${meta.text} · ${esc(r.vaccine_name)}</p></div>
    </div>
    <div class="tiles">
      <div class="tile"><b>${pct(d.estimated_potency_pct)}</b><span>Estimated potency</span></div>
      <div class="tile"><b>${pct(lo)}–${pct(hi)}</b><span>90% credible interval</span></div>
      <div class="tile"><b>${pct(100 * d.confidence)}</b><span>Chance potency ≥ ${r.min_potency_pct}%</span></div>
      <div class="tile"><b>${Number(r.mkt_C).toFixed(1)} °C</b><span>Mean kinetic temperature</span></div>
    </div>
    <div class="bar" role="img" aria-label="Potency ${pct(d.estimated_potency_pct)}, interval ${pct(lo)} to ${pct(hi)}, minimum ${r.min_potency_pct}%">
      <div class="ci" style="left:${at(lo)};width:${Math.max(1, hi - lo)}%"></div>
      <div class="pt" style="left:${at(d.estimated_potency_pct)}"></div>
      <div class="th" style="left:${at(r.min_potency_pct)}"></div>
      <span class="lbl" style="left:${at(r.min_potency_pct)}">min ${r.min_potency_pct}%</span>
    </div>
    ${chartSvg(csvText)}
    <p class="muted">${r.n_readings} readings over ${hours.toFixed(1)} hours. Shaded band: 2–8 °C.</p>
    ${warns.map((w) => `<p class="warn">${esc(w)}</p>`).join("")}
    <p>${esc(d.explanation)}</p>
    <div class="next"><h4>What to do next</h4><ul>${NEXT[d.decision].map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      <p class="muted">This is decision support, not a replacement for your programme's SOPs.</p></div>
    ${segTable(r.segment_attribution)}
    <p class="muted">Audit hash <code>${esc(d.audit_hash.slice(0, 16))}…</code> · seed ${esc(r.seed_str ?? r.seed)}</p>
    <div class="actions">
      <button class="ghost" type="button" id="dl">Download result (JSON)</button>
      ${sb ? `<button class="ghost" type="button" id="save">${user ? "Save to my history" : "Sign in to save"}</button>` : ""}
    </div>`;
  $("result").hidden = false;
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
  $("dl").onclick = () => download(r);
  if ($("save")) $("save").onclick = () => (user ? saveResult() : openSignin());
}

function segTable(segs) {
  if (!Array.isArray(segs) || !segs.length) return "";
  const top = [...segs].sort((x, y) => y.degradation_fraction - x.degradation_fraction).slice(0, 5);
  const when = (t) => new Date(t * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  const rows = top.map((g) => `<tr><td>${when(g.start_ts)}</td><td>${g.duration_hours.toFixed(1)} h</td>
    <td>${g.mean_temp_C.toFixed(1)} °C</td><td>${(100 * g.degradation_fraction).toFixed(1)}%</td></tr>`).join("");
  return `<details class="more"><summary>Which parts of the log cost the most potency</summary>
    <table class="seg"><thead><tr><th>Started</th><th>Length</th><th>Mean temp</th><th>Share of loss</th></tr></thead>
    <tbody>${rows}</tbody></table></details>`;
}

function chartSvg(text) {
  const rows = text.trim().split(/\r?\n/).slice(1).map((l) => l.split(/[,;\t]/));
  const pts = rows.map((c) => [Date.parse(c[0].replace(" ", "T")), parseFloat(c[1])]).filter(([t, v]) => !isNaN(t) && !isNaN(v));
  if (pts.length < 2) return "";
  const W = 760, H = 200, P = 34;
  const t0 = pts[0][0], t1 = pts[pts.length - 1][0];
  const vs = pts.map((p) => p[1]);
  const lo = Math.min(0, ...vs) - 1, hi = Math.max(10, ...vs) + 1;
  const x = (t) => P + ((t - t0) / (t1 - t0 || 1)) * (W - P - 8);
  const y = (v) => 8 + (1 - (v - lo) / (hi - lo)) * (H - 8 - 24);
  const line = pts.map(([t, v], i) => `${i ? "L" : "M"}${x(t).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const out = pts.filter(([, v]) => v > 8 || v < 2).map(([t, v]) => `<circle cx="${x(t).toFixed(1)}" cy="${y(v).toFixed(1)}" r="2.6" fill="#b91c1c"/>`).join("");
  const ticks = [lo, 2, 8, hi].map((v) => Math.round(v)).filter((v, i, a) => a.indexOf(v) === i);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Temperature over time">
    <rect x="${P}" y="${y(8)}" width="${W - P - 8}" height="${y(2) - y(8)}" fill="#dcfce7"/>
    ${ticks.map((v) => `<text x="${P - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" fill="#64748b">${v}°</text>`).join("")}
    <path d="${line}" fill="none" stroke="#0b6bcb" stroke-width="1.8"/>${out}</svg>`;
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
        <span><span class="pill d-${esc(a.decision)}">${esc(a.decision)}</span> ${pct(a.potency_pct)}</span></li>`).join("")
    : `<li class="muted">No saved analyses yet.</li>`;
}

// ---------- events ----------
$("file").addEventListener("change", (e) => e.target.files[0] && loadFile(e.target.files[0]));
const drop = $("drop");
["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((t) => drop.addEventListener(t, () => drop.classList.remove("over")));
drop.addEventListener("drop", (e) => { e.preventDefault(); e.dataTransfer.files[0] && loadFile(e.dataTransfer.files[0]); });
$("sample").addEventListener("change", (e) => loadSample(e.target.value));
$("vaccine").addEventListener("change", showVaccineInfo);
$("form").addEventListener("submit", analyse);
$("authBtn").addEventListener("click", () => (user ? sb.auth.signOut() : openSignin()));
$("signinForm").addEventListener("submit", sendLink);
$("signinCancel").addEventListener("click", () => $("signin").close());
init().catch(() => showError("ColdGuard could not load. Please refresh the page."));
