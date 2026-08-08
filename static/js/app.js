/* Outreach Cockpit — vanilla SPA. No build step, no external deps. */
"use strict";

// ---------- tiny helpers ----------
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const view = $("#view");

const esc = (s) => (s == null ? "" : String(s)).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function toast(msg, kind = "ok") {
  const t = document.createElement("div");
  t.className = `toast ${kind}`;
  t.textContent = msg;
  $("#toasts").appendChild(t);
  setTimeout(() => t.remove(), 3400);
}

const money = (n) => {
  if (n == null || n === "") return "—";
  const v = Number(n);
  if (!isFinite(v)) return "—";
  if (v >= 1e9) return "$" + (v / 1e9).toFixed(1) + "B";
  if (v >= 1e6) return "$" + (v / 1e6).toFixed(1) + "M";
  if (v >= 1e3) return "$" + Math.round(v / 1e3) + "K";
  return "$" + v;
};
const fmtDate = (s) => (s ? String(s).slice(0, 10) : "—");
const first = (name) => (name ? String(name).trim().split(/\s+/)[0] : "");

async function copy(text, label = "Copied") {
  try { await navigator.clipboard.writeText(text); toast(label); }
  catch { toast("Copy failed — select and copy manually", "err"); }
}

// Gmail web-compose URL: opens a prefilled compose window (auto-saves as a draft).
// `acct` is the logged-in account index in login order (0 = first). No OAuth needed.
function gmailUrl(acct, { to = "", subject = "", body = "" }) {
  const q = ["view=cm", "fs=1", "tf=1"];
  if (to) q.push("to=" + encodeURIComponent(to));
  if (subject) q.push("su=" + encodeURIComponent(subject));
  if (body) q.push("body=" + encodeURIComponent(body));
  return `https://mail.google.com/mail/u/${acct || 0}/?` + q.join("&");
}
function openGmail(acct, parts) {
  const w = window.open(gmailUrl(acct, parts), "_blank");
  if (!w) toast("Allow pop-ups for this site to open Gmail", "err");
}

// ---------- state ----------
const state = {
  meta: { counts: {}, stages: [], sectors: [], tiers: [], statuses: [], settings: {} },
  view: "compose",
  compose: null,
};

// ---------- boot ----------
async function boot() {
  await refreshMeta();
  $$(".nav-item").forEach((b) => b.addEventListener("click", () => go(b.dataset.view)));
  go("apm");
}

async function refreshMeta() {
  try {
    state.meta = await api("/api/meta");
  } catch (e) { /* keep defaults */ }
  const c = state.meta.counts || {};
  $$("[data-count]").forEach((el) => (el.textContent = c[el.dataset.count] != null ? c[el.dataset.count] : ""));
  const status = await api("/api/status").catch(() => ({}));
  const pill = $("#modePill");
  if (status.mock_mode) { pill.className = "mode-pill mock"; pill.textContent = "MOCK MODE"; pill.title = "Canned responses — no API credits used. Set MOCK_MODE=0 in .env for live."; }
  else { pill.className = "mode-pill live"; pill.textContent = "LIVE · " + (status.model || ""); pill.title = "Live API calls."; }
}

const VIEWS = {
  apm: { eyebrow: "product cos · APM", title: "APM Targets", render: () => renderTargets("apm") },
  founders: { eyebrow: "seed / series A", title: "Founder's Office Targets", render: () => renderTargets("founders_office") },
  compose: { eyebrow: "generate", title: "Compose", render: renderCompose },
  settings: { eyebrow: "config", title: "Settings", render: renderSettings },
};

function go(name) {
  state.view = name;
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  const v = VIEWS[name];
  $("#viewEyebrow").textContent = v.eyebrow;
  $("#viewTitle").textContent = v.title;
  $("#topbarActions").innerHTML = "";
  view.innerHTML = `<div class="loading">loading…</div>`;
  v.render();
}

// =====================================================================
// COMPOSE
// =====================================================================
function newCompose(seed = {}) {
  return {
    mode: seed.mode || "linkedin",
    channel: "email",
    length: "short",
    angle: seed.angle || "apm",
    profile: seed.profile || null,
    funding: seed.funding || null,
    contact_id: seed.contact_id || null,
    result: null,
    selectedSubject: 0,
    v: {
      url: seed.url || "",
      company: seed.company || "",
      person_name: seed.person_name || "",
      role_title: seed.role_title || "",
      jd_text: "",
      notes: "",
      my_target_role: seed.my_target_role || state.meta.settings.default_target_role || "APM / Product Intern",
    },
  };
}

function seedComposeAndGo(seed) { state.compose = newCompose(seed); go("compose"); }

function renderCompose() {
  if (!state.compose) state.compose = newCompose();
  const c = state.compose;

  view.innerHTML = `
    <div class="compose">
      <div class="card">
        <div class="panel-head"><h2>Target</h2></div>
        <div class="panel-body" id="composeLeft"></div>
      </div>
      <div class="card" id="composeOut"></div>
    </div>`;
  renderComposeLeft();
  renderComposeOut();
}

function bindInputs() {
  const c = state.compose;
  $$("#composeLeft [data-v]").forEach((el) => {
    el.addEventListener("input", () => (c.v[el.dataset.v] = el.value));
  });
}

