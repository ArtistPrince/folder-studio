// Folder Studio window. Edits stay here as drafts until "Apply to folders".
{
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// --- talking to the local server ----------------------------------------------
const token = new URLSearchParams(location.hash.slice(1)).get("t");
async function call(url, body) {
  const r = await fetch(url, { method: body ? "POST" : "GET", headers: { "X-Token": token, "Content-Type": "application/json" }, body: body && JSON.stringify(body) })
    .catch(() => { throw new Error("Folder Studio has stopped. Start it again from its file."); });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}
const liveApi = {
  info: () => call("/api/info"),
  list: (path) => call("/api/list?path=" + encodeURIComponent(path)),
  apply: (items, keepOutOfGit) => call("/api/apply", { items, keepOutOfGit }),
  restore: (paths) => call("/api/restore", { paths }),
  changed: () => call("/api/changed"),
  open: (path) => call("/api/open", { path }),
};
const api = token ? liveApi : demoApi;
// The server closes itself shortly after this connection goes away.
if (token) new EventSource("/api/alive?t=" + encodeURIComponent(token));

// --- state ----------------------------------------------------------------------
let info, place, folders = [], picked = new Set(), anchor = null, history = [];
let filter = "all", view = "grid", play = "hover", query = "";
const drafts = new Map(); // path -> style
const saved = (f) => f.style || PLAIN;
const styleOf = (f) => drafts.get(f.path) || saved(f);
const byPath = (p) => folders.find((f) => f.path === p);
const chosen = () => folders.filter((f) => picked.has(f.path));
const shown = () => folders.filter((f) => {
  const s = styleOf(f);
  return (!query || f.name.toLowerCase().includes(query)) &&
    (filter === "all" || (filter === "marked" ? s.mark !== "none" : !!s.color));
});

// --- drawing ----------------------------------------------------------------------
const fmt = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });
function drawFolders() {
  const list = shown();
  $("folders").className = view;
  $("folders").innerHTML = list.map((f) => {
    const s = styleOf(f), why = f.blocked || "";
    return `<button type="button" class="item${why ? " blocked" : ""}" data-p="${esc(f.path)}" aria-pressed="${picked.has(f.path)}" title="${esc(why || s.note || f.name)}">` +
      folderHTML(s, play === "always" ? "go" : "") + `<span class="name">${esc(f.name)}</span>` +
      `<small class="when">${f.modified ? fmt.format(f.modified) : ""}</small>` +
      (why ? `<small class="why">Can't be styled</small>` : "") +
      (drafts.has(f.path) ? `<span class="dot" title="Not applied yet"></span>` : "") + `</button>`;
  }).join("");
  $("empty").hidden = list.length > 0;
  $("empty").textContent = folders.length ? "No folder matches. Clear the search or show all." : "There are no folders in this location. Choose another one.";
}
const itemEl = (path) => [...document.querySelectorAll(".item")].find((e) => e.dataset.p === path);

function drawPanel(pourFrom) {
  const sel = chosen(), f = sel[0], s = f ? styleOf(f) : PLAIN;
  $("panel").classList.toggle("idle", !f);
  $("hero").innerHTML = folderHTML(s, play === "off" ? "" : "go");
  if (pourFrom) pour($("hero").firstChild, pourFrom, s);
  document.documentElement.style.setProperty("--pick", s.color || WINDOWS_YELLOW);
  $("who").textContent = !f ? "Pick a folder" : sel.length > 1 ? `${sel.length} folders` : f.name;
  $("state").textContent = !f ? "Hold Ctrl to pick several" : sel.length > 1 ? "Changes go to all of them" :
    drafts.has(f.path) ? "Changed, not applied yet" : f.applied ? "Applied" : f.ownIcon ? "Has its own icon already" : "Not styled yet";
  const press = (box, value) => { for (const b of $(box).children) b.setAttribute("aria-pressed", String(b.dataset.v === String(value))); };
  const known = !s.color || COLORS.some(([, c]) => c === s.color);
  press("colors", known ? s.color || "" : "own"); press("marks", s.mark); press("markcolors", s.markColor);
  press("symbols", s.symbol); press("anims", s.anim);
  $("markcolors").hidden = s.mark === "none";
  if (document.activeElement !== $("note")) $("note").value = s.note;
  $("sizes").replaceChildren(...[[16, "Details"], [32, "Tiles"], [48, "Medium"], [96, "Large"]].map(([size, name]) => {
    const box = document.createElement("span"), cv = drawIcon(size, s);
    cv.style.width = size + "px"; box.append(cv, name); return box;
  }));
  $("open").disabled = sel.length !== 1;
  $("restore").disabled = !sel.some((x) => x.applied || drafts.has(x.path));
}

