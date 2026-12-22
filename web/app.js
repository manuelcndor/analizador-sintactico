"use strict";
const $ = s => document.querySelector(s);
const EJEMPLOS = ["¿Qué quieres que compre Ana?", "La casa blanca de Juan es muy bonita.", "What do you think that Mary bought?",
  "John seems to be tired.", "Девочка, которую я видел, живёт в Москве.", "Читал ли ты эту книгу?"];
const COLOR = { "A": "azul", "A'": "rojo", "borde de fase": "rojo", "núcleo": "verde", "clítico": "ocre", "scrambling": "ocre", "extraposición": "ocre" };
const NOMBRE = { azul: "movimiento-A", rojo: "movimiento-A′", verde: "de núcleo", ocre: "clítico, scrambling o extraposición" };
const UPOS = ["ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ", "NOUN", "NUM", "PART", "PRON", "PROPN", "PUNCT", "SCONJ", "VERB", "X"];
let datos = null, sel = 0, teoria = "xbarra", paso = 0, mostrado = null, base = null, timer = null, preambulo = null, turno = 0;
let caja = { x: 0, y: 0, w: 100, h: 100 }, tam = { w: 100, h: 100 };

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const cur = () => datos.oraciones[sel][teoria];
const opciones = () => ({ etiquetas: $("#etiquetas").value, rasgos: $("#rasgos").checked, compacto: $("#compacto").checked,
  flex: teoria === "xbarra" && $("#flex").checked, sd: !$("#sn").checked, suj_interno: !$("#externo").checked });

async function pedir(ruta, cuerpo) {
  const r = await fetch(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || "Error del servidor");
  return d;
}
function estado(t, error) { $("#estado").textContent = t; $("#estado").className = error ? "error" : ""; }

async function analizar(ev) {
  ev?.preventDefault();
  parar();
  const texto = $("#texto").value.trim(), n = ++turno;
  if (!texto) return estado("Escribe una oración.", true);
  estado("Analizando… La primera oración de cada idioma tarda unos segundos porque se carga el modelo.");
  $("#analizar").disabled = true;
  try {
    const d = await pedir("/api/analizar", { texto, idioma: $("#idioma").value, opciones: opciones() });
    if (n !== turno) return;
    datos = d; sel = 0; estado("");
    $("#principal").hidden = false;
    lista(); irAlFinal("a la oración anterior");
  } catch (e) { if (n === turno) estado(e.message === "Failed to fetch" ? "No hay conexión con el servidor local. ¿Sigue abierto?" : e.message, true); }
  finally { $("#analizar").disabled = false; }
}
/* Cambiar una opción rehace los árboles desde la tabla de dependencias, sin volver a llamar al modelo. */
async function rehacer(motivo, mantener) {
  if (!datos) return;
  parar();
  const n = ++turno, p = paso, fin = paso === (cur().pasos?.length ?? 1) - 1;
  try {
    const nuevas = await Promise.all(datos.oraciones.map(async o => ({
      ...await pedir("/api/reanalizar", { tokens: o.tokens, idioma: o.idioma, opciones: opciones() }), oracion: o.oracion, notas: o.notas })));
    if (n !== turno) return;
    datos.oraciones = nuevas; estado("");
    const total = cur().pasos?.length ?? 1;
    paso = mantener && !fin ? Math.min(p, total - 1) : total - 1;
    base = mostrado && { codigo: mostrado, nombre: motivo };
    pintar(true);
  } catch (e) { if (n === turno) estado(e.message, true); }
}
function irAlFinal(motivo) {
  paso = (cur().pasos?.length ?? 1) - 1;
  base = mostrado && { codigo: mostrado, nombre: motivo };
  pintar(true);
}
function lista() {
  const n = $("#oraciones");
  n.hidden = datos.oraciones.length < 2;
  n.innerHTML = datos.oraciones.map((o, i) => `<button data-i="${i}" aria-current="${i === sel}">${esc(o.oracion)}</button>`).join("");
}