function renderComposeLeft() {
  const c = state.compose, v = c.v;
  const modes = [["linkedin", "LinkedIn URL"], ["company", "Company + role"], ["jd", "Paste JD / post"]];
  let fields = "";

  if (c.mode === "linkedin") {
    fields = `
      <div class="field"><label>LinkedIn profile URL</label>
        <div style="display:flex; gap:8px">
          <input type="text" data-v="url" class="grow" placeholder="https://www.linkedin.com/in/…" value="${esc(v.url)}">
          <button class="btn" id="fetchLi">Fetch</button>
        </div></div>
      <div id="profBox"></div>
      <div class="two">
        <div class="field"><label>Person name</label><input type="text" data-v="person_name" value="${esc(v.person_name)}" placeholder="e.g. Aditi Rao"></div>
        <div class="field"><label>Their role</label><input type="text" data-v="role_title" value="${esc(v.role_title)}" placeholder="Founder / Head of Product"></div>
      </div>
      <div class="field"><label>Company</label><input type="text" data-v="company" value="${esc(v.company)}" placeholder="Company name"></div>`;
  } else if (c.mode === "company") {
    fields = `
      <div class="field"><label>Company</label><input type="text" data-v="company" value="${esc(v.company)}" placeholder="Company name"></div>
      <div class="two">
        <div class="field"><label>Person name <span style="color:var(--faint)">(optional)</span></label><input type="text" data-v="person_name" value="${esc(v.person_name)}" placeholder="who you're writing to"></div>
        <div class="field"><label>Their role <span style="color:var(--faint)">(optional)</span></label><input type="text" data-v="role_title" value="${esc(v.role_title)}" placeholder="Founder / HM"></div>
      </div>`;
  } else {
    fields = `
      <div class="field"><label>Paste the job post / LinkedIn hiring post</label>
        <textarea data-v="jd_text" rows="6" placeholder="Paste the JD or the LinkedIn post text here…">${esc(v.jd_text)}</textarea></div>
      <div class="two">
        <div class="field"><label>Company</label><input type="text" data-v="company" value="${esc(v.company)}" placeholder="Company name"></div>
        <div class="field"><label>Person name <span style="color:var(--faint)">(optional)</span></label><input type="text" data-v="person_name" value="${esc(v.person_name)}" placeholder="if known"></div>
      </div>`;
  }

  const fundingChip = c.funding
    ? `<div class="prof" style="border-color:var(--gold-line); background:var(--gold-soft)">
         <div class="p-name">💰 Funding attached: ${esc(c.funding.company_name || c.funding.company || "")}</div>
         <div class="p-line">${esc(c.funding.funding_stage || "")} · ${esc(money(c.funding.funding_amount_usd))} · ${esc(fmtDate(c.funding.date))} ${c.funding.lead_investor ? "· led by " + esc(c.funding.lead_investor) : ""}</div>
         <div style="margin-top:8px"><button class="btn ghost sm" id="clearFunding">remove</button></div>
       </div>` : "";

  const lengthDisabled = c.channel !== "email";

  $("#composeLeft").innerHTML = `
    <div class="mode-tabs">
      ${modes.map(([k, l]) => `<button class="mode-tab ${c.mode === k ? "on" : ""}" data-mode="${k}">${l}</button>`).join("")}
    </div>
    ${fields}
    ${fundingChip}
    <div class="field"><label>Your target role here</label><input type="text" data-v="my_target_role" value="${esc(v.my_target_role)}"></div>
    <div class="field"><label>Personalization notes <span style="color:var(--faint)">(what to weave in)</span></label>
      <textarea data-v="notes" rows="2" placeholder="e.g. saw they posted about activation; I used their product and noticed…">${esc(v.notes)}</textarea></div>

    <div class="opts-row">
      <div class="opt-group"><span>Channel</span>
        <div class="seg" id="segChannel">
          <button data-ch="email" class="${c.channel === "email" ? "on" : ""}">Email</button>
          <button data-ch="dm_note" class="${c.channel === "dm_note" ? "on" : ""}">DM note</button>
          <button data-ch="dm_message" class="${c.channel === "dm_message" ? "on" : ""}">DM message</button>
        </div>
      </div>
      <div class="opt-group"><span>Length</span>
        <div class="seg" id="segLength" ${lengthDisabled ? 'style="opacity:.45; pointer-events:none"' : ""}>
          <button data-len="short" class="${c.length === "short" ? "on" : ""}">Short</button>
          <button data-len="long" class="${c.length === "long" ? "on" : ""}">In-depth</button>
        </div>
      </div>
      <div class="opt-group"><span>Angle</span>
        <div class="seg" id="segAngle">
          <button data-ang="founders_office" class="${c.angle === "founders_office" ? "on" : ""}">Founder's Office</button>
          <button data-ang="apm" class="${c.angle === "apm" ? "on" : ""}">APM</button>
          <button data-ang="product" class="${c.angle === "product" ? "on" : ""}">Product</button>
        </div>
      </div>
    </div>
    <button class="btn primary" id="genBtn" style="width:100%; justify-content:center; padding:11px">Generate ${c.channel === "email" ? "email" : "message"}</button>`;

  bindInputs();
  if (c.profile) renderProfileBox();

  $$("#composeLeft .mode-tab").forEach((b) => b.addEventListener("click", () => { c.mode = b.dataset.mode; renderComposeLeft(); }));
  $$("#segChannel button").forEach((b) => b.addEventListener("click", () => { c.channel = b.dataset.ch; renderComposeLeft(); }));
  $$("#segLength button").forEach((b) => b.addEventListener("click", () => { c.length = b.dataset.len; renderComposeLeft(); }));
  $$("#segAngle button").forEach((b) => b.addEventListener("click", () => { c.angle = b.dataset.ang; renderComposeLeft(); }));
  const clr = $("#clearFunding"); if (clr) clr.addEventListener("click", () => { c.funding = null; renderComposeLeft(); });
  const fb = $("#fetchLi"); if (fb) fb.addEventListener("click", fetchLinkedIn);
  $("#genBtn").addEventListener("click", generate);
}

