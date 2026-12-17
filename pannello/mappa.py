#!/usr/bin/env python3
"""
La mappa delle persone: un grafo in 3D con Pietro al centro.

    python pannello/mappa.py <cartella giorni del corpus> <uscita.html>

(la riga sopra scrive la sola mappa, in chiaro, per guardarla sul Mac; nel
Taccuino la aggiunge `pannello/costruisci.py`.)

**Da dove vengono i dati.**

1. Il registro `pannello/persone.json` della repo PRIVATA del corpus, tenuto
   da Pietro: chi e' sulla mappa, in quali ambiti, quanto la sente vicina.
2. Le registrazioni (`giorni/*/segments.jsonl`): solo tempi e turni. Il testo
   non viene letto, e delle altre persone non si stima nessuno stato interiore.

**Chi compare.** Solo chi e' nel registro. Le altre voci con un nome finiscono
in un elenco «da collocare», a iniziali: fra loro possono esserci studenti
minorenni, relatori di un convegno o voci sbagliate, e il codice non lo sa.
Il nome intero esce solo con `"adulto": true`.

**Come si posiziona una persona.** Ognuno e' un punto in uno spazio a molte
dimensioni: gli ambiti (dal registro), le conversazioni in cui compare, i
momenti della settimana. Sulla mappa:

- la DISTANZA dal centro e' la vicinanza a Pietro (esatta);
- la DIREZIONE riassume il resto: due persone simili stanno dalla stessa
  parte (approssimata: molte dimensioni ridotte a una sfera, o a un cerchio
  diviso per ambiti nella vista piatta).

**Vicinanza dalle registrazioni** (0–1), pesi in `PESI`:

- `scambi`: passaggi di parola diretti fra Pietro e la persona, in scala
  logaritmica. Non i minuti: un relatore ascoltato tre ore non e' vicino;
- `giorni`: in quanti giorni diversi avete parlato;
- `recente`: si dimezza ogni `DIMEZZA_GIORNI` dall'ultima volta, contando
  fino all'ultimo giorno registrato;
- `raccolta`: conversazioni in due o in pochi invece che in gruppo.

E' una misura di quanto vi parlate DAVANTI AL REGISTRATORE, non di affetto.
Percio', se nel registro c'e' `vicinanza` (1–5), vince quella.

**Aggiornamento.** La mappa si ricalcola a ogni costruzione del Taccuino
(ogni notte, dopo la pubblicazione del corpus), senza stato salvato:

- le vicinanze misurate seguono i giorni nuovi; per ognuna c'e' anche il
  valore di `CONFRONTO_GIORNI` prima, per vedere chi si avvicina e chi si
  allontana;
- una voce con un nome che NON e' nel registro entra da sola come «proposta»
  quando arriva ad almeno `PROPOSTA_SCAMBI` scambi in `PROPOSTA_GIORNI`
  giorni diversi: a iniziali, con l'ambito delle persone con cui compare,
  pallino tratteggiato. Resta proposta finche' Pietro non la mette nel
  registro (o la esclude con `"escludi": true`).
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from core.metriche import SCONOSCIUTA, SOGGETTO, _conversazioni, _jsonl  # noqa: E402

FILE_REGISTRO = Path("pannello") / "persone.json"
PESI = {"scambi": 0.40, "giorni": 0.25, "recente": 0.15, "raccolta": 0.20}
SCAMBI_PIENI = 200       # scambi a cui la componente vale 1
GIORNI_PIENI = 10        # giorni a cui la componente vale 1
DIMEZZA_GIORNI = 60
PAUSA_SCAMBIO_SEC = 10   # oltre, non e' piu' una risposta
MIN_SCAMBI = 3           # sotto, la voce e' un incrocio casuale
PROPOSTA_SCAMBI = 20
PROPOSTA_GIORNI = 2
CONFRONTO_GIORNI = 30
SOMIGLIANZA = {"ambiti": 0.60, "insieme": 0.25, "momenti": 0.15}


def leggi_registro(path: Path) -> dict:
    """Il registro; vuoto se il file non c'e'. Un errore di scrittura si vede."""
    if not Path(path).exists():
        return {"persone": [], "legami": []}
    r = json.loads(Path(path).read_text(encoding="utf-8"))
    for p in r.get("persone", []):
        v = p.get("vicinanza")
        if not p.get("nome") or (v is not None and not 1 <= v <= 5):
            raise ValueError(f"persone.json: voce non valida: {p}")
    return r


def _chiave(voce: str, nomi: dict[str, str], per_voce: dict[str, str],
            per_nome: dict[str, str]) -> str | None:
    """La persona di una voce; None se e' Pietro o non ha un nome.

    Due voci con lo stesso nome E cognome sono la stessa persona. Con il solo
    nome no: due «Bice» possono essere due persone.
    """
    if voce in per_voce:
        return per_voce[voce]
    nome = nomi.get(voce)
    if voce == SOGGETTO or not nome or nome == nomi.get(SOGGETTO):
        return None
    if nome.casefold() in per_nome:
        return per_nome[nome.casefold()]
    return nome if len(nome.split()) > 1 else voce


def osserva(cartella_giorni: Path, registro: dict,
            fino_a: str | None = None) -> tuple[dict, dict[str, str], str | None]:
    """Per persona: scambi, giorni, conversazioni, momenti. Solo tempi e turni."""
    per_voce = {v: p["nome"] for p in registro["persone"] for v in p.get("voci", [])}
    # Chi elenca le sue voci non prende anche le omonime.
    per_nome = {p["nome"].casefold(): p["nome"] for p in registro["persone"] if not p.get("voci")}
    giornate = sorted(d for d in Path(cartella_giorni).iterdir() if (d / "segments.jsonl").exists()
                      and (fino_a is None or d.name <= fino_a))
    nomi: dict[str, str] = {}
    for d in giornate:
        if (d / "giorno.json").exists():
            m = json.loads((d / "giorno.json").read_text(encoding="utf-8"))
            nomi.update({k: v for k, v in (m.get("speaker_names") or {}).items() if v})
    oss: dict = defaultdict(lambda: {"scambi": 0, "giorni": set(), "conv": set(),
                                     "momenti": [0.0] * 8, "raccolta": 0.0})
    etichette: dict[str, str] = {}
    for d in giornate:
        festivo = date.fromisoformat(d.name).weekday() >= 5
        segmenti = sorted(_jsonl(d / "segments.jsonl"), key=lambda s: s["day_sec_start"])
        for n, conv in enumerate(_conversazioni(segmenti)):
            conv = [s for s in conv if (s.get("speaker") or SCONOSCIUTA) != SCONOSCIUTA
                    and s.get("quality") != "unreliable"]
            durata: dict[str, float] = defaultdict(float)
            for s in conv:
                durata[s["speaker"]] += s["day_sec_end"] - s["day_sec_start"]
            totale = sum(durata.values()) or 1.0
            # Quante altre voci contano davvero (almeno il 5% del parlato).
            altri = max(1, sum(1 for v, t in durata.items() if v != SOGGETTO and t / totale >= 0.05))
            for a, b in zip(conv, conv[1:]):
                va, vb = a["speaker"], b["speaker"]
                if (va == vb or SOGGETTO not in (va, vb)
                        or b["day_sec_start"] - a["day_sec_end"] >= PAUSA_SCAMBIO_SEC):
                    continue
                voce = vb if va == SOGGETTO else va
                k = _chiave(voce, nomi, per_voce, per_nome)
                if k is None:
                    continue
                etichette[k] = nomi.get(voce) or k
                o = oss[k]
                o["scambi"] += 1
                o["giorni"].add(d.name)
                o["conv"].add((d.name, n))
                o["raccolta"] += 1 / altri
                fascia = min(3, max(0, int(b["day_sec_start"] // 3600 - 6) // 5))
                o["momenti"][fascia + 4 * festivo] += 1
    oss = {k: o for k, o in oss.items() if o["scambi"] >= MIN_SCAMBI}
    return oss, etichette, giornate[-1].name if giornate else None


def componenti(o: dict, ultimo: str) -> dict[str, float]:
    fa = (date.fromisoformat(ultimo) - date.fromisoformat(max(o["giorni"]))).days
    return {"scambi": min(1.0, math.log1p(o["scambi"]) / math.log1p(SCAMBI_PIENI)),
            "giorni": min(1.0, math.sqrt(len(o["giorni"]) / GIORNI_PIENI)),
            "recente": 0.5 ** (fa / DIMEZZA_GIORNI),
            "raccolta": o["raccolta"] / o["scambi"]}


def _coseno(a, b) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def _insieme(a: dict, b: dict) -> float:
    return len(a["conv"] & b["conv"]) / len(a["conv"] | b["conv"])


def somiglianza(p: dict, q: dict, ambiti: list[str]) -> float:
    """0–1. Senza registrazioni di entrambi contano solo gli ambiti."""
    amb = _coseno([p["ambiti"].get(x, 0) for x in ambiti], [q["ambiti"].get(x, 0) for x in ambiti])
    if not (p["_o"] and q["_o"]):
        return amb
    return (SOMIGLIANZA["ambiti"] * amb + SOMIGLIANZA["insieme"] * _insieme(p["_o"], q["_o"])
            + SOMIGLIANZA["momenti"] * _coseno(p["_o"]["momenti"], q["_o"]["momenti"]))


def _norma(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _sfera(n: int) -> list[list[float]]:
    """n direzioni ben distribuite (spirale di Fibonacci)."""
    out = []
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r, t = math.sqrt(1 - y * y), i * math.pi * (3 - math.sqrt(5))
        out.append([r * math.cos(t), y, r * math.sin(t)])
    return out


def _cerchio(n: int) -> list[list[float]]:
    return [[math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n), 0.0] for i in range(n)]


def distribuisci(persone: list[dict], ambiti: list[str], dirs: list[list[float]]) -> list[float]:
    """Gli angoli (radianti) della vista piatta: un giro solo, spazi uguali.

    Tiene l'ordine trovato da `direzioni` sul cerchio, un ambito dopo l'altro,
    con uno stacco fra un ambito e il successivo: nessuno si sovrappone.
    """
    def primo(p):
        return max(ambiti, key=lambda a: p["ambiti"].get(a, 0)) if ambiti else ""
    ordine = sorted(range(len(persone)), key=lambda i: (
        ambiti.index(primo(persone[i])) if ambiti else 0, math.atan2(dirs[i][1], dirs[i][0]) % (2 * math.pi)))
    posti, t, prima = {}, 0.0, None
    for i in ordine:
        if prima is not None and primo(persone[i]) != prima:
            t += 0.8
        prima = primo(persone[i])
        posti[i] = t
        t += 1
    giro = t + 0.8
    return [round(2 * math.pi * posti[i] / giro, 4) for i in range(len(persone))]


def direzioni(persone: list[dict], ambiti: list[str], giri: int = 300, punti=_sfera) -> list[list[float]]:
    """Scaling multidimensionale sulla sfera: angolo ~ dissomiglianza.

    Deterministico, e parte sempre dagli stessi punti per ambito: la mappa non
    si rimescola da una notte all'altra.
    """
    ancore = dict(zip(ambiti, punti(max(1, len(ambiti)))))
    sparsi = punti(max(1, len(persone)))
    pos = []
    for i, p in enumerate(persone):
        v = [0.35 * x for x in sparsi[i]]
        for a, w in p["ambiti"].items():
            v = [x + w * y for x, y in zip(v, ancore[a])]
        pos.append(_norma(v))
    n = len(persone)
    # Da 20 gradi (uguali, ma non sovrapposti) a 110 (niente in comune).
    voluto = [[math.radians(20 + 90 * (1 - somiglianza(persone[i], persone[j], ambiti)))
               for j in range(n)] for i in range(n)]
    for giro in range(giri):
        passo = 0.5 * (1 - giro / giri) / max(1, n - 1)
        nuove = []
        for i in range(n):
            spinta = [0.0, 0.0, 0.0]
            for j in range(n):
                if i == j:
                    continue
                c = max(-1.0, min(1.0, sum(x * y for x, y in zip(pos[i], pos[j]))))
                errore = math.acos(c) - voluto[i][j]   # > 0: troppo lontani
                # I simili contano di piu': sono loro a fare i gruppi.
                peso = 1 / voluto[i][j]
                verso = _norma([y - c * x for x, y in zip(pos[i], pos[j])])
                spinta = [s + peso * errore * t for s, t in zip(spinta, verso)]
            nuove.append(_norma([x + passo * s for x, s in zip(pos[i], spinta)]))
        pos = nuove
    return pos


def _ambito_probabile(o: dict, persone: list[dict]) -> str | None:
    """L'ambito di chi, nel registro, sta nelle stesse conversazioni."""
    voti: dict[str, float] = defaultdict(float)
    for p in persone:
        if p["_o"]:
            for a, w in p["ambiti"].items():
                voti[a] += w * _insieme(o, p["_o"])
    migliore = max(voti, key=voti.get, default=None)
    return migliore if migliore and voti[migliore] > 0 else None


