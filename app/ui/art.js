// The folder drawing. One set of shapes feeds both the animated folders on
// screen and the still icons that File Explorer shows, so they always match.

const COLORS = [
  ["Red", "#e5484d"], ["Orange", "#f76b15"], ["Marigold", "#ffb01f"], ["Lime", "#93c01f"],
  ["Green", "#2f9e5b"], ["Teal", "#0fa394"], ["Sky", "#38b2ec"], ["Blue", "#3b63e6"],
  ["Violet", "#7d55dd"], ["Pink", "#ea4c9b"], ["Brown", "#a56a43"], ["Slate", "#6a7482"],
  ["Black", "#30343b"], ["Silver", "#ccd1d8"],
];
const MARK_COLORS = [
  ["Red", "#e11d2e"], ["Gold", "#ffc400"], ["White", "#ffffff"],
  ["Green", "#12a150"], ["Blue", "#1f5bff"], ["Black", "#1c1e22"],
];
const WINDOWS_YELLOW = "#f8c63c";

const SHAPE = {
  back: "M16 68Q16 48 36 48H92Q101 48 107 54L119 66Q124 70 131 70H220Q240 70 240 90V196Q240 212 224 212H32Q16 212 16 196Z",
  paper: "M32 88Q32 79 41 79H215Q224 79 224 88V190H32Z",
  front: "M16 108Q16 92 32 92H224Q240 92 240 108V196Q240 212 224 212H32Q16 212 16 196Z",
  wave: "M-256 30C-224 10-160 10-128 30S-32 50 0 30S96 10 128 30S224 50 256 30S352 10 384 30S480 50 512 30V330H-256Z",
};

// Each bookmark is drawn in a 256 box, already in place on the folder.
const MARKS = {
  none: ["No bookmark", ""],
  ribbon: ["Ribbon", "M170 82H210V172L190 154L170 172Z"],
  star: ["Star", "M190 102L202 129L231 132L209 151L216 180L190 165L164 180L171 151L149 132L178 129Z"],
  heart: ["Heart", "M190 180C158 158 150 144 150 130C150 104 182 100 190 122C198 100 230 104 230 130C230 144 222 158 190 180Z"],
  flag: ["Flag", "M158 100H168V104H228L212 126L228 148H168V188H158Z"],
  tick: ["Done tick", "M160 142L174 128L186 140L212 112L226 126L186 168Z"],
};

// Symbols are line drawings on a 24 grid.
const SYMBOLS = {
  none: ["No symbol", ""],
  code: ["Code", "M8 7L3 12L8 17M16 7L21 12L16 17M13.5 5L10.5 19"],
  book: ["Study", "M12 6C10 4.500 7 4 3 4.500V18.500C7 18 10 18.500 12 20C14 18.500 17 18 21 18.500V4.500C17 4 14 4.500 12 6ZM12 6V20"],
  work: ["Work", "M3 8H21V19H3ZM9 8V5H15V8M3 13H21"],
  shop: ["Shop", "M4 9H20L19 20H5ZM8.500 12V7A3.500 3.500 0 0 1 15.500 7V12"],
  health: ["Health", "M9.500 4H14.500V9.500H20V14.500H14.500V20H9.500V14.500H4V9.500H9.500Z"],
  money: ["Money", "M6 4H18M6 8.500H18M6 4H9.500C15.500 4 15.500 13 9.500 13H6L15 20.500"],
  photo: ["Photos", "M3 7.500H7.500L9.500 5H14.500L16.500 7.500H21V19H3ZM12 9.700A3.300 3.300 0 1 0 12 16.300A3.300 3.300 0 1 0 12 9.700"],
  music: ["Music", "M9 17.500V5.500L19 3.500V15.500M9 17.500A2.700 2.700 0 1 1 6.300 14.800A2.700 2.700 0 0 1 9 17.500M19 15.500A2.700 2.700 0 1 1 16.300 12.800A2.700 2.700 0 0 1 19 15.500"],
  voice: ["Voice", "M12 3.500A3 3 0 0 1 15 6.500V11.500A3 3 0 0 1 9 11.500V6.500A3 3 0 0 1 12 3.500M5.500 11.500A6.500 6.500 0 0 0 18.500 11.500M12 18V21"],
  idea: ["Idea", "M9 17C9 14.500 6 13.500 6 9.500A6 6 0 0 1 18 9.500C18 13.500 15 14.500 15 17ZM9.500 20.500H14.500"],
  lock: ["Private", "M5 11H19V20H5ZM8 11V8A4 4 0 0 1 16 8V11"],
};