function renderProfileBox() {
  const p = state.compose.profile;
  const box = $("#profBox");
  if (!box || !p) return;
  const tags = [...(p.skills || []).slice(0, 6)];
  box.innerHTML = `
    <div class="prof">
      <div class="p-name">${esc(p.name || "Profile")} ${p._mock ? '<span class="tag risky">mock</span>' : ""}</div>
      <div class="p-line">${esc(p.headline || p.current_role || "")}</div>
      ${p.location ? `<div class="p-line">${esc(p.location)}</div>` : ""}
      ${p.about ? `<div class="p-line" style="margin-top:6px">${esc(String(p.about).slice(0, 160))}${String(p.about).length > 160 ? "…" : ""}</div>` : ""}
      ${(p.experiences || []).length ? `<div class="p-line" style="margin-top:6px"><b>Exp:</b> ${esc((p.experiences || [])[0])}</div>` : ""}
      ${(p.recent_posts || []).length ? `<div class="p-line" style="margin-top:6px"><b>Posted:</b> ${esc(String(p.recent_posts[0]).slice(0, 120))}…</div>` : ""}
      ${tags.length ? `<div class="p-tags">${tags.map((t) => `<span class="chip">${esc(t)}</span>`).join("")}</div>` : ""}
    </div>`;
}

async function fetchLinkedIn() {
  const c = state.compose;
  if (!c.v.url) return toast("Paste a LinkedIn URL first", "err");
  const btn = $("#fetchLi");
  btn.disabled = true; btn.innerHTML = `<span class="spin"></span>`;
  try {
    const r = await api("/api/linkedin/fetch", { method: "POST", body: { url: c.v.url, contact_id: c.contact_id } });
    c.profile = r.profile;
    if (!c.v.person_name && r.profile.name) c.v.person_name = r.profile.name;
    if (!c.v.role_title && r.profile.current_role) c.v.role_title = r.profile.current_role;
    if (!c.v.company && r.profile.current_company) c.v.company = r.profile.current_company;
    renderComposeLeft();
    toast(r.mock ? "Fetched (mock profile)" : "Profile fetched");
  } catch (e) { toast(e.message, "err"); btn.disabled = false; btn.textContent = "Fetch"; }
}

function composeCtx() {
  const c = state.compose, v = c.v;
  return {
    channel: c.channel, length: c.length, angle: c.angle,
    person_name: v.person_name || null, role_title: v.role_title || null, company: v.company || null,
    my_target_role: v.my_target_role || null,
    linkedin: c.profile || null,
    funding: c.funding || null,
    jd_text: c.mode === "jd" ? (v.jd_text || null) : null,
    notes: v.notes || null,
  };
}

async function generate() {
  const c = state.compose;
  const btn = $("#genBtn");
  btn.disabled = true; btn.innerHTML = `<span class="spin"></span> Generating…`;
  try {
    const out = await api("/api/generate", { method: "POST", body: composeCtx() });
    c.result = out; c.selectedSubject = 0;
    renderComposeOut();
    toast(out._mock ? "Drafted (mock)" : "Draft ready");
  } catch (e) { toast(e.message, "err"); }
  finally { btn.disabled = false; btn.innerHTML = `Generate ${c.channel === "email" ? "email" : "message"}`; }
}