function drawBar() {
  const n = drafts.size;
  $("bar").hidden = !n;
  $("count").textContent = n === 1 ? "1 folder changed" : `${n} folders changed`;
  $("gitbox").hidden = ![...drafts].some(([p, s]) => byPath(p)?.git && (changesIcon(s) || s.note));
}
const drawAll = () => { drawFolders(); drawPanel(); drawBar(); };

// The new colour rises up the front of the folder like liquid.
function pour(el, from, to) {
  if (!el || (from.color || WINDOWS_YELLOW) === (to.color || WINDOWS_YELLOW)) return;
  const c = to.color || WINDOWS_YELLOW;
  el.style.transition = "none"; el.style.setProperty("--base", from.color || WINDOWS_YELLOW);
  el.style.setProperty("--c", c);
  el.classList.add("pouring");
  setTimeout(() => { el.style.setProperty("--base", c); el.classList.remove("pouring"); el.style.transition = ""; }, 800);
}

// --- editing ------------------------------------------------------------------------
function edit(change, targets = chosen()) {
  targets = targets.filter((f) => !f.blocked);
  if (!targets.length) return;
  history.push(new Map(drafts)); if (history.length > 100) history.shift();
  const before = new Map(targets.map((f) => [f.path, styleOf(f)]));
  targets.forEach((f, i) => {
    const next = { ...styleOf(f), ...(typeof change === "function" ? change(f, i) : change) };
    if (same(next, saved(f))) drafts.delete(f.path); else drafts.set(f.path, next);
  });
  drawFolders(); drawBar();
  drawPanel(chosen()[0] && before.get(chosen()[0].path));
  targets.forEach((f, i) => setTimeout(() => pour(itemEl(f.path)?.querySelector(".fold"), before.get(f.path), styleOf(f)), targets.length > 1 ? i * 45 : 0));
}

function pick(path, e) {
  const list = shown().map((f) => f.path);
  if (e?.shiftKey && anchor && list.includes(anchor)) {
    const [a, b] = [list.indexOf(anchor), list.indexOf(path)].sort((x, y) => x - y);
    picked = new Set(list.slice(a, b + 1).filter((p) => !byPath(p).blocked));
  } else if (e?.ctrlKey || e?.metaKey) {
    if (!picked.delete(path)) picked.add(path); anchor = path;
  } else { picked = new Set([path]); anchor = path; }
  for (const el of document.querySelectorAll(".item")) el.setAttribute("aria-pressed", String(picked.has(el.dataset.p)));
  drawPanel();
}

// --- messages -------------------------------------------------------------------------
let toastTimer;
function say(text) { $("toast").textContent = text; $("toast").classList.add("on"); clearTimeout(toastTimer); toastTimer = setTimeout(() => $("toast").classList.remove("on"), 5200); }
function ask(title, text, yes, items = []) {
  $("cf-title").textContent = title; $("cf-text").textContent = text; $("cf-yes").textContent = yes;
  $("cf-list").hidden = !items.length;
  $("cf-list").replaceChildren(...items.map((t) => { const li = document.createElement("li"); li.textContent = t; return li; }));
  $("confirm").showModal();
  return new Promise((done) => {
    const end = (v) => { $("confirm").close(); done(v); };
    $("cf-yes").onclick = () => end(true); $("cf-no").onclick = () => end(false); $("confirm").oncancel = () => done(false);
  });
}
const guard = (fn) => async (...a) => { try { await fn(...a); } catch (e) { say(e.message); } };
const summary = (res, done) => {
  const bad = res.filter((r) => !r.ok), good = res.length - bad.length;
  return (good ? `${done} ${good} folder${good === 1 ? "" : "s"}.` : "") + bad.slice(0, 3).map((r) => `\n${r.path.split(/[\\/]/).pop()}: ${r.error}`).join("");
};