def calcola(cartella_giorni: Path, iniziali=None) -> dict | None:
    """I dati della mappa, pronti per la pagina; None se il registro manca."""
    cartella_giorni = Path(cartella_giorni)
    registro = leggi_registro(cartella_giorni.parent / FILE_REGISTRO)
    registro.setdefault("legami", [])
    if not registro["persone"]:
        return None
    if iniziali is None:
        from pannello.iniziali import Iniziali
        iniziali = Iniziali(["Pietro"], set())
    oss, etichette, ultimo = osserva(cartella_giorni, registro)
    nascosti = {p["nome"] for p in registro["persone"] if p.get("escludi")}
    persone = [{"nome": p["nome"], "ambiti": p.get("ambiti") or {}, "_o": oss.get(p["nome"]), "_r": p}
               for p in registro["persone"] if not p.get("escludi")]
    nel_registro = {p["nome"] for p in registro["persone"]}
    # Le voci ricorrenti non ancora nel registro entrano da sole, come proposte.
    for k, o in sorted(oss.items(), key=lambda x: -x[1]["scambi"]):
        if (k not in nel_registro and o["scambi"] >= PROPOSTA_SCAMBI
                and len(o["giorni"]) >= PROPOSTA_GIORNI):
            ambito = _ambito_probabile(o, persone)
            persone.append({"nome": k, "ambiti": {ambito: 1} if ambito else {}, "_o": o,
                            "_r": {"nome": etichette.get(k, k), "proposta": True}})
    # Le vicinanze misurate di un mese prima, per vedere chi si muove.
    prima, ultimo_prima = None, None
    if ultimo:
        soglia = (date.fromisoformat(ultimo) - timedelta(days=CONFRONTO_GIORNI)).isoformat()
        prima, _, ultimo_prima = osserva(cartella_giorni, registro, fino_a=soglia)
    ambiti = list(dict.fromkeys(list(registro.get("ambiti") or [])
                                + [a for p in persone for a in p["ambiti"]]))
    indice = {p["nome"]: i for i, p in enumerate(persone)}
    angoli = distribuisci(persone, ambiti, direzioni(persone, ambiti, punti=_cerchio))
    nodi = []
    for p, d, angolo in zip(persone, direzioni(persone, ambiti), angoli):
        o, r = p["_o"], p["_r"]
        comp = componenti(o, ultimo) if o else None
        nodi.append({
            "nome": p["nome"] if r.get("adulto") else iniziali.nome_breve(r.get("nome", p["nome"])),
            "ruolo": r.get("ruolo") if r.get("adulto") else None,
            "ambiti": p["ambiti"], "dir": [round(x, 4) for x in d], "ang": angolo,
            "detta": r.get("vicinanza"), "ipotesi": bool(r.get("ipotesi")),
            "oss": round(sum(PESI[k] * comp[k] for k in PESI), 3) if comp else None,
            "comp": {k: round(v, 2) for k, v in comp.items()} if comp else None,
            "scambi": o["scambi"] if o else 0, "giorni": len(o["giorni"]) if o else 0,
            "ultima": max(o["giorni"]) if o else None, "prima": min(o["giorni"]) if o else None,
            "proposta": bool(r.get("proposta")),
            "oss_prima": (round(sum(PESI[k] * v for k, v in componenti(prima[p["nome"]], ultimo_prima).items()
                                    if k in PESI), 3)
                          if prima and p["nome"] in prima else None)})
    archi = []
    for i, p in enumerate(persone):
        for j in range(i + 1, len(persone)):
            q = persone[j]
            n = len(p["_o"]["conv"] & q["_o"]["conv"]) if p["_o"] and q["_o"] else 0
            if n:
                archi.append({"a": i, "b": j, "n": n})
    for legame in registro["legami"]:
        if legame["a"] in indice and legame["b"] in indice:
            archi.append({"a": indice[legame["a"]], "b": indice[legame["b"]],
                          "tipo": legame.get("tipo", "si conoscono")})
    da_collocare = [{"nome": iniziali.nome_breve(etichette[k]), "scambi": o["scambi"],
                     "giorni": len(o["giorni"]), "ambito": _ambito_probabile(o, persone)}
                    for k, o in sorted(oss.items(), key=lambda x: -x[1]["scambi"])
                    if k not in indice and k not in nascosti]
    return {"ambiti": ambiti, "nodi": nodi, "archi": archi, "da_collocare": da_collocare,
            "ultimo": ultimo, "confronto_giorni": CONFRONTO_GIORNI,
            "regole": {"proposta_scambi": PROPOSTA_SCAMBI, "proposta_giorni": PROPOSTA_GIORNI}}


def pagina(dati: dict) -> str:
    """La sola mappa, in chiaro, con lo stile del Taccuino."""
    modello = (HERE / "modello.html").read_text(encoding="utf-8")
    stile = modello[modello.index("<style>"):modello.index("</style>") + 8]
    blob = json.dumps(dati, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return ('<!doctype html><html lang="it"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex"><!-- taccuino-in-chiaro -->'
            f'<title>Taccuino</title>{stile}</head><body><main id="m"></main>'
            f'<script id="dati" type="application/json">{blob}</script><script>'
            + (HERE / "mappa.js").read_text(encoding="utf-8")
            + 'document.getElementById("m").appendChild(sezioneMappa('
              'JSON.parse(document.getElementById("dati").textContent)));</script></body></html>')


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    risultato = calcola(Path(sys.argv[1]))
    if risultato is None:
        raise SystemExit(f"manca il registro {FILE_REGISTRO} nel corpus")
    Path(sys.argv[2]).write_text(pagina(risultato), encoding="utf-8")
    print(sys.argv[2])