function renderComposeOut() {
  const c = state.compose, out = $("#composeOut");
  if (!c.result) {
    out.innerHTML = `<div class="out-empty">
      <div class="brand-mark" style="width:26px;height:26px"></div>
      <div class="big">Your draft appears here</div>
      <div>Fill the target, pick a channel, and hit Generate.</div>
    </div>`;
    return;
  }
  const r = c.result, isEmail = c.channel === "email";
  const subj = (r.subjects || [])[c.selectedSubject];
  const toName = c.v.person_name || "there";

  const subjectsHtml = isEmail && (r.subjects || []).length ? `
    <div class="subjects">
      ${(r.subjects || []).map((s, i) => `
        <button class="subject ${i === c.selectedSubject ? "on" : ""}" data-sub="${i}">
          <span class="tag ${s.risk}">${s.risk}</span>
          <span class="s-text">${esc(s.text)}</span>
          <span class="s-copy btn ghost sm" data-copysub="${i}">copy</span>
        </button>`).join("")}
    </div>` : "";

  const mailHead = isEmail ? `
    <div class="mail-head">
      <div class="row"><span class="k">From</span><span class="v">Kunal Pratap Singh</span></div>
      <div class="row"><span class="k">To</span><span class="v">${esc(toName)}${c.v.company ? " · " + esc(c.v.company) : ""}</span></div>
      <div class="row"><span class="k">Subject</span><span class="v" style="font-weight:600">${esc(subj ? subj.text : "")}</span></div>
    </div>` : `
    <div class="mail-head">
      <div class="row"><span class="k">Channel</span><span class="v">${c.channel === "dm_note" ? "LinkedIn connection note" : "LinkedIn message"}${c.channel === "dm_note" ? ` · <span class="num">${(r.body || "").length}/300 chars</span>` : ""}</span></div>
      <div class="row"><span class="k">To</span><span class="v">${esc(toName)}${c.v.company ? " · " + esc(c.v.company) : ""}</span></div>
    </div>`;

  out.innerHTML = `
    <div class="panel-head">
      <h2>Draft <span class="tag safe" style="margin-left:6px">${esc(r.framework || "")}</span></h2>
      <button class="btn ghost sm" id="regen">↻ Regenerate</button>
    </div>
    ${subjectsHtml}
    <div class="preview">
      <div class="mail">
        ${mailHead}
        <div class="mail-body" id="mailBody" contenteditable="true" spellcheck="false">${esc(r.body || "")}</div>
      </div>
    </div>
    ${r.follow_up ? `<div class="follow"><b>Follow-up (3–4 days):</b> ${esc(r.follow_up)}</div>` : ""}
    <div class="out-foot">
      <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center">
        ${isEmail ? `<button class="btn gold sm" id="openGmail">✉ Open in Gmail</button>
        <select id="gmailAcct" title="Which logged-in Gmail account (login order in this browser)" style="width:auto; padding:5px 7px; font-size:12px">
          <option value="0">Acct 1</option><option value="1">Acct 2</option><option value="2">Acct 3</option>
        </select>` : ""}
        ${isEmail ? `<button class="btn sm" id="copySubject">Copy subject</button>` : ""}
        <button class="btn sm" id="copyBody">Copy ${isEmail ? "body" : "message"}</button>
        ${isEmail ? `<button class="btn sm" id="copyBoth">Copy both</button>` : ""}
      </div>
      <button class="btn primary sm" id="saveTracker">Save to tracker</button>
    </div>`;

  $$("#composeOut .subject").forEach((b) => b.addEventListener("click", (e) => {
    if (e.target.dataset.copysub != null) return;
    c.selectedSubject = +b.dataset.sub; renderComposeOut();
  }));
  $$("#composeOut [data-copysub]").forEach((b) => b.addEventListener("click", (e) => {
    e.stopPropagation(); copy(r.subjects[+b.dataset.copysub].text, "Subject copied");
  }));
  const getBody = () => $("#mailBody").innerText;
  const rb = $("#regen"); if (rb) rb.addEventListener("click", generate);
  const cs = $("#copySubject"); if (cs) cs.addEventListener("click", () => copy(subj ? subj.text : "", "Subject copied"));
  $("#copyBody").addEventListener("click", () => copy(getBody(), (isEmail ? "Body" : "Message") + " copied"));
  const cb = $("#copyBoth"); if (cb) cb.addEventListener("click", () => copy((subj ? "Subject: " + subj.text + "\n\n" : "") + getBody(), "Copied"));
  const og = $("#openGmail"), ga = $("#gmailAcct");
  if (ga) ga.value = state.meta.settings.gmail_account || "0";
  if (og) og.addEventListener("click", () => openGmail(ga ? ga.value : 0, { subject: subj ? subj.text : "", body: getBody() }));
  if (ga) ga.addEventListener("change", () => {
    state.meta.settings.gmail_account = ga.value;
    api("/api/settings", { method: "POST", body: { gmail_account: ga.value } }).catch(() => {});
  });
  $("#saveTracker").addEventListener("click", () => saveToTracker(getBody, subj));
}

async function saveToTracker(getBody, subj) {
  const c = state.compose, r = c.result;
  try {
    await api("/api/outreach", {
      method: "POST",
      body: {
        contact_id: c.contact_id, company_name: c.v.company || null, person_name: c.v.person_name || null,
        channel: c.channel, length: c.length,
        subject: c.channel === "email" && subj ? subj.text : null,
        body: getBody(), framework: r.framework, model: r._model, status: "draft",
      },
    });
    toast("Saved to tracker");
    await refreshMeta();
  } catch (e) { toast(e.message, "err"); }
}

// =====================================================================
// FUNDING
// =====================================================================
async function renderFunding() {
  const m = state.meta;
  $("#topbarActions").innerHTML = `<span class="num" style="color:var(--faint)">${m.counts.funding || 0} recent deals</span>`;
  view.innerHTML = `
    <div class="filters">
      <input type="search" id="fSearch" placeholder="Search company, sector, investor…">
      <select id="fStage"><option value="">All stages</option>${m.stages.map((s) => `<option>${esc(s)}</option>`).join("")}</select>
      <input type="number" id="fMin" placeholder="Min $ (e.g. 1000000)" style="width:180px">
      <div class="grow"></div>
    </div>
    <div id="fundingTbl"></div>`;

  const load = async () => {
    const p = new URLSearchParams();
    if ($("#fSearch").value.trim()) p.set("search", $("#fSearch").value.trim());
    if ($("#fStage").value) p.set("stage", $("#fStage").value);
    if ($("#fMin").value) p.set("min_amount", $("#fMin").value);
    p.set("limit", "300");
    $("#fundingTbl").innerHTML = `<div class="loading">loading…</div>`;
    const rows = await api("/api/funding?" + p.toString());
    $("#fundingTbl").innerHTML = fundingTable(rows);
    wireFundingRows(rows);
  };
  let t; const deb = () => { clearTimeout(t); t = setTimeout(load, 220); };
  $("#fSearch").addEventListener("input", deb);
  $("#fMin").addEventListener("input", deb);
  $("#fStage").addEventListener("change", load);
  load();
}