// --- actions ---------------------------------------------------------------------------
async function go(path, keepPick) {
  const data = await api.list(path);
  if (path !== place?.path) { drafts.clear(); history = []; }
  place = data; folders = data.folders;
  picked = new Set(keepPick ? [...picked].filter(byPath) : []);
  if (!picked.size) { const f = folders.find((x) => x.style && !x.blocked) || folders.find((x) => !x.blocked); if (f) picked.add(anchor = f.path); }
  const sep = data.path.includes("\\") ? "\\" : "/", parts = data.path.split(sep).filter(Boolean);
  $("crumbs").innerHTML = parts.map((p, i) => {
    let full = parts.slice(0, i + 1).join(sep); if (sep === "/") full = "/" + full; else if (!i) full += sep;
    return `<button type="button" data-p="${esc(full)}">${esc(p)}</button>`;
  }).join("<span>›</span>");
  drawAll();
}

const apply = guard(async () => {
  const items = [...drafts].map(([path, style]) => ({ path, style, pixels: api.demo || !changesIcon(style) ? null : iconPixels(style) }));
  $("apply").disabled = true;
  try {
    const res = await api.apply(items, $("git").checked);
    for (const r of res) if (r.ok) drafts.delete(r.path);
    history = [];
    await go(place.path, true);
    say(summary(res, "Styled") + (api.demo ? "\nIn the real app, File Explorer changes now." : ""));
  } finally { $("apply").disabled = false; }
});

const restore = guard(async () => {
  const sel = chosen();
  const paths = sel.filter((f) => f.applied).map((f) => f.path);
  sel.forEach((f) => drafts.delete(f.path)); history = [];
  const res = paths.length ? await api.restore(paths) : [];
  await go(place.path, true);
  say(res.length ? summary(res, "Restored") : "Changes discarded.");
});

const restoreAll = guard(async () => {
  const paths = await api.changed();
  if (!paths.length) return say("No folder is styled, so there is nothing to restore.");
  if (!await ask("Restore every folder?", "Each folder goes back to how it was before Folder Studio touched it. Your files stay as they are.", "Restore all", paths)) return;
  const res = await api.restore(paths);
  drafts.clear(); history = [];
  await go(place.path, true); say(summary(res, "Restored"));
});

// Different colours for the picked folders, or for all when one or none is picked.
function rainbow() {
  const targets = (picked.size > 1 ? chosen() : shown()).filter((f) => !f.blocked);
  const wheel = ["#e5484d", "#f76b15", "#ffb01f", "#93c01f", "#2f9e5b", "#0fa394", "#38b2ec", "#3b63e6", "#7d55dd", "#ea4c9b"];
  edit((f, i) => ({ color: wheel[i % wheel.length] }), targets);
}

// --- choosing a location -------------------------------------------------------------------
let chAt = null;
const chGo = guard(async (path) => {
  const d = await api.list(path); chAt = d.path; $("ch-path").value = d.path;
  const row = (p, n) => `<li><button type="button" data-p="${esc(p)}">${esc(n)}</button></li>`;
  $("ch-list").innerHTML = (d.parent ? row(d.parent, "↑ Up one level") : "") + d.folders.map((f) => row(f.path, f.name)).join("");
});
$("choose").onclick = () => {
  $("ch-quick").innerHTML = info.places.map((p) => `<button type="button" data-p="${esc(p.path)}">${esc(p.name)}</button>`).join("");
  $("chooser").showModal(); chGo(place?.path || info.home);
};
$("chooser").onclick = (e) => { const b = e.target.closest("[data-p]"); if (b) chGo(b.dataset.p); };
$("ch-form").onsubmit = (e) => { e.preventDefault(); chGo($("ch-path").value.trim().replace(/^"|"$/g, "")); };
$("ch-cancel").onclick = () => $("chooser").close();
const leaveOk = async () => !drafts.size || ask("Leave without applying?", "Your changes here have not been applied to the folders yet.", "Leave");
const move = guard(async (path) => { if (path !== place?.path && await leaveOk()) await go(path); });
$("ch-ok").onclick = () => { $("chooser").close(); if (chAt) move(chAt); };
$("crumbs").onclick = (e) => { const b = e.target.closest("[data-p]"); if (b && !api.demo) move(b.dataset.p); };

// --- wiring ----------------------------------------------------------------------------------
const dot = ([name, c]) => `<button type="button" data-v="${c}" style="background:${c}" title="${name}" aria-label="${name}"></button>`;
$("colors").innerHTML = `<button type="button" class="win" data-v="" title="Windows yellow" aria-label="Windows yellow"></button>` + COLORS.map(dot).join("") +
  `<label class="own" data-v="own" title="Your own colour"><input type="color" id="own" aria-label="Your own colour" value="#c2185b"></label>`;
