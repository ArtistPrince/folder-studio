// Sample folders for trying the app without a PC behind it. Nothing is saved to disk.
const demoApi = (() => {
  const st = (o) => ({ ...PLAIN, ...o });
  const start = [
    ["BUDGET 2027", st({ color: "#2f9e5b", symbol: "money", mark: "star", markColor: "#ffc400" })],
    ["CAFE MENU APP", st({ color: "#f76b15", symbol: "shop", mark: "ribbon", markColor: "#1f5bff" })],
    ["CLIENT WEBSITE", st({ color: "#3b63e6", symbol: "code", mark: "ribbon", markColor: "#ffc400", note: "Demo on Friday" })],
    ["CLINIC PORTAL", st({ color: "#0fa394", symbol: "health", anim: "breathe" })],
    ["EXAM NOTES", st({ color: "#e5484d", symbol: "book", mark: "ribbon", markColor: "#ffc400" })],
    ["GAME JAM", st({ color: "#7d55dd", anim: "rainbow" })],
    ["GUITAR COVERS", st({ color: "#ea4c9b", symbol: "music", mark: "heart", markColor: "#e11d2e", anim: "sway" })],
    ["JOB APPLICATIONS", st({ color: "#30343b", symbol: "work", mark: "flag", markColor: "#e11d2e" })],
    ["OLD BACKUPS", st({ color: "#ccd1d8", anim: "none" })],
    ["PODCAST", st({ color: "#38b2ec", symbol: "voice", anim: "bounce" })],
    ["RECIPES", null], ["ROBOT ARM", null], ["TRAVEL PLANS", null],
    ["WEDDING PHOTOS", null], ["WORKSHOP", null],
  ];
  const root = "D:\\Projects", made = new Map();
  start.forEach(([n, s], i) => made.set(root + "\\" + n, { style: s, when: Date.now() - i * 7.3e7, git: /WEBSITE|APP|PORTAL/.test(n) }));
  try { for (const [p, s] of JSON.parse(localStorage.folderStudioDemo || "[]")) if (made.has(p)) made.get(p).style = s; } catch {}
  const keep = () => { try { localStorage.folderStudioDemo = JSON.stringify([...made].map(([p, r]) => [p, r.style])); } catch {} };
  return {
    demo: true,
    async info() { return { home: root, places: [{ name: "Projects", path: root }] }; },
    async list() {
      return { path: root, parent: null, folders: [...made].map(([path, r]) => ({ path, name: path.split("\\").pop(), modified: r.when, git: r.git, style: r.style, applied: !!r.style })) };
    },
    async apply(items) { for (const i of items) made.get(i.path).style = i.style; keep(); return items.map((i) => ({ path: i.path, ok: true })); },
    async restore(paths) { for (const p of paths) made.get(p).style = null; keep(); return paths.map((path) => ({ path, ok: true })); },
    async changed() { return [...made].filter(([, r]) => r.style).map(([path]) => path); },
    async open() { throw new Error("The demo has no real folders to open."); },
  };
})();
// The website shows this page inside its own dark window.
if (new URLSearchParams(location.search).get("theme") === "dark") document.documentElement.dataset.theme = "dark";