function fundingTable(rows) {
  if (!rows.length) return `<div class="empty"><div class="big">No deals match</div>Try clearing the filters.</div>`;
  return `<div class="tbl-wrap"><table>
    <thead><tr><th>Company</th><th>Stage</th><th>Amount</th><th>Date</th><th>Sector</th><th>Lead investor</th><th></th></tr></thead>
    <tbody>${rows.map((r, i) => `
      <tr>
        <td><div class="t-strong">${esc(r.company_name)}</div>
            ${r.description ? `<div class="t-sub">${esc(String(r.description).slice(0, 90))}${String(r.description).length > 90 ? "…" : ""}</div>` : ""}
            ${r.website ? `<div class="t-sub"><a href="${/^https?:/.test(r.website) ? "" : "https://"}${esc(r.website)}" target="_blank" rel="noopener">${esc(r.website)}</a></div>` : ""}</td>
        <td><span class="stage">${esc(r.funding_stage || "—")}</span></td>
        <td class="gold-amt">${money(r.funding_amount_usd)}</td>
        <td class="num nowrap">${fmtDate(r.date)}</td>
        <td>${esc(r.sector || "—")}</td>
        <td>${esc(r.lead_investor || r.investors || "—")}</td>
        <td><div class="row-actions">
          <button class="btn primary sm" data-draft="${i}">Draft</button>
          <button class="btn sm" data-pipe="${i}">+ Pipeline</button>
          ${r.linkedin ? `<a class="btn ghost sm" href="${esc(r.linkedin)}" target="_blank" rel="noopener">in</a>` : ""}
        </div></td>
      </tr>`).join("")}</tbody></table></div>`;
}

function wireFundingRows(rows) {
  $$("#fundingTbl [data-draft]").forEach((b) => b.addEventListener("click", () => {
    const r = rows[+b.dataset.draft];
    seedComposeAndGo({
      mode: "company", company: r.company_name,
      person_name: first(r.founders), funding: r,
      my_target_role: state.meta.settings.default_target_role || "APM / Product Intern",
    });
  }));
  $$("#fundingTbl [data-pipe]").forEach((b) => b.addEventListener("click", async () => {
    const r = rows[+b.dataset.pipe];
    try {
      const res = await api("/api/companies", { method: "POST", body: { name: r.company_name, source: "funding", why_qualifies: r.description, domain: r.website, category: r.sector } });
      toast(res.duplicate ? "Already in pipeline" : "Added to pipeline");
      await refreshMeta();
    } catch (e) { toast(e.message, "err"); }
  }));
}

// =====================================================================
// TARGETS (APM / Founder's Office) — the pipeline you're applying to
// =====================================================================
async function renderTargets(track) {
  const m = state.meta;
  const angle = track === "apm" ? "apm" : "founders_office";
  const count = (track === "apm" ? m.counts.apm : m.counts.founders) || 0;
  $("#topbarActions").innerHTML = `<span class="num" style="color:var(--faint)">${count} companies</span>`;
  view.innerHTML = `
    <div class="filters">
      <input type="search" id="pSearch" placeholder="Search companies…">
      <select id="pTier"><option value="">All tiers</option>${(m.tiers || []).map((t) => `<option>${esc(t)}</option>`).join("")}</select>
      <select id="pStatus"><option value="">All statuses</option>${STATUS_OPTS.map((s) => `<option>${esc(s)}</option>`).join("")}</select>
      <div class="grow"></div>
      <input type="text" id="addName" placeholder="Add a company…" style="width:170px">
      <button class="btn primary" id="addBtn">＋ Add</button>
    </div>
    <div id="pipeTbl"></div>`;

  const load = async () => {
    const p = new URLSearchParams();
    p.set("source", track);
    if ($("#pSearch").value.trim()) p.set("search", $("#pSearch").value.trim());
    if ($("#pTier").value) p.set("tier", $("#pTier").value);
    if ($("#pStatus").value) p.set("status", $("#pStatus").value);
    $("#pipeTbl").innerHTML = `<div class="loading">loading…</div>`;
    const rows = await api("/api/companies?" + p.toString());
    $("#pipeTbl").innerHTML = targetsTable(rows);
    wireTargets(rows, angle, track);
  };
  let t; const deb = () => { clearTimeout(t); t = setTimeout(load, 200); };
  $("#pSearch").addEventListener("input", deb);
  $("#pTier").addEventListener("change", load);
  $("#pStatus").addEventListener("change", load);

  const doAdd = async () => {
    const name = $("#addName").value.trim();
    if (!name) return;
    try {
      const res = await api("/api/companies", { method: "POST", body: { name, source: track, status: "Not Applied" } });
      toast(res.duplicate ? "Already in your list" : "Added");
      $("#addName").value = "";
      await refreshMeta(); load();
    } catch (e) { toast(e.message, "err"); }
  };
  $("#addBtn").addEventListener("click", doAdd);
  $("#addName").addEventListener("keydown", (e) => { if (e.key === "Enter") doAdd(); });
  load();
}

