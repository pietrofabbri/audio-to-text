// La mappa delle persone (dati da pannello/mappa.py). Canvas puro, nessuna
// libreria: la pagina cifrata non carica niente da fuori.
function sezioneMappa(D) {
  "use strict";
  var CHIARO = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
  var SCURO = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"];
  function esc(x) { return String(x).replace(/[&<>"]/g, function (c) {
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;"}[c]; }); }
  function crea(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function css(n) { return getComputedStyle(sec).getPropertyValue(n).trim(); }
  function data(iso) { var p = iso.split("-"); return Number(p[2]) + "/" + Number(p[1]); }

  var sec = crea("section");
  sec.id = "mappa";
  sec.appendChild(crea("div", "sec-head", "<h2>Mappa delle persone</h2><div class='sub'>tu al centro · più vicino = legame più stretto · stessa direzione = stesso mondo" + (D.ultimo ? " · registrazioni fino al " + data(D.ultimo) : "") + "</div>"));
  var barra = crea("div", "controls"); barra.style.margin = "0 0 8px";
  var modi = crea("div", "seg"); modi.setAttribute("role", "group"); modi.setAttribute("aria-label", "Vicinanza");
  var modo = "insieme", scelto = null, acceso = null;
  [["insieme", "Come la senti tu"], ["oss", "Solo registrazioni"]].forEach(function (m) {
    var b = crea("button", "", m[1]); b.setAttribute("aria-pressed", String(m[0] === modo));
    b.onclick = function () { modo = m[0]; modi.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); }); dettaglio(); tabella(); disegna(); };
    modi.appendChild(b);
  });
  barra.appendChild(modi);
  var viste = crea("div", "seg"), piatta = true; viste.setAttribute("role", "group"); viste.setAttribute("aria-label", "Vista");
  [[true, "Piatta"], [false, "3D"]].forEach(function (m) {
    var b = crea("button", "", m[1]); b.setAttribute("aria-pressed", String(m[0]));
    b.onclick = function () { piatta = m[0]; viste.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); }); dettaglio(); disegna(); };
    viste.appendChild(b);
  });
  barra.appendChild(viste); sec.appendChild(barra);

  var leg = crea("div", "legend");
  D.ambiti.forEach(function (a, i) {
    var b = crea("button", "", "<i></i>" + esc(a));
    b.style.cssText = "border:0;background:none;font:inherit;color:inherit;padding:4px 0;cursor:pointer";
    b.setAttribute("aria-pressed", "false");
    b.onclick = function () { acceso = acceso === i ? null : i;
      leg.querySelectorAll("button").forEach(function (x, k) { x.style.fontWeight = k === acceso ? 700 : 400; x.setAttribute("aria-pressed", String(k === acceso)); }); disegna(); };
    leg.appendChild(b);
  });
  sec.appendChild(leg);

  var tela = crea("canvas"); tela.style.cssText = "display:block;width:100%;touch-action:pan-y;cursor:grab";
  tela.setAttribute("role", "img"); tela.setAttribute("aria-label", "Grafo delle persone; gli stessi dati sono nella tabella sotto");
  sec.appendChild(tela);
  var info = crea("div", "note"); info.style.minHeight = "58px"; info.style.fontSize = "13px"; info.setAttribute("aria-live", "polite"); sec.appendChild(info);

  function colori() { return css("--bg") === "#121211" ? SCURO : CHIARO; }
  function primo(n) { var m = -1, k = -1; D.ambiti.forEach(function (a, i) { if ((n.ambiti[a] || 0) > m) { m = n.ambiti[a] || 0; k = i; } }); return m > 0 ? k : -1; }
  function vicinanza(n) { return modo === "insieme" && n.detta != null ? n.detta / 5 : n.oss; }
  function raggio(n) { var v = vicinanza(n); return v == null ? 1.1 : 0.28 + 0.72 * (1 - v); }
  function fonte(n) {
    if (n.proposta) return "proposta automatica";
    if (modo === "insieme" && n.detta != null) return n.ipotesi ? "ipotesi da confermare" : "detta da te";
    return n.oss != null ? "dalle registrazioni" : "non misurata";
  }
  function testoVic(n) { var v = vicinanza(n); return v == null ? "—" : (5 * v).toFixed(1).replace(".", ",") + " / 5"; }

  var giroX = -0.35, giroY = 0.5, punti = [];
  function proietta(v, r) {
    var x = v[0] * Math.cos(giroY) + v[2] * Math.sin(giroY), z = -v[0] * Math.sin(giroY) + v[2] * Math.cos(giroY);
    var y = v[1] * Math.cos(giroX) - z * Math.sin(giroX); z = v[1] * Math.sin(giroX) + z * Math.cos(giroX);
    return {x: x * r, y: y * r, z: z * r};
  }
  function disegna() {
    var W = tela.clientWidth; if (!W) return;
    var H = Math.round(Math.min(560, Math.max(360, W * 0.72))), q = window.devicePixelRatio || 1;
    tela.style.height = H + "px"; tela.width = W * q; tela.height = H * q;
    var c = tela.getContext("2d"); c.scale(q, q);
    var C = colori(), R = Math.min(W * 0.4, H * 0.43), cx = W / 2, cy = H / 2;
    var testo = css("--text"), testo2 = css("--text-2"), linea = css("--line"), fondo = css("--surface"), muto = css("--muted");
    leg.querySelectorAll("i").forEach(function (x, i) { x.style.background = C[i] || muto; x.style.borderRadius = "50%"; });
    c.strokeStyle = linea; c.lineWidth = 1;
    [1, 0.75, 0.5, 0.25, 0].forEach(function (v) { c.beginPath(); c.arc(cx, cy, R * (0.28 + 0.72 * (1 - v)), 0, 7); c.stroke(); });
    punti = D.nodi.map(function (n, i) {
      var r = raggio(n), p = piatta ? {x: r * Math.cos(n.ang), y: r * Math.sin(n.ang), z: 0} : proietta(n.dir, r), s = 1 + 0.18 * p.z;
      return {i: i, n: n, x: cx + p.x * R * s, y: cy + p.y * R * s, z: p.z};
    });
    var vicini = {};
    if (scelto != null) { vicini[scelto] = 1; D.archi.forEach(function (a) { if (a.a === scelto) vicini[a.b] = 1; if (a.b === scelto) vicini[a.a] = 1; }); }
    function spento(p) { return (scelto != null && !vicini[p.i]) || (acceso != null && !p.n.ambiti[D.ambiti[acceso]]); }
    punti.forEach(function (p) {
      var k = primo(p.n); c.globalAlpha = spento(p) ? 0.08 : 0.35; c.strokeStyle = C[k] || muto; c.lineWidth = 1.5;
      c.beginPath(); c.moveTo(cx, cy); c.lineTo(p.x, p.y); c.stroke();
    });
    D.archi.forEach(function (a) {
      var p = punti[a.a], r = punti[a.b], qui = scelto === a.a || scelto === a.b;
      if (scelto != null && !qui) return;
      c.globalAlpha = qui ? 0.9 : (spento(p) || spento(r) ? 0.05 : 0.3); c.strokeStyle = testo2;
      c.lineWidth = a.n ? Math.min(3, 0.8 + 0.3 * a.n) : 1.2; c.setLineDash(a.tipo ? [2, 3] : []);
      c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(r.x, r.y); c.stroke(); c.setLineDash([]);
    });
    c.globalAlpha = 1; c.fillStyle = testo; c.beginPath(); c.arc(cx, cy, 8, 0, 7); c.fill();
    var occupati = [[cx - 12, cy - 12, cx + 12, cy + 12]];
    punti.forEach(function (p) { occupati.push([p.x - 7, p.y - 7, p.x + 7, p.y + 7]); });
    punti.slice().sort(function (a, b) { return a.z - b.z; }).forEach(function (p) {
      var pieno = fonte(p.n) === "detta da te" || fonte(p.n) === "dalle registrazioni", col = C[primo(p.n)] || muto;
      p.r = 6.5 + 1.8 * p.z; c.globalAlpha = spento(p) ? 0.18 : 1;
      c.beginPath(); c.arc(p.x, p.y, p.r + 2, 0, 7); c.fillStyle = fondo; c.fill();
      c.beginPath(); c.arc(p.x, p.y, p.r, 0, 7);
      if (pieno) { c.fillStyle = col; c.fill(); } else { c.strokeStyle = col; c.lineWidth = 2.5; c.setLineDash(p.n.proposta ? [3, 2.5] : []); c.stroke(); c.setLineDash([]); }
    });
    // Etichette: prima il nodo scelto, poi dal piu' in primo piano (piatta: dal piu' vicino). Chi non ci
    // sta si legge toccandolo o nella tabella.
    c.font = "12px ui-sans-serif, system-ui, sans-serif"; c.textBaseline = "middle";
    punti.slice().sort(function (a, b) { return (b.i === scelto) - (a.i === scelto) || b.z - a.z || raggio(a.n) - raggio(b.n); }).forEach(function (p) {
      if (spento(p)) return;
      var parti = p.n.nome.split(" "), w0 = c.measureText(p.n.nome).width;
      var prove = W < 520 && parti.length > 1 && p.i !== scelto ? [parti[0] + " " + parti[parti.length - 1][0] + "."] : [p.n.nome];
      prove.some(function (t) {
        var w = c.measureText(t).width || w0;
        return [[p.x + p.r + 5, p.y], [p.x - p.r - 5 - w, p.y], [p.x - w / 2, p.y - p.r - 10], [p.x - w / 2, p.y + p.r + 10]].some(function (o) {
          var b = [o[0] - 1, o[1] - 7, o[0] + w + 1, o[1] + 7];
          if (b[0] < 0 || b[2] > W || b[1] < 0 || b[3] > H) return false;
          if (occupati.some(function (u) { return b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1]; })) return false;
          occupati.push(b); c.globalAlpha = 0.75 + 0.25 * Math.max(0, p.z);
          c.lineWidth = 3; c.strokeStyle = fondo; c.strokeText(t, o[0], o[1]); c.fillStyle = testo; c.fillText(t, o[0], o[1]); return true;
        });
      });
    });
    c.globalAlpha = 1;
  }
  function dettaglio() {
    if (scelto == null) { info.innerHTML = (piatta ? "Tocca" : "Trascina per ruotare, tocca") + " una persona per vedere i suoi legami. Pallino pieno: vicinanza detta da te o misurata; vuoto: ipotesi da confermare o non misurata; tratteggiato: voce entrata da sola, da mettere nel registro. Linee grigie: presenti nelle stesse conversazioni con te (tratteggiate: legame scritto nel registro)."; return; }
    var n = D.nodi[scelto], t = "<b style='color:var(--text)'>" + esc(n.nome) + "</b>" + (n.ruolo ? " · " + esc(n.ruolo) : "") + " · " + esc(Object.keys(n.ambiti).join(", ")) +
      "<br>Vicinanza " + testoVic(n) + " (" + fonte(n) + ")";
    t += n.scambi ? " · " + n.scambi + " scambi diretti in " + n.giorni + (n.giorni === 1 ? " giorno" : " giorni") + ", ultima volta registrata il " + data(n.ultima) : " · mai nelle registrazioni";
    var altri = D.archi.filter(function (a) { return a.a === scelto || a.b === scelto; }).map(function (a) {
      return esc(D.nodi[a.a === scelto ? a.b : a.a].nome) + (a.tipo ? " (" + esc(a.tipo) + ")" : ""); });
    if (altri.length) t += "<br>Con: " + altri.join(", ");
    info.innerHTML = t;
  }
  function sotto(ev) {
    var b = tela.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top, m = null, d = 18;
    punti.forEach(function (p) { var e = Math.hypot(p.x - x, p.y - y); if (e < d) { d = e; m = p.i; } });
    return m;
  }
  var presa = null;
  tela.addEventListener("pointerdown", function (ev) { presa = {x: ev.clientX, y: ev.clientY, mosso: 0}; tela.setPointerCapture(ev.pointerId); });
  tela.addEventListener("pointermove", function (ev) {
    if (presa && piatta) { presa.mosso += Math.hypot(ev.clientX - presa.x, ev.clientY - presa.y); presa.x = ev.clientX; presa.y = ev.clientY; return; }
    if (!presa) { tela.style.cursor = sotto(ev) != null ? "pointer" : (piatta ? "default" : "grab"); return; }
    var dx = ev.clientX - presa.x, dy = ev.clientY - presa.y; presa.mosso += Math.abs(dx) + Math.abs(dy);
    giroY += dx * 0.008; giroX = Math.max(-1.5, Math.min(1.5, giroX - dy * 0.008)); presa.x = ev.clientX; presa.y = ev.clientY; disegna();
  });
  tela.addEventListener("pointerup", function (ev) { if (presa && presa.mosso < 6) { var k = sotto(ev); scelto = k === scelto ? null : k; dettaglio(); disegna(); } presa = null; });
  tela.addEventListener("pointercancel", function () { presa = null; });

  var det = crea("details"); det.appendChild(crea("summary", "sub", "Tabella")); var tab = crea("div"); tab.style.overflowX = "auto"; det.appendChild(tab); sec.appendChild(det);
  function verso(n) {
    if (n.oss == null || n.oss_prima == null) return n.prima && D.ultimo && (new Date(D.ultimo) - new Date(n.prima)) / 864e5 <= D.confronto_giorni ? "nuova" : "—";
    var d = n.oss - n.oss_prima; return Math.abs(d) < 0.03 ? "≈" : (d > 0 ? "▲ " : "▼ ") + (5 * Math.abs(d)).toFixed(1).replace(".", ",");
  }
  function tabella() {
    tab.innerHTML = "<table><thead><tr><th>Persona</th><th>Ambito</th><th class='n'>Vicinanza</th><th>Fonte</th><th class='n'>Scambi</th><th class='n'>Giorni</th><th class='n' title='vicinanza misurata rispetto a " + D.confronto_giorni + " giorni prima'>In " + D.confronto_giorni + " gg</th></tr></thead><tbody>" +
      D.nodi.slice().sort(function (a, b) { return (vicinanza(b) || 0) - (vicinanza(a) || 0); }).map(function (n) {
        return "<tr><td>" + esc(n.nome) + "</td><td>" + esc(Object.keys(n.ambiti).join(", ")) + "</td><td class='n'>" + testoVic(n) + "</td><td>" + fonte(n) + "</td><td class='n'>" + (n.scambi || "—") + "</td><td class='n'>" + (n.giorni || "—") + "</td><td class='n'>" + verso(n) + "</td></tr>"; }).join("") + "</tbody></table>";
  }
  if (D.da_collocare.length) {
    var dc = crea("details"); dc.appendChild(crea("summary", "sub", "Da collocare: " + D.da_collocare.length + " voci con un nome, non ancora nel registro (entrano da sole sopra " + D.regole.proposta_scambi + " scambi in " + D.regole.proposta_giorni + " giorni)"));
    dc.appendChild(crea("div", "", "<table><thead><tr><th>Voce</th><th>Ambito probabile</th><th class='n'>Scambi</th><th class='n'>Giorni</th></tr></thead><tbody>" +
      D.da_collocare.map(function (v) { return "<tr><td>" + esc(v.nome) + "</td><td>" + esc(v.ambito || "—") + "</td><td class='n'>" + v.scambi + "</td><td class='n'>" + v.giorni + "</td></tr>"; }).join("") + "</tbody></table>"));
    sec.appendChild(dc);
  }
  sec.appendChild(crea("div", "note", "Le registrazioni coprono solo una parte della vita: chi non passa davanti al registratore lì risulta lontano. Nella vista piatta la distanza dal centro è esatta; in 3D la prospettiva la altera. La direzione è un'approssimazione. Delle altre persone si misurano solo tempi e turni."));
  dettaglio(); tabella();
  new ResizeObserver(disegna).observe(sec);
  new MutationObserver(disegna).observe(document.documentElement, {attributes: true, attributeFilter: ["data-theme"]});
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", disegna);
  return sec;
}
