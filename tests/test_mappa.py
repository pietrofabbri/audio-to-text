"""
Test della mappa delle persone (pannello/mappa.py).

    python tests/test_mappa.py

Nomi inventati: questa repo e' pubblica.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from core.metriche import SOGGETTO, scrivi  # noqa: E402
from pannello.mappa import calcola  # noqa: E402
from tests.test_metriche import _giornata, _seg, require  # noqa: E402

NOMI = {SOGGETTO: "Pietro", "GLOBAL_002": "Ada Verdi", "GLOBAL_003": "Ada Verdi",
        "GLOBAL_004": "Bice", "GLOBAL_005": "Bice", "GLOBAL_006": "Relatore Lungo",
        "GLOBAL_007": "Studente Segreto"}


def _corpus(tmp: Path, registro: dict | None) -> Path:
    d = tmp / "giorni" / "2026-10-06"
    d.mkdir(parents=True, exist_ok=True)
    (d / "giorno.json").write_text(json.dumps({"speaker_names": NOMI}), encoding="utf-8")
    righe, t = [], 36000
    for voce, n in (("GLOBAL_002", 4), ("GLOBAL_003", 4), ("GLOBAL_004", 4), ("GLOBAL_005", 4), ("GLOBAL_007", 4)):
        t += 600
        for _ in range(n):
            for v in (SOGGETTO, voce):
                righe.append(_seg(len(righe), v, t, t + 4, "x"))
                t += 5
    righe.append(_seg(len(righe), "GLOBAL_006", t + 600, t + 9000, "x"))
    (d / "segments.jsonl").write_text("\n".join(map(json.dumps, righe)), encoding="utf-8")
    if registro is not None:
        (tmp / "pannello").mkdir(exist_ok=True)
        (tmp / "pannello" / "persone.json").write_text(json.dumps(registro), encoding="utf-8")
    return tmp / "giorni"


REGISTRO = {"persone": [
    {"nome": "Ada Verdi", "ambiti": {"scuola": 1}, "adulto": True},
    {"nome": "Bice", "voci": ["GLOBAL_004"], "ambiti": {"amici": 1}, "vicinanza": 4, "adulto": True},
    {"nome": "Relatore Lungo", "ambiti": {"scuola": 1}, "adulto": True},
    {"nome": "Carlo Neri", "ambiti": {"amici": 1}}]}


def senza_registro(tmp: Path) -> None:
    require(calcola(_corpus(tmp, None)) is None, "senza registro niente mappa")


def scambi_e_omonimi(tmp: Path) -> None:
    m = calcola(_corpus(tmp, REGISTRO))
    ada, bice, relatore, carlo = m["nodi"]
    require(ada["scambi"] == 14, f"stesso nome e cognome: una persona ({ada['scambi']})")
    require(bice["scambi"] == 7, f"solo nome: l'altra Bice resta fuori ({bice['scambi']})")
    require(relatore["oss"] is None, "ascoltare a lungo non e' vicinanza")
    require(0 < ada["oss"] <= 1 and bice["detta"] == 4, "vicinanze")
    require(carlo["nome"] == "C. N.", "senza «adulto» solo iniziali")


def direzioni_per_ambito(tmp: Path) -> None:
    giorni = _corpus(tmp, REGISTRO)
    m = calcola(giorni)
    ang = lambda a, b: math.acos(max(-1, min(1, sum(x * y for x, y in zip(a["dir"], b["dir"])))))
    ada, bice, relatore, carlo = m["nodi"]
    require(ang(ada, relatore) < ang(ada, bice) and ang(bice, carlo) < ang(bice, relatore),
            "stesso ambito, stessa direzione")
    require(m == calcola(giorni), "deterministica")


def privacy(tmp: Path) -> None:
    """Chi non e' nel registro esce solo a iniziali; `escludi` lo toglie."""
    testo = json.dumps(calcola(_corpus(tmp, REGISTRO)))
    require("Studente" not in testo and "S. S." in testo, "iniziali fra le voci da collocare")
    r = {"persone": REGISTRO["persone"] + [{"nome": "Studente Segreto", "escludi": True}]}
    testo = json.dumps(calcola(_corpus(tmp, r)))
    require("Studente" not in testo and "S. S." not in testo, "escluso del tutto")


def nel_taccuino(tmp: Path) -> None:
    from pannello.costruisci import costruisci
    _giornata(tmp)
    scrivi(tmp / "giorni", tmp / "metriche")
    (tmp / "pannello").mkdir()
    reg = tmp / "pannello" / "persone.json"
    reg.write_text(json.dumps(REGISTRO), encoding="utf-8")
    html = lambda: costruisci(tmp / "metriche", tmp / "s" / "index.html", tmp / "giorni",
                              conversazioni=False).read_text(encoding="utf-8")
    require("Ada Verdi" in html() and "__MAPPA__" not in html(), "mappa nella pagina")
    reg.write_text("{ rotto", encoding="utf-8")
    require('"mappa":null' in html(), "un registro rotto non ferma il Taccuino")


def proposte_automatiche(tmp: Path) -> None:
    """Una voce ricorrente fuori dal registro entra da sola, a iniziali."""
    import pannello.mappa as M
    giorni = _corpus(tmp, REGISTRO)
    vecchio = (M.PROPOSTA_SCAMBI, M.PROPOSTA_GIORNI)
    try:
        M.PROPOSTA_SCAMBI, M.PROPOSTA_GIORNI = 5, 1
        m = calcola(giorni)
    finally:
        M.PROPOSTA_SCAMBI, M.PROPOSTA_GIORNI = vecchio
    prop = [n for n in m["nodi"] if n["proposta"]]
    require(sorted(n["nome"] for n in prop) == ["B.", "S. S."], f"proposte a iniziali: {prop}")
    require(all(v["nome"] != "S. S." for v in m["da_collocare"]), "non due volte")
    require(not any(n["proposta"] for n in calcola(giorni)["nodi"]), "sotto soglia resta fuori")


CHECKS = [senza_registro, proposte_automatiche, scambi_e_omonimi, direzioni_per_ambito, privacy, nel_taccuino]

if __name__ == "__main__":
    falliti = 0
    for fn in CHECKS:
        try:
            with TemporaryDirectory() as d:
                fn(Path(d))
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            falliti += 1
            print(f"  KO  {fn.__name__} - {type(exc).__name__}: {exc}")
    raise SystemExit(1 if falliti else 0)