function targetsTable(rows) {
  if (!rows.length) return `<div class="empty"><div class="big">No companies yet</div>Add one above.</div>`;
  return `<div class="tbl-wrap"><table>
    <thead><tr><th>Tier</th><th>Company</th><th>Why / signal</th><th style="width:160px">Status</th><th>Notes</th><th></th></tr></thead>
    <tbody>${rows.map((r, i) => `
      <tr>
        <td><span class="tier ${String(r.priority_tier || "").includes("1") ? "t1" : ""}">${esc((r.priority_tier || "–").replace("Tier ", "T"))}</span></td>
        <td><div class="t-strong">${esc(r.name)}</div>
            ${r.domain ? `<div class="t-sub"><a href="${/^https?:/.test(r.domain) ? "" : "https://"}${esc(r.domain)}" target="_blank" rel="noopener">${esc(r.domain)}</a></div>` : ""}</td>
        <td class="t-sub">${esc(String(r.why_qualifies || r.category || "").slice(0, 92))}</td>
        <td><select class="status-sel" data-status="${r.id}">${STATUS_OPTS.map((s) => `<option ${r.status === s ? "selected" : ""}>${s}</option>`).join("")}</select></td>
        <td><input type="text" class="note-in" data-note="${r.id}" value="${esc(r.notes || "")}" placeholder="notes…" style="min-width:140px"></td>
        <td><div class="row-actions">
          <button class="btn primary sm" data-tdraft="${i}">Draft</button>
          <button class="btn ghost sm" data-tdel="${r.id}" title="remove">✕</button>
        </div></td>
      </tr>`).join("")}</tbody></table></div>`;
}

function wireTargets(rows, angle, track) {
  $$("#pipeTbl [data-status]").forEach((sel) => sel.addEventListener("change", async () => {
    try { await api(`/api/companies/${sel.dataset.status}`, { method: "PATCH", body: { status: sel.value } }); toast("Status updated"); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#pipeTbl [data-note]").forEach((inp) => {
    let t; inp.addEventListener("input", () => { clearTimeout(t); t = setTimeout(async () => {
      try { await api(`/api/companies/${inp.dataset.note}`, { method: "PATCH", body: { notes: inp.value } }); } catch { }
    }, 600); });
  });
  $$("#pipeTbl [data-tdraft]").forEach((b) => b.addEventListener("click", () => {
    const r = rows[+b.dataset.tdraft];
    seedComposeAndGo({ mode: "company", company: r.name, angle,
      my_target_role: state.meta.settings.default_target_role || "APM / Product Intern" });
  }));
  $$("#pipeTbl [data-tdel]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("Remove this company from your list?")) return;
    try { await api(`/api/companies/${b.dataset.tdel}`, { method: "DELETE" }); toast("Removed"); await refreshMeta(); renderTargets(track); }
    catch (e) { toast(e.message, "err"); }
  }));
}

// =====================================================================
// PIPELINE (legacy — not in nav)
// =====================================================================
async function renderPipeline() {
  const m = state.meta;
  view.innerHTML = `
    <div class="filters">
      <input type="search" id="pSearch" placeholder="Search companies…">
      <select id="pTier"><option value="">All tiers</option>${m.tiers.map((t) => `<option>${esc(t)}</option>`).join("")}</select>
      <select id="pStatus"><option value="">All statuses</option>${m.statuses.map((s) => `<option>${esc(s)}</option>`).join("")}</select>
    </div>
    <div id="pipeTbl"></div>`;
  const load = async () => {
    const p = new URLSearchParams();
    if ($("#pSearch").value.trim()) p.set("search", $("#pSearch").value.trim());
    if ($("#pTier").value) p.set("tier", $("#pTier").value);
    if ($("#pStatus").value) p.set("status", $("#pStatus").value);
    $("#pipeTbl").innerHTML = `<div class="loading">loading…</div>`;
    const rows = await api("/api/companies?" + p.toString());
    $("#pipeTbl").innerHTML = pipelineTable(rows);
    wirePipeline(rows);
  };
  let t; const deb = () => { clearTimeout(t); t = setTimeout(load, 200); };
  $("#pSearch").addEventListener("input", deb);
  $("#pTier").addEventListener("change", load);
  $("#pStatus").addEventListener("change", load);
  load();
}

const STATUS_OPTS = ["Not Applied", "Researching", "Applied", "Contacted", "Replied", "Interview", "Rejected", "Closed"];
function pipelineTable(rows) {
  if (!rows.length) return `<div class="empty"><div class="big">No companies</div></div>`;
  return `<div class="tbl-wrap"><table>
    <thead><tr><th>Tier</th><th>Company</th><th>Category</th><th style="width:170px">Status</th><th>Notes</th><th></th></tr></thead>
    <tbody>${rows.map((r, i) => `
      <tr>
        <td><span class="tier ${String(r.priority_tier) === "1" ? "t1" : ""}">${esc(r.priority_tier || "–")}</span></td>
        <td><div class="t-strong">${esc(r.name)}</div>${r.why_qualifies ? `<div class="t-sub">${esc(String(r.why_qualifies).slice(0, 80))}…</div>` : ""}</td>
        <td class="t-sub">${esc(r.category || "—")}</td>
        <td><select class="status-sel" data-status="${r.id}">${STATUS_OPTS.map((s) => `<option ${r.status === s ? "selected" : ""}>${s}</option>`).join("")}</select></td>
        <td><input type="text" class="note-in" data-note="${r.id}" value="${esc(r.notes || "")}" placeholder="notes…" style="min-width:150px"></td>
        <td><div class="row-actions">
          <button class="btn primary sm" data-pdraft="${i}">Draft</button>
          <button class="btn ghost sm" data-people="${esc(r.name)}">People</button>
        </div></td>
      </tr>`).join("")}</tbody></table></div>`;
}