const ANIMS = {
  open: ["Open", "The flap opens and papers rise"],
  bounce: ["Bounce", "Hops up and lands softly"],
  sway: ["Sway", "Rocks from side to side"],
  breathe: ["Breathe", "Slowly grows and settles"],
  shine: ["Shine", "Light sweeps across the front"],
  rainbow: ["Rainbow", "Runs through every colour"],
  none: ["Still", "Never moves"],
};

const PLAIN = { color: null, mark: "none", markColor: "#e11d2e", symbol: "none", anim: "open", note: "" };

// --- colour helpers ---------------------------------------------------------
const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const hex = (a) => "#" + a.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
const mix = (a, b, share) => { const x = rgb(a), y = rgb(b); return hex(x.map((v, i) => v * share + y[i] * (1 - share))); };
const light = (h) => { const [r, g, b] = rgb(h); return (r * 299 + g * 587 + b * 114) / 1000; };
const symbolInk = (c) => (light(c) > 150 ? mix(c, "#000000", 0.45) : "#ffffff");
const markEdge = (m) => (light(m) > 225 ? "#8a9099" : "#ffffff");

// --- on screen: four stacked layers so the front flap can tilt open ----------
function folderHTML(style, extra = "") {
  const c = style.color || WINDOWS_YELLOW;
  const svg = (cls, body) => `<svg class="${cls}" viewBox="0 0 256 256" aria-hidden="true">${body}</svg>`;
  const sym = SYMBOLS[style.symbol]?.[1];
  const mark = MARKS[style.mark]?.[1];
  return `<span class="fold ${extra}" data-anim="${style.anim}" style="--c:${c};--base:${c};--m:${style.markColor};--e:${markEdge(style.markColor)};--ink:${symbolInk(c)}">` +
    svg("back", `<path d="${SHAPE.back}"/>`) +
    svg("paper p2", `<path d="${SHAPE.paper}"/>`) +
    svg("paper p1", `<path d="${SHAPE.paper}"/>`) +
    svg("front", `<path class="flap" d="${SHAPE.front}"/>` +
      `<g clip-path="url(#clip-front)"><path class="pour" d="${SHAPE.wave}"/></g>` +
      `<path d="${SHAPE.front}" fill="url(#sheen)"/>` +
      `<g clip-path="url(#clip-front)"><path class="glint" d="M-90 80H-40L-90 220H-140Z"/></g>` +
      (sym ? `<path class="sym" transform="translate(40 112) scale(3.300)" d="${sym}"/>` : "") +
      (mark ? `<path class="mark" d="${mark}"/>` : "")) +
    `</span>`;
}

// --- still icons for File Explorer -------------------------------------------
const ICON_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 256];

function drawIcon(size, style) {
  const cv = document.createElement("canvas");
  cv.width = cv.height = size;
  const g = cv.getContext("2d");
  if (size < 32) drawSmall(g, size, style); else drawLarge(g, size, style);
  return cv;
}