/* ---------- pintar ---------- */
function pintar(encajar) {
  const o = datos.oraciones[sel], c = cur();
  document.querySelectorAll("[data-teoria]").forEach(b => b.setAttribute("aria-selected", b.dataset.teoria === teoria));
  document.querySelectorAll(".solo-x").forEach(e => e.hidden = teoria !== "xbarra");
  document.querySelectorAll(".solo-x").forEach(e => e.style.display = teoria === "xbarra" ? "" : "none");
  $("#avisos").innerHTML = (c.error ? [c.error] : c.avisos).map(a => `<p>${esc(a)}</p>`).join("");
  tabla(o);
  if (c.error) { $("#lienzo").innerHTML = ""; $("#latex").textContent = ""; return; }
  const s = c.pasos[paso], total = c.pasos.length;
  $("#rango").max = total - 1; $("#rango").value = paso;
  $("#ant").disabled = paso === 0; $("#sig").disabled = paso === total - 1;
  $("#op").textContent = s.op; $("#cuenta").textContent = `Paso ${paso + 1} de ${total}`; $("#desc").textContent = s.desc;
  dibujar(s, encajar);
  codigo(s.latex);
  const vistos = [...new Set(s.movs.map(m => COLOR[m.tipo]))];
  $("#leyenda").innerHTML = vistos.map(k => `<i style="color:var(--${k})">${NOMBRE[k]}</i>`).join("");
  $("#concuerda").innerHTML = c.concuerda.length ? "<ul>" + c.concuerda.map(a =>
    `<li>${esc(a.sonda)} → <em>${esc(a.meta)}</em>: ${esc(a.phi)}, caso ${esc(a.caso)}</li>`).join("") + "</ul>" : "Sin relaciones de concordancia.";
  $("#tnum").textContent = teoria === "minimista" ? "Numeración" : "Núcleos";
  $("#numeracion").innerHTML = "{ " + c.numeracion.map(n => `<em>${esc(n.forma)}</em><sub>${esc(n.cat)}</sub>`).join(", ") + " }";
  $("#fases").textContent = teoria === "minimista" && c.fases.length ? "Fases: " + c.fases.map(f => f.fase).join(" → ") : "";
  $("#corchetes").textContent = c.corchetes;
}

/* ---------- comparación de código ---------- */
function diferencias(a, b) {   // subsecuencia común más larga, sin contar la sangría
  const A = a.map(x => x.trim()), B = b.map(x => x.trim()), n = A.length, m = B.length;
  const L = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const r = []; let i = 0, j = 0;
  while (i < n || j < m) {
    if (i < n && j < m && A[i] === B[j]) { r.push(["", b[j]]); i++; j++; }
    else if (i < n && (j === m || L[i + 1][j] >= L[i][j + 1])) r.push(["menos", a[i++]]);
    else r.push(["mas", b[j++]]);
  }
  return r;
}
function codigo(tex) {
  mostrado = tex;
  const lin = tex.split("\n"), caj = $("#latex");
  if (!$("#cambios").checked || !base) {
    $("#resumen").textContent = `${lin.length} líneas`;
    caj.innerHTML = lin.map(l => `<div>${esc(l)}</div>`).join("");
    return;
  }
  const d = diferencias(base.codigo.split("\n"), lin);
  const mas = d.filter(x => x[0] === "mas").length, menos = d.filter(x => x[0] === "menos").length;
  $("#resumen").textContent = mas + menos ? `+${mas} −${menos} respecto ${base.nombre}` : `Sin cambios respecto ${base.nombre}`;
  caj.innerHTML = d.map(([k, l]) => `<div class="${k}">${esc(l) || " "}</div>`).join("");
  const pr = caj.querySelector(".mas,.menos");
  caj.scrollTop = pr ? Math.max(0, pr.offsetTop - caj.offsetTop - 60) : 0;
}

/* ---------- árbol en SVG ---------- */
const lienzoTxt = document.createElement("canvas").getContext("2d");
const SERIF = 'Charter,"Iowan Old Style","Palatino Linotype",Georgia,serif';
const ancho = (t, f) => { lienzoTxt.font = f; return lienzoTxt.measureText(t).width; };
const corta = t => t.length > 26 ? t.slice(0, 24) + "…" : t;

