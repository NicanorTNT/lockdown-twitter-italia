"use strict";
const $ = id => document.getElementById(id), tip = $("tip");
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const num = (x, d = 0) => x.toLocaleString("it-IT", {minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always"});
const pct = (x, d = 1) => num(100 * x, d) + "%";
const giorno = g => new Date(g + "T12:00:00").toLocaleDateString("it-IT", {day: "numeric", month: "short"});
const conSettimana = g => new Date(g + "T12:00:00").toLocaleDateString("it-IT", {weekday: "long", day: "numeric", month: "long"});

function mostra(e, testo) {
  tip.textContent = testo;
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.max(6, Math.min(e.clientX + 14, innerWidth - r.width - 8)) + "px";
  tip.style.top = (e.clientY - r.height - 12 < 6 ? e.clientY + 18 : e.clientY - r.height - 12) + "px";
}
const nascondi = () => { tip.hidden = true; };

function tabella(testate, righe) {
  return "<table><thead><tr>" + testate.map(t => `<th scope="col">${esc(t)}</th>`).join("") + "</tr></thead><tbody>" +
    righe.map(r => "<tr>" + r.map(c => `<td>${esc(c)}</td>`).join("") + "</tr>").join("") + "</tbody></table>";
}
const dettagli = (testate, righe) => `<details class="numeri"><summary>Vedi i numeri</summary><div class="tw">${tabella(testate, righe)}</div></details>`;

function tacche(massimo) {
  const base = 10 ** Math.floor(Math.log10(massimo)), passo = [.2, .25, .5, 1, 2, 2.5].map(p => p * base).find(p => massimo / p <= 5);
  return Array.from({length: Math.ceil(massimo / passo - 1e-9) + 1}, (_, i) => i * passo);
}


const su100 = v => num(100 * v, 1), dueCifre = t => String(t).padStart(2, "0"), ora = t => `${Math.floor(t / 60)}:${dueCifre(t % 60)}`;
const minuti = t => +t.slice(0, 2) * 60 + +t.slice(3), dalPrimo = g => Math.round((new Date(g) - new Date(D.primo)) / 864e5);
const scritti = righe => righe.filter(r => r.gruppo === "scritti");

/* Linee: i punti sono [x, y, testo]; un null interrompe la linea. Con `capi` il nome sta in fondo alla linea, senza legenda. */
function linee(id, {serie, tacX, fascia, sfondo, picco, capi, fmt, titolo, altezza = 300, numeri}) {
  const el = $(id), W = Math.max(280, el.clientWidth), S = 48, R = capi ? 108 : 16, A = fascia ? 34 : 16, B = 30;
  const punti = serie.flatMap(s => s.punti.filter(Boolean)), xs = punti.map(p => p[0]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), ty = tacche(Math.max(...[...punti, ...(sfondo || []).flat()].map(p => p[1])));
  const X = x => S + (x - x0) / (x1 - x0) * (W - S - R), Y = y => altezza - B - y / ty.at(-1) * (altezza - A - B);
  const via = l => l.map((p, i) => p ? (i && l[i - 1] ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1) : "").join("");
  let s = "", ultima = -1e9;
  if (fascia) {
    const destra = X(fascia.da) > W * .6;
    s += `<rect x="${X(fascia.da)}" y="${A - 6}" width="${X(fascia.a) - X(fascia.da)}" height="${altezza - A - B + 6}" fill="var(--giallo)"/><text class="forte" x="${destra ? X(fascia.a) : X(fascia.da)}" y="16" text-anchor="${destra ? "end" : "start"}">${esc(fascia.testo)}</text>`;
  }
  s += ty.map(t => `<line x1="${S}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--${t ? "grid" : "base"})"/><text x="${S - 10}" y="${Y(t) + 5}" text-anchor="end">${fmt(t, true)}</text>`).join("");
  for (const t of tacX) {
    if (X(t.x) - ultima < t.testo.length * 7 + 10) continue;
    ultima = X(t.x);
    s += `<text x="${X(t.x)}" y="${altezza - 6}" text-anchor="${t.ancora || "middle"}">${esc(t.testo)}</text>`;
  }
  s += (sfondo || []).map(l => `<path d="${via(l)}" fill="none" stroke="var(--prima)" stroke-opacity=".5"/>`).join("");
  let sopra = -1e9;
  for (const l of capi ? [...serie].sort((a, b) => b.punti.at(-1)[1] - a.punti.at(-1)[1]) : serie) {
    s += `<path d="${via(l.punti)}" fill="none" stroke="${l.colore}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>`;
    if (!capi) continue;
    const primo = l.punti[0], fine = l.punti.at(-1), y = sopra = Math.max(Y(fine[1]), sopra + 38);
    s += l.punti.map(p => `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="4.5" fill="${l.colore}" stroke="var(--page)" stroke-width="2"/>`).join("") +
      `<text class="forte bordo" x="${X(primo[0])}" y="${Math.min(Y(primo[1]), Y(l.punti[1][1])) - 12}">${fmt(primo[1])}</text><text class="forte" x="${X(fine[0]) + 12}" y="${y}">${fmt(fine[1])}</text><text x="${X(fine[0]) + 12}" y="${y + 18}">${esc(l.nome)}</text>`;
  }
  if (picco) {
    const p = punti.reduce((a, b) => b[1] > a[1] ? b : a);
    s += `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="5" fill="${serie[0].colore}" stroke="var(--page)" stroke-width="2"/><text class="forte" x="${X(p[0]) + 12}" y="${Y(p[1]) - 4}">${esc(picco(p))}</text>`;
  }
  el.innerHTML = (serie.length > 1 && !capi ? `<div class="lg">${serie.map(l => `<span style="--k:${l.colore}">${esc(l.nome)}</span>`).join("")}</div>` : "") +
    `<svg viewBox="0 0 ${W} ${altezza}" height="${altezza}" role="img" aria-label="${esc(titolo)}">${s}<g class="cur"></g></svg>` + (numeri ? dettagli(...numeri) : "");
  const svg = el.querySelector("svg"), cur = el.querySelector(".cur"), unici = [...new Set(xs)].sort((a, b) => a - b);
  svg.onpointermove = e => {
    const px = (e.clientX - svg.getBoundingClientRect().left) * W / svg.clientWidth;
    const x = unici.reduce((a, b) => Math.abs(X(b) - px) < Math.abs(X(a) - px) ? b : a);
    const qui = serie.map(l => [l, l.punti.find(p => p && p[0] === x)]).filter(q => q[1]);
    cur.innerHTML = `<line x1="${X(x)}" x2="${X(x)}" y1="${A}" y2="${altezza - B}" stroke="var(--base)"/>` +
      qui.map(([l, p]) => `<circle cx="${X(x)}" cy="${Y(p[1])}" r="5" fill="${l.colore}" stroke="var(--page)" stroke-width="2"/>`).join("");
    mostra(e, qui[0][1][2] + "\n" + qui.map(([l, p]) => (serie.length > 1 ? l.nome + ": " : "") + fmt(p[1])).join("\n"));
  };
  svg.onpointerleave = () => { cur.innerHTML = ""; nascondi(); };
}

/* Cento quadratini per voce: in blu la parte che conta. */
const cento = voci => '<div class="cento">' + voci.map(([nome, quota]) => {
  const n = Math.round(100 * quota);
  return `<div><p>${esc(nome)}<strong>${n} su 100</strong></p><div role="img" aria-label="${n} tweet su 100">${Array.from({length: 100}, (_, i) => `<i${i < n ? ' class="si"' : ""}></i>`).join("")}</div></div>`;
}).join("") + "</div>";

/* Una riga per voce: cerchio vuoto il primo giorno, pieno l'ultimo. */
function primaDopo(id, voci, {titolo, numeri}) {
  const el = $(id), W = Math.max(280, el.clientWidth), S = W < 480 ? 122 : 150, R = 40, riga = 44, altezza = voci.length * riga + 30;
  const tac = tacche(Math.max(...voci.flatMap(v => [v.a, v.b]))), X = v => S + v / tac.at(-1) * (W - S - R);
  let s = tac.map(t => `<line x1="${X(t)}" x2="${X(t)}" y1="4" y2="${altezza - 26}" stroke="var(--${t ? "grid" : "base"})"/><text x="${X(t)}" y="${altezza - 6}" text-anchor="middle">${num(100 * t, 100 * tac[1] < 1 ? 1 : 0)}</text>`).join("");
  voci.forEach((v, i) => {
    const y = i * riga + 26, verso = v.b < v.a ? 1 : -1, uguali = Math.abs(X(v.a) - X(v.b)) < 12;
    s += `<text class="v" x="0" y="${y + 5}">${esc(v.nome)}</text><line x1="${X(v.a)}" x2="${X(v.b)}" y1="${y}" y2="${y}" stroke="var(--prima)" stroke-width="2"/>` +
      `<circle cx="${X(v.a)}" cy="${y}" r="5.5" fill="var(--page)" stroke="var(--prima)" stroke-width="2.5"/><circle cx="${X(v.b)}" cy="${y}" r="6.5" fill="var(--blu)"/>` +
      `<text class="bordo" x="${X(v.a) + 13 * verso}" y="${y + 5}" text-anchor="${verso > 0 ? "start" : "end"}">${su100(v.a)}</text>` +
      `<text class="forte bordo" x="${X(v.b) - 13 * verso}" y="${y + 5}" text-anchor="${verso > 0 ? "end" : "start"}">${uguali && su100(v.a) === su100(v.b) ? "" : su100(v.b)}</text>`;
  });
  el.innerHTML = `<div class="lg"><span style="--k:var(--page);--b:var(--prima)">${giorno(D.primo)}</span><span style="--k:var(--blu)">${giorno(D.ultimo)}</span></div>` +
    `<svg viewBox="0 0 ${W} ${altezza}" height="${altezza}" role="img" aria-label="${esc(titolo)}">${s}</svg>` + (numeri ? dettagli(...numeri) : "");
}

/* Le parole: quante volte più usate che nell'altro periodo. */
const STRANIERE = ["quarentena", "quarantine", "tirei", "none", "que"], ogni10mila = n => 1e4 * n / D.campione, corto = v => num(v, v < 10 ? 1 : 0);
function parole(id, verso) {
  const calo = verso === "calo", volte = r => calo ? r.prima / (r.dopo || .5) : r.dopo / (r.prima || .5);
  const tutte = v => D.parole.filter(r => r.verso === v).slice(0, 20), sue = tutte(verso).sort((a, b) => volte(b) - volte(a));
  const righe = sue.filter(r => !STRANIERE.includes(r.termine)).slice(0, 8);
  const massimo = Math.max(...["calo", "crescita"].flatMap(v => tutte(v).filter(r => !STRANIERE.includes(r.termine)).map(r => v === "calo" ? r.prima / (r.dopo || .5) : r.dopo / (r.prima || .5))));
  $(id).innerHTML = righe.map((r, i) => `<div class="barra${calo ? " marzo" : ""}" data-i="${i}"><span>${esc(r.termine)}</span><div><b style="width:${100 * volte(r) / massimo}%"></b></div><em>${num(volte(r))}×</em></div>`).join("") +
    dettagli(["Parola", "Marzo, ogni 10.000 tweet", "Aprile, ogni 10.000 tweet", "Affidabilità (z)"], sue.map(r => [r.termine, corto(ogni10mila(r.prima)), corto(ogni10mila(r.dopo)), num(Math.abs(r.z), 1)]));
  $(id).querySelectorAll("[data-i]").forEach(b => {
    const r = righe[b.dataset.i];
    b.onpointermove = e => mostra(e, `${r.termine}, ogni 10.000 tweet\n10-11 marzo: ${corto(ogni10mila(r.prima))}\n2-3 aprile: ${corto(ogni10mila(r.dopo))}`);
    b.onpointerleave = nascondi;
  });
}

/* Differenze con intervallo al 95% attorno allo zero. */
function intervalli(id, gruppi, {titolo, numeri}) {
  const el = $(id), W = Math.max(280, el.clientWidth), S = 58, R = 92, riga = 30, righe = gruppi.flatMap(g => g.righe);
  const min = Math.min(0, ...righe.map(r => 100 * r.basso)), max = Math.max(0, ...righe.map(r => 100 * r.alto)), passo = .5;
  const a = Math.floor(min / passo) * passo, b = Math.ceil(max / passo) * passo, X = v => S + (v - a) / (b - a) * (W - S - R);
  const altezza = 24 + gruppi.length * 30 + righe.length * riga + 26, segno = v => (v > 0 ? "+" : v < 0 ? "−" : "") + num(Math.abs(v), 1);
  let s = "", y = 12;
  for (let t = a; t <= b + 1e-9; t += passo) s += `<line x1="${X(t)}" x2="${X(t)}" y1="20" y2="${altezza - 24}" stroke="var(--${Math.abs(t) < 1e-9 ? "ink2" : "grid"})"/><text x="${X(t)}" y="${altezza - 8}" text-anchor="middle">${segno(t)}</text>`;
  s += `<text x="${W}" y="${y}" text-anchor="end">giorni in aumento</text>`;
  for (const g of gruppi) {
    y += 30;
    s += `<text class="v bordo" x="0" y="${y}" font-weight="600">${esc(g.nome)}</text>`;
    for (const r of g.righe) {
      y += riga;
      const c = r.taglio === "18:00" ? "var(--blu)" : "var(--ink2)", m = y - 8;
      s += `<text x="0" y="${y - 4}">ore ${r.taglio}</text><line x1="${X(100 * r.basso)}" x2="${X(100 * r.alto)}" y1="${m}" y2="${m}" stroke="${c}" stroke-width="2"/>` +
        `<circle cx="${X(100 * r.differenza)}" cy="${m}" r="5.5" fill="${c}" stroke="var(--page)" stroke-width="1.5"/><text class="v" x="${W}" y="${y - 4}" text-anchor="end">${r.giorni_in_aumento} su ${r.giorni}</text>`;
    }
  }
  el.innerHTML = `<svg viewBox="0 0 ${W} ${altezza}" height="${altezza}" role="img" aria-label="${esc(titolo)}">${s}</svg>` + dettagli(...numeri);
}

/* Chi ritwitta chi: una riga per gruppo. Il colore ha cinque gradini della stessa tinta. */
const GRADINI = [[0, "meno di 1%"], [.01, "1-3%"], [.03, "3-10%"], [.1, "10-50%"], [.5, "oltre 50%"]];
const tinta = q => `color-mix(in srgb, var(--blu) ${[0, 12, 26, 40, 55][GRADINI.findLastIndex(g => q >= g[0])]}%, var(--page))`;
function griglia(el, dati, legami) {
  if (!dati.length) return;
  const quota = {}, lettera = conSettimana(dati[0].giorno).split(" ").at(-1)[0].toUpperCase(), sigla = g => g.gruppo.replace("G", lettera);
  for (const g of dati) quota[g.gruppo] = {[g.gruppo]: g.interni};
  for (const l of legami) quota[l.da][l.a] = l.n / dati.find(g => g.gruppo === l.da).n;
  // Vicini i gruppi che si ritwittano di più, partendo dal più grande
  const ordine = [dati[0]], restano = dati.slice(1), forza = (a, b) => (quota[a.gruppo][b.gruppo] || 0) + (quota[b.gruppo][a.gruppo] || 0);
  while (restano.length) ordine.push(...restano.splice(restano.reduce((m, g, i) => forza(ordine.at(-1), g) > forza(ordine.at(-1), restano[m]) ? i : m, 0), 1));
  const nomi = D.temi.map(t => t.nome), piu = g => nomi.map(n => [n, g[n]]).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([n, q]) => `${n} ${pct(q)}`).join(", ");
  const cella = (g, q, verso) => q === undefined ? `<td data-t="${sigla(g)} ritwitta ${verso}: meno di 100 retweet">·</td>`
    : `<td style="background:${tinta(q)}" data-t="${sigla(g)} ritwitta ${verso}: ${pct(q)} dei suoi retweet">${q < .01 ? "" : num(100 * q)}</td>`;
  el.innerHTML = `<div class="tw"><table class="gr"><thead><tr><td></td><th colspan="${ordine.length + 1}" scope="colgroup">Chi viene ritwittato</th><td colspan="2"></td></tr><tr><th scope="col">Chi ritwitta</th>${ordine.map(g => `<th scope="col">${sigla(g)}</th>`).join("")}<th scope="col">Altri</th><th scope="col">Account</th><th scope="col">Sul Covid</th></tr></thead><tbody>` +
    ordine.map(g => `<tr><th scope="row">${sigla(g)}</th>${ordine.map(h => cella(g, quota[g.gruppo][h.gruppo], h === g ? "sé stesso" : sigla(h))).join("")}` +
      cella(g, Math.max(0, 1 - Object.values(quota[g.gruppo]).reduce((a, b) => a + b)), "gruppi esclusi o più piccoli") + `<td>${num(g.account)}</td><td>${pct(g.covid, 0)}</td></tr>`).join("") + "</tbody></table></div>" +
    dettagli(["Gruppo", "Account", "Retweet fatti", "Interni al gruppo", "Sul Covid", "Temi più presenti"], ordine.map(g => [sigla(g), num(g.account), num(g.n), pct(g.interni, 0), pct(g.covid, 0), piu(g)]));
  el.querySelectorAll("[data-t]").forEach(c => { c.onpointermove = e => mostra(e, c.dataset.t); c.onpointerleave = nascondi; });
}

/* Quanto è affidabile FEEL-IT: due punti per emozione, uno per serie di etichette, con il margine d'errore e il minimo per pubblicare. */
const METODI = {feel_it: "FEEL-IT", feel_it_soglia: "FEEL-IT che può astenersi", elita: "Dizionario ELIta"};
function punteggi(id) {
  const el = $(id), W = Math.max(280, el.clientWidth), S = 84, R = 14, X = v => S + v * (W - S - R), riga = 56, su = dati => dati.filter(r => r.su === "tutti" && r.metodo === "feel_it");
  const letture = [[su(D.emozioni), "var(--blu)", "var(--blu)"], [su(D.riprova), "var(--prima)", "var(--page)"]], altezza = 34 + letture[0][0].length * riga + 30;
  let s = [0, .2, .4, .6, .8, 1].map(t => `<line x1="${X(t)}" x2="${X(t)}" y1="26" y2="${altezza - 28}" stroke="var(--${t === .6 ? "ink" : "grid"})"/><text x="${X(t)}" y="${altezza - 6}" text-anchor="middle">${num(t, 1)}</text>`).join("");
  s += `<text class="forte" x="${X(.6)}" y="16" text-anchor="middle">minimo per fidarsi</text>`;
  letture[0][0].forEach((r, i) => {
    const y = 34 + i * riga + riga / 2;
    s += `<text class="v" x="0" y="${y + 5}">${esc(r.emozione[0].toUpperCase() + r.emozione.slice(1))}</text>`;
    letture.forEach(([dati, bordo, dentro], k) => {
      const q = dati.find(x => x.emozione === r.emozione), yy = y + (k ? 9 : -9);
      s += `<g data-r="${k}${r.emozione}"><rect x="${S}" y="${yy - 9}" width="${W - S - R}" height="18" fill="transparent"/><line x1="${X(q.basso)}" x2="${X(q.alto)}" y1="${yy}" y2="${yy}" stroke="${bordo}" stroke-width="2"/><circle cx="${X(q.f1)}" cy="${yy}" r="5.5" fill="${dentro}" stroke="${bordo}" stroke-width="2.5"/></g>`;
    });
  });
  el.innerHTML = '<div class="lg"><span style="--k:var(--blu)">Etichette automatiche (800 tweet)</span><span style="--k:var(--page);--b:var(--prima)">Le mie (100 tweet)</span></div>' +
    `<svg viewBox="0 0 ${W} ${altezza}" height="${altezza}" role="img" aria-label="Affidabilità di FEEL-IT per ogni emozione">${s}</svg>` +
    dettagli(["Metodo", "Etichette", "Provato su", "Emozione", "Tweet con l'emozione", "Assegnati", "Precisione", "Richiamo", "F1", "Intervallo al 95%"], [["automatiche", D.emozioni], ["mie", D.riprova]].flatMap(([chi, dati]) => dati.map(r => [METODI[r.metodo], chi, r.su === "tutti" ? "tutti i tweet" : "solo con emozione", r.emozione, num(r.letti), num(r.assegnati), pct(r.precisione, 0), pct(r.richiamo, 0), num(r.f1, 2), `${num(r.basso, 2)}-${num(r.alto, 2)}`])));
  el.querySelectorAll("[data-r]").forEach(g => {
    const r = letture[+g.dataset.r[0]][0].find(x => x.emozione === g.dataset.r.slice(1));
    g.onpointermove = e => mostra(e, `${r.emozione}: ${num(r.f1, 2)} (${num(r.basso, 2)}-${num(r.alto, 2)})\nQuando la segnala ha ragione: ${pct(r.precisione, 0)}\nNe trova: ${pct(r.richiamo, 0)}`);
    g.onpointerleave = nascondi;
  });
}

const EXTRA = {
  tipi() {
    const nomi = {retweet: "Retweet", originale: "Tweet originali", citazione: "Citazioni", risposta: "Risposte"}, v = (t, g) => D.tipi.find(r => r.tipo === t && r.giorno === g).stretto;
    primaDopo("g-tipi", Object.entries(nomi).map(([t, nome]) => ({nome, a: v(t, D.primo), b: v(t, D.ultimo)})), {titolo: "Quota sul Covid per tipo di tweet",
      numeri: [["Giorno", "Tipo", "Tweet", "Elenco stretto", "Elenco largo"], D.tipi.map(r => [conSettimana(r.giorno), nomi[r.tipo], num(r.n), pct(r.stretto), pct(r.largo)])]});
  },
  ore() {
    const punti = [], tac = [];
    let x = 0, periodo = null, data = null;
    for (const r of scritti(D.ore)) {
      if (periodo && r.periodo !== periodo) { punti.push(null); x += 6; }
      const [g, h] = r.ora.split(" ");
      if (g !== data && (h === "00:00" || r.periodo !== periodo)) tac.push({x, testo: giorno(g), ancora: "start"});
      data = g;
      periodo = r.periodo;
      punti.push([x++, r.stretto, `${conSettimana(g)}, ore ${h.slice(0, 2)}\n${num(r.n)} tweet`]);
    }
    linee("g-ore", {serie: [{nome: "", colore: "var(--blu)", punti}], tacX: tac, fmt: (v, asse) => num(100 * v, asse ? 0 : 1), titolo: "Quota oraria di tweet scritti sul Covid"});
  },
  controllo() {
    const pp = v => (v > 0 ? "+" : "") + num(100 * v, 2), di = m => D.effetto.filter(r => r.misura === m);
    intervalli("g-effetto", [{nome: "Parole del bollettino", righe: di("bollettino")}, {nome: "Parole sul Covid", righe: di("covid")}], {
      titolo: "Differenza tra la mezz'ora dopo e la mezz'ora prima di tre orari, con intervallo al 95%",
      numeri: [["Parole", "Prima e dopo le", "Differenza", "Intervallo al 95%", "Giorni in aumento"],
        D.effetto.map(r => [r.misura === "covid" ? "Covid" : "Bollettino", r.taglio, pp(r.differenza), `${pp(r.basso)} / ${pp(r.alto)}`, `${r.giorni_in_aumento} su ${r.giorni}`])],
    });
    linee("g-singoli", bollettino({sfondo: scritti(D.fasce).map(r => r.punti)}));
  },
  giornata() {
    linee("g-giornata", {
      serie: [D.primo, D.ultimo].map((g, i) => ({nome: conSettimana(g), colore: i ? "var(--blu)" : "var(--prima)", punti: scritti(D.orario).filter(r => r.giorno === g).map(r => [r.ora, r.quota, `Ore ${r.ora}`])})),
      tacX: [0, 3, 6, 9, 12, 15, 18, 21, 23].map(h => ({x: h, testo: String(h)})), fmt: (v, asse) => num(100 * v, asse ? 0 : 1), titolo: "Distribuzione dei tweet nelle 24 ore",
      numeri: [["Giorno", "Tweet", "Tra mezzanotte e le 6", "Ora di picco"], scritti(D.giornate).map(r => [conSettimana(r.giorno), num(r.n), pct(r.notte), r.picco])],
    });
  },
  gruppi() {
    $("g-gruppi").innerHTML = `<div class="lg">${GRADINI.map(([q, t]) => `<span class="q" style="--k:${tinta(q)}">${t}</span>`).join("")}</div>` +
      [D.primo, D.ultimo].map(g => `<h3 style="margin-top:24px">${conSettimana(g)}</h3><div id="gr-${g}"></div>`).join("");
    for (const g of [D.primo, D.ultimo]) griglia($("gr-" + g), D.gruppi.filter(r => r.giorno === g), D.legami.filter(r => r.giorno === g));
    const tutti = D.rete.filter(r => r.rete === "tutti");
    $("t-rete").innerHTML = tabella(["Giorno", "Separazione", "In una rete casuale", "Retweet tra gruppi diversi", "Retweet ricevuti dall'1% di account"],
      D.rete.filter(r => r.rete === "nucleo").map(r => [conSettimana(r.giorno), num(r.separazione, 2), num(r.separazione_caso, 2), pct(r.tra_gruppi), pct(tutti.find(t => t.giorno === r.giorno).quota_1_per_cento)]));
  },
  modelli() {
    const [a, b] = ["bertopic", "nmf"].map(m => D.confronto.find(r => r.metodo === m));
    const misure = [["Temi chiari a chi li legge", "chiari", v => `${v}\u00a0su\u00a020`, 1], ["Tweet che finiscono in un tema chiaro", "copertura_chiari", v => pct(v, 0), 1], ["Tweet che ricevono un tema qualsiasi", "copertura", v => pct(v, 0), 1],
      ["Stabilità: parole uguali rifacendo i calcoli (da 0 a 1)", "stabilita", v => num(v, 2), 1], ["Coerenza: le parole compaiono insieme (da −1 a 1)", "coerenza", v => num(v, 2), 1], ["Secondi di calcolo (BERTopic: più circa un minuto di preparazione)", "secondi", v => num(v), -1]];
    $("t-metodi").innerHTML = "<table><thead><tr><th scope=\"col\">Misura</th><th scope=\"col\">BERTopic</th><th scope=\"col\">NMF</th></tr></thead><tbody>" + misure.map(([nome, k, f, verso]) => {
      const cella = (x, y) => `<td>${(x[k] - y[k]) * verso > 0 ? `<strong>${f(x[k])}</strong>` : f(x[k])}</td>`;
      return `<tr><td>${nome}</td>${cella(a, b)}${cella(b, a)}</tr>`;
    }).join("") + "</tbody></table>";
    const massimo = Math.max(...D.automatici.filter(t => t.chiaro).map(t => t.quota));
    $("g-automatici").innerHTML = [["bertopic", "BERTopic"], ["nmf", "NMF"]].map(([m, nome]) => {
      const suoi = D.automatici.filter(t => t.metodo === m).sort((x, y) => y.quota - x.quota), buoni = suoi.filter(t => t.chiaro);
      return `<div><h3>${nome}: i temi chiari</h3>` + buoni.map(t => `<div class="barra" data-t="${esc(t.nome)}: ${esc(t.parole)}"><span>${esc(t.nome)}</span><div><b style="width:${100 * t.quota / massimo}%"></b></div><em>${pct(t.quota, 0)}</em></div>`).join("") +
        dettagli(["Tema", "Tweet", "Quota", "Parole"], suoi.map(t => [t.nome || "(non chiaro)", num(t.n), pct(t.quota), t.parole])) + "</div>";
    }).join("");
    $("g-automatici").querySelectorAll("[data-t]").forEach(r => { r.onpointermove = e => mostra(e, r.dataset.t); r.onpointerleave = nascondi; });
  },
};

function bollettino(altro) {
  return {
    serie: [{nome: "", colore: "var(--blu)", punti: scritti(D.minuti).map(r => [minuti(r.minuto), r.bollettino, "Ore " + r.minuto])}],
    tacX: [1020, 1050, 1080, 1110, 1140, 1168].map(t => ({x: t, testo: ora(t)})), fascia: {da: 1080, a: 1110, testo: "ore 18, il bollettino"},
    fmt: (v, asse) => num(100 * v, asse ? 0 : 1), titolo: "Quota di tweet con parole del bollettino tra le 17 e le 19:30", ...altro,
  };
}

function disegna() {
  const giorni = scritti(D.giorni), due = [giorni[0], giorni.at(-1)];
  $("g-cento").innerHTML = cento(due.map(r => [conSettimana(r.giorno), r.stretto]));

  linee("g-giorni", {
    capi: true, altezza: 320, serie: [["retweet", "Retweet", "var(--prima)"], ["scritti", "Tweet scritti", "var(--blu)"]].map(([g, nome, colore]) => ({nome, colore, punti: D.giorni.filter(r => r.gruppo === g).map(r => [dalPrimo(r.giorno), r.stretto, conSettimana(r.giorno)])})),
    tacX: giorni.filter(r => !["2020-03-11", "2020-04-02"].includes(r.giorno)).map(r => ({x: dalPrimo(r.giorno), testo: giorno(r.giorno)})), fmt: (v, asse) => num(100 * v, asse ? 0 : 1), titolo: "Quota di tweet scritti e di retweet che nominano il Covid",
    numeri: [["Giorno", "Tipo", "Tweet", "Elenco stretto", "Elenco largo"], D.giorni.map(r => [conSettimana(r.giorno), r.gruppo, num(r.n), pct(r.stretto), pct(r.largo)])],
  });

  const an = scritti(D.annuncio);
  linee("g-annuncio", {
    serie: [{nome: "", colore: "var(--blu)", punti: an.map(r => [minuti(r.ora), r.n, `Ore ${r.ora}\nNominano il Covid: ${pct(r.covid)}`])}],
    tacX: an.filter(r => /:[03]0$/.test(r.ora)).map(r => ({x: minuti(r.ora), testo: r.ora})), fascia: {da: 1290, a: 1320, testo: "l'annuncio, dopo le 21:30"},
    picco: p => `${num(p[1])} alle ${ora(p[0])}`, fmt: v => num(v), titolo: "Tweet ogni cinque minuti la sera del 9 marzo",
    numeri: [["Ora", "Tweet", "Nominano il Covid"], an.map(r => [r.ora, num(r.n), pct(r.covid)])],
  });
  linee("g-minuti", bollettino({altezza: 380, picco: p => `${su100(p[1])} alle ${ora(p[0])}`}));

  parole("g-calo", "calo");
  parole("g-crescita", "crescita");

  const estremi = t => ({nome: t.nome, a: t.giorni[0][1], b: t.giorni.at(-1)[1]});
  primaDopo("g-temi", D.temi.map(estremi).sort((x, y) => y.a - x.a), {titolo: "Quota di tweet scritti per tema, primo e ultimo giorno completo",
    numeri: [["Tema", ...D.temi[0].giorni.map(g => giorno(g[0]))], D.temi.map(t => [t.nome, ...t.giorni.map(g => pct(g[1], 2))])]});
  const tra = (dati, nome, rete) => { const r = dati.filter(x => x.rete === rete); return {nome, a: r[0].tra_gruppi, b: r.at(-1).tra_gruppi}; };
  primaDopo("g-rete", [tra(D.rete, "Tutti i retweet", "nucleo"), tra(D.argomenti, "Sul Covid", "covid"), tra(D.argomenti, "Su altro", "altro")], {titolo: "Retweet che vanno a un gruppo diverso",
    numeri: [["Giorno", "Argomento", "Tra gruppi diversi"], [...D.rete.filter(r => r.rete === "nucleo"), ...D.argomenti].map(r => [conSettimana(r.giorno), {nucleo: "tutti", covid: "Covid", altro: "altro"}[r.rete], pct(r.tra_gruppi)])]});

  if (D.classificatore.length) {
    const nomi = {filtro: "Solo parole", modello: "Parole e modello"}, misure = {precisione: "Segnalati giusti", richiamo: "Tweet trovati", f1: "F1"};
    const righe = D.classificatore.filter(r => nomi[r.metodo]), trovati = m => righe.find(r => r.metodo === m && r.misura === "richiamo" && r.dubbi === "no").valore;
    $("g-classificatore").innerHTML = cento(Object.entries(nomi).map(([m, nome]) => [nome, trovati(m)])) +
      dettagli(["Metodo", "Misura", "Casi dubbi", "Valore", "Intervallo al 95%"], righe.map(r => [nomi[r.metodo], misure[r.misura], r.dubbi === "no" ? "contati come no" : "contati come sì", ...[r.valore, `${r.basso} ${r.alto}`].map(x => String(x).split(" ").map(v => r.misura === "f1" ? num(+v, 2) : pct(+v, 0)).join("-"))]));
  } else $("classificatore").hidden = true;
  if (D.emozioni.length) punteggi("g-emozioni");
  else $("emozioni").hidden = $("d-modelli").hidden = true;  // la pagina di esempio non ha i modelli
  document.querySelectorAll("[data-disegna][open]").forEach(d => EXTRA[d.dataset.disegna]());
}

// Le parti chiuse non hanno larghezza: si disegnano quando si aprono
document.querySelectorAll("[data-disegna]").forEach(d => { d.ontoggle = () => { if (d.open) EXTRA[d.dataset.disegna](); }; });
let attesa, larga = innerWidth;
addEventListener("resize", () => { if (innerWidth !== larga) { larga = innerWidth; clearTimeout(attesa); attesa = setTimeout(disegna, 120); } });
addEventListener("scroll", nascondi, {passive: true});
disegna();
