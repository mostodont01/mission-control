"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
let state = null, sortKey = "id", openRows = new Set();

function ago(t, now) {
  if (!t) return "never";
  if (typeof t === "string") t = Date.parse(t) / 1000;
  const s = Math.max(0, (now ?? Date.now() / 1000) - t);
  if (s < 90) return "just now";
  if (s < 5400) return Math.round(s / 60) + " min ago";
  if (s < 172800) return Math.round(s / 3600) + " h ago";
  return Math.round(s / 86400) + " days ago";
}
const gb = (b) => (b / 2 ** 30).toFixed(1) + " GB";
const pct = (a, b) => Math.round((100 * a) / b);
const row = (dot, text, right = "") =>
  `<div class="row"><span class="dot ${dot}"></span><span class="grow">${text}</span><span class="muted">${right}</span></div>`;
const bar = (p) => `<div class="bar"><div style="width:${Math.min(100, p)}%;background:${p > 85 ? "var(--error)" : p > 65 ? "var(--warn)" : "var(--accent)"}"></div></div>`;

function idKey(id) { const [a, b] = id.split(".").map(Number); return a * 1000 + b; }
function ciClass(ci) {
  if (!ci) return "";
  return ci.state === "success" ? "ok" : ["failure", "startup_failure", "timed_out"].includes(ci.state) ? "error"
    : ["in_progress", "queued", "pending", "waiting"].includes(ci.state) ? "info" : "warn";
}

function renderProblems(s) {
  const list = s.problems || [];
  $("problem-list").innerHTML = list.length
    ? list.map((p) => `<div class="problem"><span class="dot ${p.level}"></span><span>${esc(p.text)}</span></div>`).join("")
    : `<span class="allgood">All good.</span>`;
}

function renderMachines(s) {
  const ms = s.server?.machines || [];
  $("machines").innerHTML = ms.length ? ms.map((m) =>
    row(m.online ? "ok" : "", esc(m.name) + (m.self ? ' <span class="faint">(this)</span>' : ""),
      m.online ? esc(m.os || "") : "seen " + ago(m.last_seen, s.now))).join("")
    : `<span class="faint">No tailnet data</span>`;
}

function renderServer(s) {
  const x = s.server?.system;
  if (!x) return ($("server").innerHTML = `<span class="faint">No data</span>`);
  const mem = pct(x.mem_total - x.mem_available, x.mem_total), disk = pct(x.disk_used, x.disk_total);
  let h = `<div class="row"><span class="grow">Up ${ago(s.now - x.uptime, s.now).replace(" ago", "")}</span><span class="muted">load ${x.load.toFixed(2)}${x.temp ? " · " + x.temp.toFixed(0) + " °C" : ""}</span></div>`;
  h += `<div class="row"><span class="grow">Memory</span><span class="muted">${mem} %</span></div>${bar(mem)}`;
  h += `<div class="row"><span class="grow">Disk</span><span class="muted">${gb(x.disk_used)} / ${gb(x.disk_total)}</span></div>${bar(disk)}`;
  if (x.battery) h += row(x.battery.percent < 20 ? "error" : "ok", "Battery", `${x.battery.percent} % · ${esc(x.battery.mode)}`);
  if (x.wifi) h += row(x.wifi.state === "up" ? "ok" : "error", "Wi-Fi", `${esc(x.wifi.state)} since ${ago(x.wifi.since, s.now).replace(" ago", "")}`);
  $("server").innerHTML = h;
}

function renderServices(s) {
  const sv = s.server?.services || [];
  let h = sv.map((x) => row(x.state === "active" ? "ok" : "error", esc(x.name), x.state === "active" ? "" : esc(x.state))).join("");
  const sb = s.server?.server_backup, lb = s.laptop?.backup;
  const lastLap = lb ? Math.max(lb.full || 0, lb.light || 0) : null;
  const old = (t) => (!t ? "warn" : s.now - t > 3 * 86400 ? "warn" : "ok");
  h += `<div style="height:8px"></div>`;
  if (s.server) h += row(old(sb), "Server backup", ago(sb, s.now));
  if (lb) h += row(old(lastLap), "Laptop backup", ago(lastLap, s.now));
  const m = s.server?.mirror;
  if (m) h += row(m.result === "success" ? "ok" : "warn", "GitHub mirror", esc(m.at ? m.at.replace(/^\w+ /, "").replace(/ \w+$/, "") : m.result));
  for (const l of s.links || []) h += row("info", `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.name)}</a>`);
  $("services").innerHTML = h;
}