function medir(n) {
  n.chicas = [...(n.amalgama ? [n.amalgama] : []), ...(n.rasgos || [])];
  n.hoja = n.hijos.length ? "" : corta(n.term || "");
  n.alto = 20 + n.chicas.length * 13;
  const propio = Math.max(ancho(n.et, `600 16px ${SERIF}`) + (n.idx ? 9 : 0), ...n.chicas.map(c => ancho(c, `11px ${SERIF}`)),
    n.hoja ? ancho(n.hoja, `italic 17px ${SERIF}`) + (n.mudo && !n.huella ? 14 : 0) : 0) + 22;
  n.hijos.forEach(medir);
  n.wh = n.hijos.reduce((a, h) => a + h.w, 0);
  n.w = Math.max(propio, n.wh);
}
function colocar(n, x, y) {
  n.y = y;
  let cx = x + (n.w - n.wh) / 2;
  for (const h of n.hijos) { colocar(h, cx, y + n.alto + 34); cx += h.w; }
  n.x = n.hijos.length ? (n.hijos[0].x + n.hijos.at(-1).x) / 2 : x + n.w / 2;
  n.fondo = n.hijos.length ? Math.max(...n.hijos.map(h => h.fondo)) : y + n.alto + (n.hoja ? 44 : 0);
}
function dibujar(s, encajar) {
  const a = structuredClone(s.arbol), por = {}; let g = "";
  medir(a); colocar(a, 0, 20);
  const rec = n => {
    por[n.id] = n;
    for (const h of n.hijos) { g += `<line x1="${n.x}" y1="${n.y + n.alto - 12}" x2="${h.x}" y2="${h.y - 15}" class="r"/>`; rec(h); }
    g += `<text x="${n.x}" y="${n.y}" class="e${n.mudo ? " m" : ""}">${esc(n.et)}${n.idx && !n.huella ? `<tspan class="i" dy="4">${n.idx}</tspan>` : ""}</text>`;
    n.chicas.forEach((c, k) => g += `<text x="${n.x}" y="${n.y + 14 + k * 13}" class="c">${esc(c)}</text>`);
    if (n.hoja) {
      const y = n.y + n.alto - 12;
      g += `<line x1="${n.x}" y1="${y}" x2="${n.x}" y2="${y + 14}" class="r"/>`;
      g += n.huella ? `<text x="${n.x}" y="${y + 32}" class="h m">t<tspan class="i" dy="4">${n.idx || ""}</tspan></text>`
        : `<text x="${n.x}" y="${y + 32}" class="h${n.mudo ? " m" : n.nulo ? " n" : ""}">${n.mudo ? "⟨" : ""}<tspan${n.mudo ? ' text-decoration="line-through"' : ""}>${esc(n.hoja)}</tspan>${n.mudo ? "⟩" : ""}<title>${esc(n.term)}</title></text>`;
    }
  };
  rec(a);
  let bajo = a.fondo, izq = 0;
  for (const m of s.movs) {
    const d = por[m.de], h = por[m.a];
    if (!d || !h) continue;
    const y1 = d.fondo - 4, x2 = h.x - 6, y2 = h.hijos.length ? h.fondo + 2 : h.fondo - 4;
    const hondo = Math.max(y1, y2) + 26 + Math.min(120, Math.abs(d.x - x2) * .16);
    g += `<path class="f" style="stroke:var(--${COLOR[m.tipo]})" marker-end="url(#p-${COLOR[m.tipo]})" d="M${d.x} ${y1}C${d.x} ${hondo},${x2} ${hondo},${x2} ${y2}"><title>${esc(m.texto)}: ${esc(m.tipo)}</title></path>`;
    bajo = Math.max(bajo, hondo); izq = Math.min(izq, x2 - 10);
  }
  tam = { x: izq - 16, y: -8, w: a.w - izq + 32, h: bajo + 24 };
  const punta = Object.keys(NOMBRE).map(k => `<marker id="p-${k}" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 8 4 0 8z" style="fill:var(--${k})"/></marker>`).join("");
  const est = `.e{font:600 16px ${SERIF};text-anchor:middle;fill:var(--tinta)}.h{font:italic 17px ${SERIF};text-anchor:middle;fill:var(--tinta)}.n{font-style:normal;fill:var(--gris)}.m{fill:var(--gris)}.c{font:11px ${SERIF};text-anchor:middle;fill:var(--gris)}.i{font:italic 11px ${SERIF}}.r{stroke:var(--gris);stroke-width:1}.f{fill:none;stroke-width:1.6;stroke-dasharray:5 4}`;
  $("#lienzo").innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(cur().corchetes)}"><style>${est}</style><defs>${punta}</defs>${g}</svg>`;
  if (encajar || !timerManual) ajustar(); else ver();
}
let timerManual = false;   // el usuario movió o amplió el árbol: se respeta su encuadre
function ver() { $("#lienzo svg")?.setAttribute("viewBox", `${caja.x} ${caja.y} ${caja.w} ${caja.h}`); }
function ajustar() {
  timerManual = false;
  const r = $("#lienzo").getBoundingClientRect(), w = Math.max(tam.w, r.width / 1.25), h = Math.max(tam.h, r.height / 1.25);
  caja = { x: tam.x - (w - tam.w) / 2, y: tam.y, w, h };
  ver();
}
$("#lienzo").addEventListener("wheel", e => {
  e.preventDefault(); timerManual = true;
  const r = $("#lienzo").getBoundingClientRect(), k = Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * .004);
  const esc_ = Math.max(caja.w / r.width, caja.h / r.height);
  const px = caja.x + caja.w / 2 + (e.clientX - r.left - r.width / 2) * esc_, py = caja.y + caja.h / 2 + (e.clientY - r.top - r.height / 2) * esc_;
  if (caja.w * k < 80 || caja.w * k > 20000) return;
  caja = { x: px - (px - caja.x) * k, y: py - (py - caja.y) * k, w: caja.w * k, h: caja.h * k }; ver();
}, { passive: false });
let arr = null;
$("#lienzo").addEventListener("pointerdown", e => { arr = { x: e.clientX, y: e.clientY, c: { ...caja } }; e.currentTarget.setPointerCapture(e.pointerId); });
$("#lienzo").addEventListener("pointermove", e => {
  if (!arr) return;
  timerManual = true;
  const r = $("#lienzo").getBoundingClientRect(), k = Math.max(arr.c.w / r.width, arr.c.h / r.height);
  caja = { ...arr.c, x: arr.c.x - (e.clientX - arr.x) * k, y: arr.c.y - (e.clientY - arr.y) * k }; ver();
});
for (const ev of ["pointerup", "pointercancel"]) $("#lienzo").addEventListener(ev, () => arr = null);

