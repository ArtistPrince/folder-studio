// The folders on this page are drawn by the app's own art.js.
{
const $ = (id) => document.getElementById(id);
const st = (o) => ({ ...PLAIN, ...o });
const calm = matchMedia("(prefers-reduced-motion: reduce)");

// --- folders --------------------------------------------------------------------
$("marks-art").innerHTML = [["#e5484d", "ribbon", "#ffc400"], ["#2f9e5b", "star", "#ffc400"], ["#3b63e6", "heart", "#e11d2e"], ["#30343b", "flag", "#e11d2e"], ["#f76b15", "tick", "#ffffff"]]
  .map(([color, mark, markColor]) => folderHTML(st({ color, mark, markColor, anim: "breathe" }), "go")).join("");

const rows = [["Client website", "#3b63e6", "ribbon", "#ffc400"], ["Exam notes", "#e5484d", "ribbon", "#ffc400"], ["Guitar covers", "#ea4c9b", "heart", "#e11d2e"], ["Budget 2027", "#2f9e5b", "star", "#ffc400"], ["Recipes", null, "none", "#ffc400"]];
$("details-art").innerHTML = "<div><span></span><span>Name</span><span>Type</span><span>Size</span></div>";
rows.forEach(([name, color, mark, markColor], i) => {
  const row = document.createElement("div");
  if (!i) row.className = "sel";
  row.append(drawIcon(devicePixelRatio > 1 ? 40 : 20, st({ color, mark, markColor })));
  row.insertAdjacentHTML("beforeend", `<b>${name}</b><span>File folder</span><span></span>`);
  $("details-art").append(row);
});

const wheel = ["#e5484d", "#f76b15", "#ffb01f", "#2f9e5b", "#38b2ec", "#7d55dd"];
$("wheel-art").innerHTML = wheel.map(() => folderHTML(st({}))).join("");
let turn = 0;
$("wheel").onclick = () => {
  turn++;
  [...$("wheel-art").children].forEach((el, i) => setTimeout(() => {
    const c = wheel[(i + turn - 1) % wheel.length];
    el.style.setProperty("--c", c); el.classList.add("pouring");
    setTimeout(() => { el.style.setProperty("--base", c); el.classList.remove("pouring"); }, calm.matches ? 0 : 800);
  }, i * 60));
};

const cast = { open: ["#3b63e6", "code"], bounce: ["#38b2ec", "voice"], sway: ["#ea4c9b", "music"], breathe: ["#0fa394", "health"], shine: ["#f76b15", "shop"], rainbow: ["#7d55dd", "idea"] };
const act = (anim) => {
  const [color, symbol] = cast[anim];
  $("actor").innerHTML = folderHTML(st({ color, symbol, anim, mark: "ribbon", markColor: "#ffc400" }), "go");
  for (const b of $("moves").children) b.setAttribute("aria-pressed", String(b.dataset.v === anim));
};
$("moves").innerHTML = Object.keys(cast).map((k) => `<button type="button" class="pill" data-v="${k}">${ANIMS[k][0]}</button>`).join("");
$("moves").onclick = (e) => { const b = e.target.closest("button"); if (b) act(b.dataset.v); };
act("open");

$("before").innerHTML = folderHTML(st({}));
$("after").innerHTML = folderHTML(st({ color: "#3b63e6", symbol: "code", mark: "ribbon", markColor: "#ffc400" }), "go");
$("dial-folder").innerHTML = folderHTML(st({ color: "#e5484d", mark: "ribbon", markColor: "#ffc400" }), "go");
$("swatches").innerHTML = COLORS.slice(0, 10).map(([, c]) => `<i style="background:${c}"></i>`).join("");

for (const b of document.querySelectorAll(".glow")) {
  b.addEventListener("pointermove", (e) => { const r = b.getBoundingClientRect(); b.style.setProperty("--x", ((e.clientX - r.left) / r.width) * 100 + "%"); });
  b.addEventListener("pointerleave", () => b.style.removeProperty("--x"));
}

// --- the beam of light ------------------------------------------------------------
// A thin column that spreads out where it lands on the window. If WebGL is
// missing, the CSS gradient behind the canvas stays.
const cv = $("beam"), gl = cv.getContext("webgl", { antialias: false, alpha: false });
if (gl) {
  const make = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const prog = gl.createProgram();
  gl.attachShader(prog, make(gl.VERTEX_SHADER, "attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}"));
  gl.attachShader(prog, make(gl.FRAGMENT_SHADER, `precision highp float;
uniform vec2 size;uniform float t,scale,spot;
float h(vec2 p){p=fract(p*vec2(123.34,345.45));p+=dot(p,p+34.3);return fract(p.x*p.y);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float a=.5,v=0.;for(int i=0;i<4;i++){v+=a*n(p);p=p*2.03+7.1;a*=.5;}return v;}
void main(){
  vec2 px=gl_FragCoord.xy/scale;float w=size.x/scale;
  float dx=abs(px.x-w*spot),y=px.y;
  float smoke=fbm(px*.0055+vec2(0.,-t*.12)),fine=fbm(px*.02+vec2(t*.05,-t*.5));
  float core=3.2+520.*exp(-y/17.)+75.*exp(-y/62.);
  float edge=dx/core;
  float reach=1.-smoothstep(w*.2,w*.47,dx);
  float white=exp(-edge*edge*1.1)*reach;
  float halo=exp(-dx/(20.+150.*exp(-y/120.)))*(.55+.8*fine);
  float wide=exp(-dx/(w*.17))*exp(-y/210.)*smoke*1.5;
  float cloud=smoothstep(.45,.95,smoke)*exp(-dx/420.)*.28;
  vec3 c=vec3(.035,.039,.047);
  c+=vec3(.20,.25,1.)*halo*.95+vec3(.20,.27,.95)*wide+vec3(.30,.32,.55)*cloud;
  c+=vec3(.55,.35,.9)*exp(-edge*.9)*.35*reach;
  c=mix(c,vec3(1.),clamp(white,0.,1.));
  c+=(h(px+fract(t))-.5)*.025;
  gl_FragColor=vec4(c,1.);
}`));
  gl.linkProgram(prog);
  if (gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(gl.getAttribLocation(prog, "p"), 2, gl.FLOAT, false, 0, 0);
    const at = (n) => gl.getUniformLocation(prog, n), uSize = at("size"), uT = at("t"), uScale = at("scale"), uSpot = at("spot");
    let seen = true, frame = 0;
    const draw = (ms) => {
      frame = 0;
      gl.uniform2f(uSize, cv.width, cv.height); gl.uniform1f(uT, (ms / 1000) % 600);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (seen && !calm.matches) frame = requestAnimationFrame(draw);
    };
    const wake = () => { if (!frame) frame = requestAnimationFrame(draw); };
    const fit = () => {
      const k = Math.min(devicePixelRatio, 1.25);
      cv.width = cv.clientWidth * k; cv.height = cv.clientHeight * k;
      gl.viewport(0, 0, cv.width, cv.height); gl.uniform1f(uScale, k);
      gl.uniform1f(uSpot, cv.clientWidth < 760 ? 0.93 : 0.57); wake(); // beside the text on phones
    };
    new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) wake(); }).observe(cv);
    new ResizeObserver(fit).observe(cv);
    calm.addEventListener("change", wake);
    cv.classList.add("on");
  }
}
}
