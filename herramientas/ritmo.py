# -*- coding: utf-8 -*-
"""¿Los clips hablados van a salir BIEN? Se corre ANTES de generar los videos.

  <python de la skill> ritmo.py <trabajo>     mira prompts.json: palabras y segundos de cada clip hablado

Tienen que hablar fluido, ritmo de TikTok (22-12 Jeis), y decir la frase ENTERA (29-12: cinco clips se cortaron en la
última palabra y uno llegó al editor). Las dos cosas a la vez se logran así:
  · segundos = 0,5 + palabras ÷ (ritmo de la voz) + 0,7, redondeado para arriba, mínimo 4. El medio segundo es lo que
    tarda en arrancar y el 0,7 es aire al final, que el editor corta;
  · el ritmo de la voz cambia con cada persona: el hombre de 50 de Ramón habla a 3,0 palabras por segundo y el de
    MenLab a 3,7. Mientras no se sepa, 3,0 (la mediana de 67 clips). Con los 2 clips de prueba, revisar_clips.py mide
    la voz de este trabajo y dice qué número poner en prompts.json: "ritmo_voz": 3.6 (arriba, al lado de "grupos");
  · con 3,0: 9 o 10 palabras → 5 s · 17 palabras → 7 s. Con 3,7: 17 palabras → 6 s.
Avisa si al clip le FALTAN segundos (se corta la última palabra) o le SOBRAN más de uno (estira la frase y habla lento).
No se miran: los clips de menos de 6 palabras (dos o tres palabras en una voz en off son otro caso) ni los que llevan
"ritmo": "lento" en prompts.json (cuando el guion pide hablar despacio).
Sale con 1 si hay algo para arreglar."""
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun  # noqa: E402

MINIMO = 6


def voz_de(base):
    """Palabras por segundo de la voz de este trabajo: "ritmo_voz" de prompts.json (entre 2,5 y 4,2); si no está, 3,0."""
    try:
        r = float(comun.leer_json(Path(base) / "prompts.json", {}).get("ritmo_voz") or 0)
    except (TypeError, ValueError):
        r = 0
    return min(4.2, max(2.5, r)) if r else 3.0


def justos(n, voz=3.0):
    """Los segundos que hay que pedir para n palabras con esa voz."""
    return min(10, max(4, math.ceil(0.5 + n / voz + 0.7 - 1e-9)))


def palabras(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.findall(r"[a-zñ0-9]+", "".join(ch for ch in s if unicodedata.category(ch) != "Mn"))


def dialogo(texto):
    m = re.search(r"Dice SOLO este texto[^:]*:\s*[\"“«](.+?)[\"”»]\s*(?:\n|$)", texto or "", re.S)
    return m.group(1).strip() if m else ""


def segundos_de(p):
    for v in (p.get("duracion"), p.get("segundos")):
        try:
            if v:
                return int(round(float(v)))
        except (TypeError, ValueError):
            pass
    m = re.search(r"(\d+)\s*(?:s\b|seg)", "%s %s" % (p.get("titulo", ""), (p.get("text") or "")[:300]))
    return int(m.group(1)) if m else 0


def mirar(base, p):
    """(palabras, segundos pedidos, segundos justos, problema o "") de un clip de prompts.json."""
    n = len(palabras(dialogo(p.get("text", ""))))
    seg = segundos_de(p)
    if n < MINIMO or not seg or str(p.get("ritmo", "")).lower() == "lento":
        return n, seg, 0, ""
    justo = justos(n, voz_de(base))
    if seg < justo:
        return n, seg, justo, "se va a CORTAR la última palabra: %d palabras en %d s. Pedir %d s" % (n, seg, justo)
    if seg > justo + 1:
        return n, seg, justo, "va a hablar LENTO: %d palabras en %d s. Pedir %d s" % (n, seg, justo)
    return n, seg, justo, ""


def revisar(base, solo=None):
    """Lista de (id, problema) de los clips hablados de prompts.json que no van a salir fluidos."""
    out = []
    for g in comun.leer_json(Path(base) / "prompts.json", {}).get("grupos", []):
        for p in g.get("prompts", []):
            if solo and str(p.get("id")) not in solo:
                continue
            pr = mirar(base, p)[3]
            if pr:
                out.append((str(p.get("id")), pr))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(5)
    base = Path(sys.argv[1]).resolve()
    grupos = comun.leer_json(base / "prompts.json", {}).get("grupos", [])
    if not grupos:
        print("No hay prompts.json en %s" % base); sys.exit(5)
    print("Voz de este trabajo: %.1f palabras por segundo%s" % (voz_de(base), "" if comun.leer_json(base / "prompts.json", {}).get("ritmo_voz")
          else " (sin medir: es la de siempre; con los clips de prueba, revisar_clips.py dice la real)"))
    mal = 0
    for g in grupos:
        for p in g.get("prompts", []):
            n, seg, justo, pr = mirar(base, p)
            if not n:
                continue
            if pr:
                mal += 1
            print("  %-10s %2d palabras · %2s s%s" % (p.get("id"), n, seg or "?", ("  ⚠ " + pr) if pr else
                                                     ("  (corto o lento a propósito: no se mira)" if not justo else "  bien")))
    print("ARREGLAR %d clip%s: cambiar los segundos en prompts.json (en «duracion» y en el texto del prompt). Si el guion pide "
          "hablar despacio en ese clip: \"ritmo\": \"lento\"." % (mal, "" if mal == 1 else "s") if mal else "TODOS BIEN: ni cortados ni lentos.")
    sys.exit(1 if mal else 0)