/* ---------- derivación ---------- */
function irA(n) {
  const c = datos && cur();
  if (!c?.pasos) return;
  paso = Math.max(0, Math.min(c.pasos.length - 1, n));
  base = paso ? { codigo: c.pasos[paso - 1].latex, nombre: `al paso ${paso}` } : null;
  pintar();
}
function parar() { clearInterval(timer); timer = null; $("#play").textContent = "Reproducir"; }
$("#play").onclick = () => {
  if (timer) return parar();
  if (!cur().pasos) return;
  if (paso === cur().pasos.length - 1) irA(0);
  $("#play").textContent = "Pausar";
  timer = setInterval(() => { irA(paso + 1); if (paso === cur().pasos.length - 1) parar(); }, 1600);
};
$("#ant").onclick = () => { parar(); irA(paso - 1); };
$("#sig").onclick = () => { parar(); irA(paso + 1); };
$("#rango").oninput = e => { parar(); irA(+e.target.value); };
document.addEventListener("keydown", e => {
  if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) || !datos || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "ArrowLeft") { parar(); irA(paso - 1); } else if (e.key === "ArrowRight") { parar(); irA(paso + 1); }
});

/* ---------- tabla de dependencias ---------- */
function tabla(o) {
  $("#ud tbody").innerHTML = o.tokens.map(t => `<tr data-id="${t.id}"><td>${t.id}</td><td><em>${esc(t.forma)}</em></td><td>${esc(t.lema)}</td>
    <td><select data-k="upos" aria-label="Categoría de ${esc(t.forma)}">${[...new Set([t.upos, ...UPOS])].map(u => `<option${u === t.upos ? " selected" : ""}>${esc(u)}</option>`).join("")}</select></td>
    <td><select data-k="cabeza" aria-label="Cabeza de ${esc(t.forma)}"><option value="0">raíz</option>${o.tokens.filter(k => k.id !== t.id).map(k => `<option value="${k.id}"${k.id === t.cabeza ? " selected" : ""}>${k.id} ${esc(k.forma)}</option>`).join("")}</select></td>
    <td><input data-k="rel" aria-label="Relación de ${esc(t.forma)}" value="${esc(t.rel)}"></td><td>${esc(Object.entries(t.feats).map(([a, b]) => `${a}=${b}`).join(", "))}</td></tr>`).join("");
  $("#notas").textContent = o.notas?.length ? "Correcciones automáticas: " + o.notas.join("; ") + "." : "";
}
$("#reanalizar").onclick = async () => {
  parar();
  const o = datos.oraciones[sel], tokens = o.tokens.map(t => {
    const f = $(`#ud tr[data-id="${t.id}"]`), v = k => f.querySelector(`[data-k=${k}]`).value;
    return { ...t, upos: v("upos"), cabeza: +v("cabeza"), rel: v("rel").trim() || "dep" };
  });
  const i = sel;
  try {
    const r = await pedir("/api/reanalizar", { tokens, idioma: o.idioma, opciones: opciones() });
    datos.oraciones[i] = { ...r, oracion: o.oracion }; estado("");
    irAlFinal("al análisis anterior"); window.scrollTo({ top: 0 });
  } catch (e) { estado(e.message, true); window.scrollTo({ top: 0 }); }
};