function renderUsage(s) {
  const u = s.server?.usage, pr = s.server?.printer;
  let h = "";
  if (u) for (const [k, label] of [["five_hour", "5 hours"], ["seven_day", "Week"]]) {
    const w = u[k]; if (!w) continue;
    const resets = w.resets_at - s.now;
    h += `<div class="row"><span class="grow">Claude · ${label}</span><span class="muted">${w.used_percentage} % · resets in ${resets > 86400 ? Math.round(resets / 86400) + " d" : Math.max(0, Math.round(resets / 3600)) + " h"}</span></div>${bar(w.used_percentage)}`;
  }
  else h += `<span class="faint">No Claude usage yet</span>`;
  if (pr) {
    const st = pr.state || "UNKNOWN";
    const cls = st === "PRINTING" ? "info" : st === "OFFLINE" ? "" : st === "ERROR" ? "error" : "ok";
    let txt = "Printer: " + st.toLowerCase();
    if (pr.name) txt += " · " + esc(pr.name);
    h += row(cls, txt, pr.progress != null ? pr.progress + " %" : pr.material ? esc(pr.material) : "");
  }
  $("usage").innerHTML = h;
}

function projectIssues(p) {
  return ciClass(p.ci) === "error" || (p.git?.ahead || 0) > 0;
}

function renderProjects(s) {
  let ps = (s.laptop?.projects || []).slice();
  const q = $("search").value.trim().toLowerCase(), f = $("filter").value;
  if (q) ps = ps.filter((p) => (p.name + " " + p.status + " " + p.id).toLowerCase().includes(q));
  if (f === "repo") ps = ps.filter((p) => p.git);
  if (f === "issues") ps = ps.filter(projectIssues);
  const key = {
    id: (p) => idKey(p.id), name: (p) => p.name.toLowerCase(),
    activity: (p) => -(p.git?.last_commit || 0), ci: (p) => ({ error: 0, warn: 1, info: 2, ok: 3, "": 4 })[ciClass(p.ci)],
  }[sortKey];
  ps.sort((a, b) => (key(a) < key(b) ? -1 : key(a) > key(b) ? 1 : idKey(a.id) - idKey(b.id)));
  $("projects").innerHTML = ps.map((p) => {
    const g = p.git, ci = p.ci, k = p.id + p.name;
    const name = p.github ? `<a href="https://github.com/${esc(p.github)}" target="_blank" rel="noopener">${esc(p.name)}</a>` : esc(p.name);
    const gitBits = g ? [
      g.dirty ? `<span class="badge warn" title="uncommitted files">${g.dirty} changed</span>` : "",
      g.ahead ? `<span class="badge info" title="commits not pushed">${g.ahead} unpushed</span>` : "",
      g.ahead == null && g.remote == null ? `<span class="badge faint">local</span>` : "",
    ].join(" ") : "";
    const ciCell = ci ? `<a href="${esc(ci.url)}" target="_blank" rel="noopener" title="${esc(ci.title)}"><span class="dot ${ciClass(ci)}" style="display:inline-block"></span> <span class="${ciClass(ci)}">${esc(ci.state)}</span></a>` : "";
    return `<tr class="p ${openRows.has(k) ? "open" : ""}" data-k="${esc(k)}">
      <td class="id">${esc(p.id)}</td><td class="name">${name}</td>
      <td class="status"><div>${esc(p.status)}</div></td>
      <td title="${esc(g?.subject)}">${g?.last_commit ? ago(g.last_commit, s.now) : '<span class="faint">–</span>'}</td>
      <td>${ciCell}</td><td>${gitBits}</td></tr>`;
  }).join("");
  const la = s.laptop?.received;
  $("laptop-age").textContent = la ? `Projects from ${s.laptop.from}, ${ago(la, s.now)} (sent while the laptop is on).` : "No data from the laptop yet.";
}

function render() {
  if (!state) return;
  renderProblems(state); renderMachines(state); renderServer(state);
  renderServices(state); renderUsage(state); renderProjects(state);
  $("updated").textContent = "updated " + new Date(state.now * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

async function load() {
  try {
    const r = await fetch("api/state", { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    state = await r.json();
    render();
  } catch (e) {
    $("updated").innerHTML = `<span class="error">offline (${esc(e.message)})</span>`;
  }
}

$("search").addEventListener("input", render);
$("filter").addEventListener("change", render);
document.querySelectorAll("th[data-sort]").forEach((th) => th.addEventListener("click", () => { sortKey = th.dataset.sort; render(); }));
$("projects").addEventListener("click", (e) => {
  const tr = e.target.closest("tr.p"); if (!tr || e.target.closest("a")) return;
  const k = tr.dataset.k; openRows.has(k) ? openRows.delete(k) : openRows.add(k); tr.classList.toggle("open");
});
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
load();
setInterval(load, 30000);