function wirePipeline(rows) {
  $$("#pipeTbl [data-status]").forEach((sel) => sel.addEventListener("change", async () => {
    try { await api(`/api/companies/${sel.dataset.status}`, { method: "PATCH", body: { status: sel.value } }); toast("Status updated"); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#pipeTbl [data-note]").forEach((inp) => {
    let t; inp.addEventListener("input", () => { clearTimeout(t); t = setTimeout(async () => {
      try { await api(`/api/companies/${inp.dataset.note}`, { method: "PATCH", body: { notes: inp.value } }); } catch { }
    }, 600); });
  });
  $$("#pipeTbl [data-pdraft]").forEach((b) => b.addEventListener("click", () => {
    const r = rows[+b.dataset.pdraft];
    seedComposeAndGo({ mode: "company", company: r.name, my_target_role: state.meta.settings.default_target_role || "APM / Product Intern" });
  }));
  $$("#pipeTbl [data-people]").forEach((b) => b.addEventListener("click", () => { go("contacts"); setTimeout(() => { const s = $("#cSearch"); if (s) { s.value = b.dataset.people; s.dispatchEvent(new Event("input")); } }, 60); }));
}

// =====================================================================
// CONTACTS
// =====================================================================
async function renderContacts() {
  view.innerHTML = `
    <div class="filters">
      <input type="search" id="cSearch" placeholder="Search people, roles, companies…">
      <div class="grow"></div>
      <span class="num" style="color:var(--faint)">${state.meta.counts.contacts || 0} contacts</span>
    </div>
    <div id="contactsTbl"><div class="empty"><div class="big">Search your 2,446 contacts</div>Type a name, role, or company above.</div></div>`;
  const load = async () => {
    const q = $("#cSearch").value.trim();
    const p = new URLSearchParams(); if (q) p.set("search", q); p.set("limit", "200");
    $("#contactsTbl").innerHTML = `<div class="loading">loading…</div>`;
    const rows = await api("/api/contacts?" + p.toString());
    $("#contactsTbl").innerHTML = contactsTable(rows);
    wireContacts(rows);
  };
  let t; $("#cSearch").addEventListener("input", () => { clearTimeout(t); t = setTimeout(load, 220); });
}

function contactsTable(rows) {
  if (!rows.length) return `<div class="empty"><div class="big">No people match</div></div>`;
  return `<div class="tbl-wrap"><table>
    <thead><tr><th>Name</th><th>Role</th><th>Company</th><th></th></tr></thead>
    <tbody>${rows.map((r, i) => `
      <tr>
        <td><div class="t-strong">${esc(r.person_name || "—")}</div>${r.cached_profile_json ? `<div class="t-sub">✓ profile cached</div>` : ""}</td>
        <td class="t-sub">${esc(r.role_title || "—")}</td>
        <td>${esc(r.company_name || "—")}</td>
        <td><div class="row-actions">
          <button class="btn primary sm" data-cdraft="${i}">Draft</button>
          ${r.linkedin_url ? `<a class="btn ghost sm" href="${esc(r.linkedin_url)}" target="_blank" rel="noopener">in</a>` : ""}
        </div></td>
      </tr>`).join("")}</tbody></table></div>`;
}

function wireContacts(rows) {
  $$("#contactsTbl [data-cdraft]").forEach((b) => b.addEventListener("click", () => {
    const r = rows[+b.dataset.cdraft];
    let profile = null; try { profile = r.cached_profile_json ? JSON.parse(r.cached_profile_json) : null; } catch { }
    seedComposeAndGo({
      mode: r.linkedin_url ? "linkedin" : "company",
      company: r.company_name, person_name: r.person_name, role_title: r.role_title,
      url: r.linkedin_url || "", contact_id: r.id, profile,
      my_target_role: state.meta.settings.default_target_role || "APM / Product Intern",
    });
  }));
}

// =====================================================================
// TRACKER
// =====================================================================
const TRK_STATUS = ["draft", "sent", "replied", "no_reply", "bounced"];
async function renderTracker() {
  view.innerHTML = `
    <div class="filters">
      <input type="search" id="tSearch" placeholder="Search subject, company, person…">
      <select id="tStatus"><option value="">All statuses</option>${TRK_STATUS.map((s) => `<option value="${s}">${s.replace("_", " ")}</option>`).join("")}</select>
    </div>
    <div id="trackerTbl"></div>`;
  const load = async () => {
    const p = new URLSearchParams();
    if ($("#tSearch").value.trim()) p.set("search", $("#tSearch").value.trim());
    if ($("#tStatus").value) p.set("status", $("#tStatus").value);
    $("#trackerTbl").innerHTML = `<div class="loading">loading…</div>`;
    const rows = await api("/api/outreach?" + p.toString());
    $("#trackerTbl").innerHTML = trackerTable(rows);
    wireTracker(rows);
  };
  let t; $("#tSearch").addEventListener("input", () => { clearTimeout(t); t = setTimeout(load, 220); });
  $("#tStatus").addEventListener("change", load);
  load();
}

function trackerTable(rows) {
  if (!rows.length) return `<div class="empty"><div class="big">No outreach yet</div>Draft something in Compose and hit “Save to tracker”.</div>`;
  return `<div class="tbl-wrap"><table>
    <thead><tr><th>Company / Person</th><th>Channel</th><th>Subject / preview</th><th style="width:150px">Status</th><th>Follow-up</th><th></th></tr></thead>
    <tbody>${rows.map((r, i) => `
      <tr>
        <td><div class="t-strong">${esc(r.company_name || "—")}</div><div class="t-sub">${esc(r.person_name || "")}</div></td>
        <td class="t-sub nowrap">${esc((r.channel || "").replace("dm_", "dm ")) }${r.length ? ` · ${esc(r.length)}` : ""}</td>
        <td>${r.subject ? `<div class="t-strong">${esc(r.subject)}</div>` : ""}<div class="t-sub">${esc(String(r.body || "").slice(0, 70))}…</div></td>
        <td><select class="status-sel" data-tstatus="${r.id}">${TRK_STATUS.map((s) => `<option value="${s}" ${r.status === s ? "selected" : ""}>${s.replace("_", " ")}</option>`).join("")}</select></td>
        <td><input type="date" data-follow="${r.id}" value="${esc((r.follow_up_at || "").slice(0, 10))}" style="width:150px"></td>
        <td><div class="row-actions">
          ${r.channel === "email" ? `<button class="btn ghost sm" data-tgmail="${i}">Gmail</button>` : ""}
          <button class="btn ghost sm" data-tcopy="${i}">copy</button>
          <button class="btn ghost sm" data-tdel="${r.id}" title="delete">✕</button>
        </div></td>
      </tr>`).join("")}</tbody></table></div>`;
}

function wireTracker(rows) {
  $$("#trackerTbl [data-tstatus]").forEach((sel) => sel.addEventListener("change", async () => {
    const prev = sel.dataset.prev;
    try { await api(`/api/outreach/${sel.dataset.tstatus}`, { method: "PATCH", body: { status: sel.value } }); toast("Marked " + sel.value.replace("_", " ")); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#trackerTbl [data-follow]").forEach((inp) => inp.addEventListener("change", async () => {
    try { await api(`/api/outreach/${inp.dataset.follow}`, { method: "PATCH", body: { follow_up_at: inp.value || null } }); toast("Follow-up set"); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#trackerTbl [data-tcopy]").forEach((b) => b.addEventListener("click", () => {
    const r = rows[+b.dataset.tcopy];
    copy((r.subject ? "Subject: " + r.subject + "\n\n" : "") + (r.body || ""), "Copied");
  }));
  $$("#trackerTbl [data-tgmail]").forEach((b) => b.addEventListener("click", () => {
    const r = rows[+b.dataset.tgmail];
    openGmail(state.meta.settings.gmail_account || 0, { subject: r.subject || "", body: r.body || "" });
  }));
  $$("#trackerTbl [data-tdel]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("Delete this draft?")) return;
    try { await api(`/api/outreach/${b.dataset.tdel}`, { method: "DELETE" }); toast("Deleted"); await refreshMeta(); renderTracker(); }
    catch (e) { toast(e.message, "err"); }
  }));
}

// =====================================================================
// SETTINGS
// =====================================================================
async function renderSettings() {
  const s = state.meta.settings || {};
  const st = await api("/api/status").catch(() => ({}));
  view.innerHTML = `
    <div class="settings-grid">
      <div class="card">
        <div class="panel-head"><h2>Your defaults</h2></div>
        <div class="panel-body">
          <div class="field"><label>Portfolio / LinkedIn link (added to email signatures)</label><input type="text" id="setPortfolio" value="${esc(s.portfolio_link || "")}" placeholder="https://…"></div>
          <div class="field"><label>Default target role</label><input type="text" id="setRole" value="${esc(s.default_target_role || "APM / Product Intern / Associate PM")}"></div>
          <div class="field"><label>Tone</label><input type="text" id="setTone" value="${esc(s.tone || "casual-professional, confident but not presumptuous")}"></div>
          <button class="btn primary" id="saveSettings">Save defaults</button>
        </div>
      </div>
      <div style="height:16px"></div>
      <div class="card">
        <div class="panel-head"><h2>API status <span class="tag ${st.mock_mode ? "risky" : "safe"}">${st.mock_mode ? "mock mode" : "live"}</span></h2></div>
        <div class="panel-body">
          <div class="kv"><span class="k">Claude API key</span><span class="v">${st.has_anthropic ? "✓ set" : "— not set"}</span></div>
          <div class="kv"><span class="k">Model</span><span class="v">${esc(st.model || "")}</span></div>
          <div class="kv"><span class="k">Apify token</span><span class="v">${st.has_apify ? "✓ set" : "— not set"}</span></div>
          <div class="kv"><span class="k">LinkedIn actor</span><span class="v">${esc(st.actor || "")}</span></div>
          <div class="kv"><span class="k">Mock mode</span><span class="v">${st.mock_mode ? "ON" : "off"}</span></div>
          <p class="set-note" style="margin-top:12px">Keys and mock mode live in <code>.env</code> (never sent to the browser). Edit that file and restart to change them.</p>
        </div>
      </div>
    </div>`;
  $("#saveSettings").addEventListener("click", async () => {
    try {
      await api("/api/settings", { method: "POST", body: {
        portfolio_link: $("#setPortfolio").value, default_target_role: $("#setRole").value, tone: $("#setTone").value,
      } });
      await refreshMeta();
      toast("Defaults saved");
    } catch (e) { toast(e.message, "err"); }
  });
}

boot();