/* ---------- exportar ---------- */
function bajar(nombre, txt, tipo) {
  if (window.pywebview?.api) return window.pywebview.api.guardar(nombre, txt).catch(e => estado("No se pudo guardar: " + e.message, true));
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([txt], { type: tipo })); a.download = nombre; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
async function copiar(b, t) {
  const antes = b.textContent;
  try { await (window.pywebview?.api ? window.pywebview.api.copiar(t) : navigator.clipboard.writeText(t)); b.textContent = "Copiado"; } catch { b.textContent = "No se pudo copiar"; }
  setTimeout(() => b.textContent = antes, 1400);
}
$("#copiar").onclick = e => copiar(e.target, mostrado);
$("#copiarc").onclick = e => copiar(e.target, cur().corchetes);
$("#tex").onclick = async () => {
  preambulo ??= await (await fetch("/api/preambulo")).json();
  bajar("arbol.tex", preambulo.preambulo + mostrado + preambulo.cierre, "text/x-tex");
};
$("#svg").onclick = () => {
  const s = $("#lienzo svg").cloneNode(true), css = getComputedStyle(document.documentElement);
  s.setAttribute("viewBox", `${tam.x} ${tam.y} ${tam.w} ${tam.h}`); s.setAttribute("width", tam.w); s.setAttribute("height", tam.h);
  bajar("arbol.svg", s.outerHTML.replace(/var\(--(\w+)\)/g, (_, k) => css.getPropertyValue("--" + k).trim()), "image/svg+xml");
};

/* ---------- controles ---------- */
$("#form").onsubmit = analizar;
$("#ajustar").onclick = ajustar;
$("#cambios").onchange = () => codigo(mostrado);
$("#etiquetas").onchange = $("#rasgos").onchange = $("#compacto").onchange = $("#flex").onchange = $("#sn").onchange = $("#externo").onchange =
  () => rehacer("a la vista anterior", true);
document.querySelectorAll("[data-teoria]").forEach(b => b.onclick = () => {
  if (teoria === b.dataset.teoria) return;
  parar();
  const antes = teoria === "xbarra" ? "a X-barra" : "al minimismo"; teoria = b.dataset.teoria;
  irAlFinal(antes);
});
$("#oraciones").onclick = e => { const b = e.target.closest("button"); if (b) { parar(); sel = +b.dataset.i; lista(); irAlFinal("a la oración anterior"); } };
$("#ejemplos").innerHTML = EJEMPLOS.map(e => `<button type="button">${esc(e)}</button>`).join("");
$("#ejemplos").onclick = e => { const b = e.target.closest("button"); if (b) { $("#texto").value = b.textContent; $("#idioma").value = ""; analizar(); } };
new ResizeObserver(() => { if (datos && !timerManual) ajustar(); }).observe($("#lienzo"));
analizar();