function drawLarge(g, size, style) {
  const c = style.color || WINDOWS_YELLOW;
  // Fill the icon box a little more than the on-screen drawing does.
  const k = (size / 256) * 1.09;
  g.setTransform(k, 0, 0, k, size / 2 - 128 * k, size / 2 - 130 * k);
  g.fillStyle = mix(c, "#000000", 0.74); g.fill(new Path2D(SHAPE.back));
  g.fillStyle = "#ffffff"; g.fill(new Path2D(SHAPE.paper));
  const front = new Path2D(SHAPE.front);
  g.fillStyle = c; g.fill(front);
  const sheen = g.createLinearGradient(0, 92, 0, 212);
  sheen.addColorStop(0, "rgba(255,255,255,.34)"); sheen.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = sheen; g.fill(front);
  const sym = SYMBOLS[style.symbol]?.[1];
  if (sym) {
    g.save(); g.translate(40, 112); g.scale(3.3, 3.3);
    g.strokeStyle = symbolInk(c); g.lineWidth = size < 64 ? 2.8 : 2.1; g.lineCap = g.lineJoin = "round";
    g.stroke(new Path2D(sym)); g.restore();
  }
  const mark = MARKS[style.mark]?.[1];
  if (mark) {
    const p = new Path2D(mark);
    g.lineJoin = "round"; g.lineWidth = Math.max(8, 330 / size);
    g.strokeStyle = markEdge(style.markColor); g.stroke(p);
    g.fillStyle = style.markColor; g.fill(p);
  }
}

// Details view draws icons 16 to 24 pixels wide, where the large drawing turns
// to mush. This version is laid out on whole pixels with an oversized bookmark.
function drawSmall(g, s, style) {
  const c = style.color || WINDOWS_YELLOW, u = s / 16, r = (v) => Math.round(v * u);
  const box = (x, y, w, h, rad, fill) => { g.fillStyle = fill; g.beginPath(); g.roundRect(x, y, w, h, rad); g.fill(); };
  const x0 = r(0.6), x1 = s - x0, bottom = r(14), dark = mix(c, "#000000", 0.74);
  box(x0, r(2), r(6.5), r(5), u, dark);
  box(x0, r(3.4), x1 - x0, bottom - r(3.4), u, dark);
  box(x0 + 1, r(4.6), x1 - x0 - 2, r(3), 0, "#ffffff");
  box(x0, r(5.6), x1 - x0, bottom - r(5.6), u, c);
  const sheen = g.createLinearGradient(0, r(5.6), 0, bottom);
  sheen.addColorStop(0, "rgba(255,255,255,.34)"); sheen.addColorStop(1, "rgba(255,255,255,0)");
  box(x0, r(5.6), x1 - x0, bottom - r(5.6), u, sheen);
  if (style.mark === "none" || !MARKS[style.mark]) return;
  const edge = markEdge(style.markColor), m = style.markColor;
  if (style.mark === "ribbon") {
    const w = r(4), left = x1 - r(1.5) - w, top = r(3.4), end = r(12);
    const ribbon = (grow) => { g.beginPath(); g.moveTo(left - grow, top); g.lineTo(left + w + grow, top); g.lineTo(left + w + grow, end + grow); g.lineTo(left + w / 2, end - r(2) + grow); g.lineTo(left - grow, end + grow); g.closePath(); g.fill(); };
    g.fillStyle = edge; ribbon(1); g.fillStyle = m; ribbon(0);
    return;
  }
  // Other bookmarks: the same shape, enlarged into the bottom right corner.
  const k = (s / 256) * (style.mark === "flag" ? 1.45 : 1.8);
  g.save(); g.setTransform(k, 0, 0, k, s * 0.69 - 190 * k, s * 0.66 - 141 * k);
  const p = new Path2D(MARKS[style.mark][1]);
  g.lineJoin = "round"; g.lineWidth = 2 / k; g.strokeStyle = edge; g.stroke(p);
  g.fillStyle = m; g.fill(p); g.restore();
}

// Raw pixels for every size, as base64, ready for the server to pack as .ico.
function iconPixels(style) {
  const out = {};
  for (const s of ICON_SIZES) {
    const d = drawIcon(s, style).getContext("2d").getImageData(0, 0, s, s).data;
    let bin = "";
    for (let i = 0; i < d.length; i += 8192) bin += String.fromCharCode.apply(null, d.subarray(i, i + 8192));
    out[s] = btoa(bin);
  }
  return out;
}

const changesIcon = (st) => !!st.color || st.mark !== "none" || st.symbol !== "none";