$("markcolors").innerHTML = MARK_COLORS.map(dot).join("");
const NO = "M5 12H19";
$("marks").innerHTML = Object.entries(MARKS).map(([k, [n, d]]) => `<button type="button" data-v="${k}" title="${n}" aria-label="${n}">` +
  (d ? `<svg viewBox="140 80 100 116"><path d="${d}"/></svg>` : `<svg viewBox="0 0 24 24" style="stroke:currentColor"><path d="${NO}"/></svg>`) + `</button>`).join("");
$("symbols").innerHTML = Object.entries(SYMBOLS).map(([k, [n, d]]) => `<button type="button" data-v="${k}" title="${n}" aria-label="${n}"><svg viewBox="0 0 24 24"><path d="${d || NO}"/></svg></button>`).join("");
$("anims").innerHTML = Object.entries(ANIMS).map(([k, [n, d]]) => `<button type="button" data-v="${k}" title="${d}">${n}</button>`).join("");
const onPick = (box, key) => { $(box).onclick = (e) => { const b = e.target.closest("button[data-v]"); if (b) edit({ [key]: b.dataset.v || null }); }; };
onPick("colors", "color"); onPick("marks", "mark"); onPick("markcolors", "markColor"); onPick("symbols", "symbol"); onPick("anims", "anim");
$("own").onchange = (e) => edit({ color: e.target.value });
$("note").onchange = (e) => edit({ note: e.target.value.trim() });

$("folders").onclick = (e) => { const b = e.target.closest(".item"); if (b) byPath(b.dataset.p).blocked ? say(byPath(b.dataset.p).blocked) : pick(b.dataset.p, e); };
$("folders").ondblclick = (e) => { const b = e.target.closest(".item"); if (b) openIt(b.dataset.p); };
const openIt = guard((p) => api.open(p));
for (const [on, off] of [["pointerover", "pointerout"], ["focusin", "focusout"]]) {
  $("folders").addEventListener(on, (e) => play === "hover" && e.target.closest(".item")?.querySelector(".fold").classList.add("go"));
  $("folders").addEventListener(off, (e) => { const b = e.target.closest(".item"); if (play === "hover" && b && !b.contains(e.relatedTarget)) b.querySelector(".fold").classList.remove("go"); });
}
const seg = (box, set) => { $(box).onclick = (e) => { const b = e.target.closest("button"); if (!b) return; for (const x of $(box).children) x.setAttribute("aria-pressed", String(x === b)); set(b.dataset.v); drawFolders(); }; };
seg("filter", (v) => (filter = v)); seg("view", (v) => (view = v));
$("play").onchange = (e) => { play = e.target.value; drawFolders(); drawPanel(); };
$("search").oninput = (e) => { query = e.target.value.trim().toLowerCase(); drawFolders(); };
$("rainbow").onclick = rainbow;
$("open").onclick = () => openIt([...picked][0]);
$("restore").onclick = restore; $("undo-all").onclick = restoreAll; $("apply").onclick = apply;
$("discard").onclick = () => { history.push(new Map(drafts)); drafts.clear(); drawAll(); };
const undo = () => { const h = history.pop(); if (!h) return; drafts.clear(); h.forEach((v, k) => drafts.set(k, v)); drawAll(); };
$("undo").onclick = undo;
addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey) || /^(INPUT|SELECT)$/.test(e.target.tagName) || document.querySelector("dialog[open]")) return;
  if (e.key === "z") { e.preventDefault(); undo(); }
  if (e.key === "a") { e.preventDefault(); picked = new Set(shown().filter((f) => !f.blocked).map((f) => f.path)); drawAll(); }
});
addEventListener("beforeunload", (e) => { if (drafts.size && !api.demo) e.preventDefault(); });

guard(async () => {
  $("demo-note").hidden = !api.demo;
  if (api.demo) $("choose").hidden = $("open").hidden = true;
  info = await api.info();
  if (info.start || api.demo) {
    await go(info.start || info.home);
    if (api.demo) { pick(folders.find((f) => f.name === "CLIENT WEBSITE").path); }
  } else { drawAll(); $("empty").textContent = "Choose the folder that holds your project folders."; $("choose").click(); }
})();
}
