#!/usr/bin/env python3
"""
Cosecha del "Lexicón de 12.500 voces y locuciones lunfardas..." (A. E. Rodríguez)
publicado en la Plataforma de servicios terminológicos FFyL-UBA (TemaTres / PortalThes).

Flujo:  letra -> IDs de términos -> término + notas -> JSONL

Fuentes, en orden de preferencia (se elige automáticamente la primera que responda):
  1. services.php nativo de TemaTres   (/apps/dicrodriguez/services.php)
  2. API REST de PortalThes            (/vocabs/api/...)
  3. proxy-notes.php del portal        (último recurso)
Para el listado de IDs por letra, si services.php no responde, se parsean las
páginas HTML /vocabs/1032/letter/X (atributo data-term-id).

Caché: cada respuesta se guarda en ./cache/ (se puede cortar y reanudar).

Uso:
  pip install requests beautifulsoup4
  python cosechar_lexicon.py                      # todo, A-Z
  python cosechar_lexicon.py --letras a b --limite 20   # prueba chica
  python cosechar_lexicon.py --salida lexicon.jsonl --delay 1.0
"""

import argparse
import hashlib
import html
import json
import logging
import re
import string
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://terminologias.filo.uba.ar"
VOCAB_PORTAL = "1032"
SERVICES = f"{BASE}/apps/dicrodriguez/services.php"
REST = f"{BASE}/vocabs/api"
PROXY = f"{BASE}/vocabs/common/proxy-notes.php?url={BASE}/vocabs//api"
LETTER_HTML = f"{BASE}/vocabs/{VOCAB_PORTAL}/letter/{{}}"
TERM_PAGE = f"{BASE}/vocabs/{VOCAB_PORTAL}/term/{{}}"

TIPOS_NOTA = {
    "NA": "alcance", "NB": "bibliográfica", "NC": "catalogación",
    "ND": "definición", "NH": "histórica", "NR": "referencia", "NU": "uso",
}

log = logging.getLogger("lexicon")


# --------------------------------------------------------------------------- #
# HTTP con caché, reintentos y pausa
# --------------------------------------------------------------------------- #
class Cliente:
    def __init__(self, cache_dir: Path, delay: float, reintentos: int = 4):
        self.cache = cache_dir
        self.cache.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self.reintentos = reintentos
        self.s = requests.Session()
        self.s.headers["User-Agent"] = (
            "lunfardo-research/1.0 (investigación académica UTN FRA; contacto en el repo)"
        )
        self._ultimo = 0.0

    def _ruta_cache(self, url: str) -> Path:
        return self.cache / (hashlib.sha1(url.encode()).hexdigest() + ".txt")

    def get(self, url: str, usar_cache: bool = True) -> str | None:
        ruta = self._ruta_cache(url)
        if usar_cache and ruta.exists():
            return ruta.read_text(encoding="utf-8")

        for intento in range(1, self.reintentos + 1):
            espera = self.delay - (time.monotonic() - self._ultimo)
            if espera > 0:
                time.sleep(espera)
            self._ultimo = time.monotonic()
            try:
                r = self.s.get(url, timeout=30)
                if r.status_code == 200 and r.text.strip():
                    r.encoding = r.encoding or "utf-8"
                    ruta.write_text(r.text, encoding="utf-8")
                    return r.text
                if r.status_code in (404, 400, 403):
                    log.debug("HTTP %s en %s", r.status_code, url)
                    return None
                log.warning("HTTP %s (intento %d) %s", r.status_code, intento, url)
            except requests.RequestException as e:
                log.warning("Error de red (intento %d) %s: %s", intento, url, e)
            time.sleep(self.delay * 2 ** intento)
        return None

    def get_json(self, url: str) -> dict | list | None:
        txt = self.get(url)
        if txt is None:
            return None
        try:
            return json.loads(txt)
        except json.JSONDecodeError:
            # respuesta no-JSON (HTML de error, XML…): invalidar caché
            self._ruta_cache(url).unlink(missing_ok=True)
            return None


# --------------------------------------------------------------------------- #
# Normalización de respuestas (TemaTres varía según versión)
# --------------------------------------------------------------------------- #
def _items(result) -> list[dict]:
    """Aplana 'result' que puede ser dict-por-id, lista, o dict con sublista."""
    if result is None:
        return []
    if isinstance(result, list):
        return [x for x in result if isinstance(x, dict)]
    if isinstance(result, dict):
        out = []
        for v in result.values():
            if isinstance(v, dict):
                out.append(v)
            elif isinstance(v, list):
                out.extend(x for x in v if isinstance(x, dict))
        return out
    return []


def limpiar_html(texto: str) -> str:
    if not texto:
        return ""
    t = BeautifulSoup(html.unescape(texto), "html.parser").get_text(" ")
    return re.sub(r"\s+", " ", t).strip()


def parsear_termino(data) -> dict | None:
    if not isinstance(data, dict):
        return None
    res = data.get("result", data)
    if isinstance(res, dict) and "term" in res and isinstance(res["term"], dict):
        return res["term"]
    items = _items(res)
    for it in items:
        if "string" in it or "term_id" in it:
            return it
    return None


def parsear_notas(data, term_id) -> list[dict]:
    if data is None:
        return []
    res = data.get("result", data) if isinstance(data, dict) else data
    notas = []
    for n in _items(res):
        txt = n.get("note_text")
        if not txt:
            continue
        tipo = n.get("note_type", "NA")
        notas.append({
            "id": n.get("note_id"),
            "tipo": tipo,
            "tipo_nombre": TIPOS_NOTA.get(tipo, tipo),
            "idioma": n.get("note_lang", "es"),
            "fuente": n.get("note_src") or None,
            "texto_html": txt,
            "texto": limpiar_html(txt),
        })
    return notas


# --------------------------------------------------------------------------- #
# Fuentes
# --------------------------------------------------------------------------- #
class Fuente:
    """Detecta qué endpoint responde y expone fetch_term / fetch_notes."""

    def __init__(self, cli: Cliente, id_prueba: int = 184):
        self.cli = cli
        self.modo = None
        candidatos = {
            "services": self._services_term,
            "rest": self._rest_term,
            "proxy": self._proxy_term,
        }
        for nombre, fn in candidatos.items():
            if parsear_termino(fn(id_prueba)):
                self.modo = nombre
                log.info("Fuente de términos: %s", nombre)
                break
        if not self.modo:
            raise SystemExit(
                "Ningún endpoint respondió para el término de prueba. "
                "Revisá conectividad o si cambió la API."
            )
        self.services_ok = self.modo == "services" or bool(
            self.cli.get_json(f"{SERVICES}?task=fetchVocabularyData&output=json")
        )

    # --- término ---
    def _services_term(self, tid):
        return self.cli.get_json(f"{SERVICES}?task=fetchTerm&arg={tid}&output=json")

    def _rest_term(self, tid):
        return self.cli.get_json(f"{REST}/fetchTerm/{tid}/json/{VOCAB_PORTAL}")

    def _proxy_term(self, tid):
        return self.cli.get_json(f"{PROXY}/fetchTerm/{tid}/json/{VOCAB_PORTAL}")

    def fetch_term(self, tid):
        return parsear_termino(getattr(self, f"_{self.modo}_term")(tid))

    # --- notas ---
    def fetch_notes(self, tid):
        urls = {
            "services": f"{SERVICES}?task=fetchNotes&arg={tid}&output=json",
            "rest": f"{REST}/fetchNotes/{tid}/json/{VOCAB_PORTAL}",
            "proxy": f"{PROXY}/fetchNotes/{tid}/json/{VOCAB_PORTAL}",
        }
        return parsear_notas(self.cli.get_json(urls[self.modo]), tid)

    # --- listado por letra ---
    def ids_por_letra(self, letra: str) -> list[tuple[int, str]]:
        if self.services_ok:
            data = self.cli.get_json(
                f"{SERVICES}?task=letter&arg={letra.lower()}&output=json"
            )
            items = _items(data.get("result") if isinstance(data, dict) else data)
            pares = [
                (int(it["term_id"]), it.get("string", ""))
                for it in items if str(it.get("term_id", "")).isdigit()
            ]
            if pares:
                return pares
            log.info("services.php sin datos para '%s', uso HTML", letra)

        txt = self.cli.get(LETTER_HTML.format(letra.upper()))
        if not txt:
            return []
        sopa = BeautifulSoup(txt, "html.parser")
        return [
            (int(s["data-term-id"]), s.get_text(strip=True))
            for s in sopa.select("span.term-link[data-term-id]")
        ]


# --------------------------------------------------------------------------- #
# Principal
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--letras", nargs="*", default=list(string.ascii_lowercase))
    ap.add_argument("--salida", default="lexicon_rodriguez.jsonl")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--delay", type=float, default=0.7, help="segundos entre requests")
    ap.add_argument("--limite", type=int, default=0, help="máx. términos por letra (0 = todos)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    cli = Cliente(Path(args.cache), args.delay)
    fuente = Fuente(cli)

    salida = Path(args.salida)
    hechos = set()
    if salida.exists():  # reanudar
        with salida.open(encoding="utf-8") as f:
            for linea in f:
                try:
                    hechos.add(json.loads(linea)["term_id"])
                except (json.JSONDecodeError, KeyError):
                    pass
        log.info("Reanudando: %d términos ya en %s", len(hechos), salida)

    total, sin_notas, fallidos = 0, 0, []
    with salida.open("a", encoding="utf-8") as out:
        for letra in args.letras:
            pares = fuente.ids_por_letra(letra)
            if args.limite:
                pares = pares[: args.limite]
            log.info("Letra %s: %d términos", letra.upper(), len(pares))

            for tid, cadena in pares:
                if tid in hechos:
                    continue
                term = fuente.fetch_term(tid)
                if not term:
                    fallidos.append(tid)
                    continue
                notas = fuente.fetch_notes(tid)
                if not notas:
                    sin_notas += 1
                registro = {
                    "term_id": tid,
                    "termino": term.get("string") or cadena,
                    "letra": letra.lower(),
                    "es_locucion": " " in (term.get("string") or cadena).strip(),
                    "definiciones": [n["texto"] for n in notas if n["tipo"] in ("NA", "ND")],
                    "notas": notas,
                    "fecha_creacion": term.get("date_create"),
                    "fecha_modificacion": term.get("date_mod"),
                    "url": TERM_PAGE.format(tid),
                    "fuente_api": fuente.modo,
                }
                out.write(json.dumps(registro, ensure_ascii=False) + "\n")
                out.flush()
                hechos.add(tid)
                total += 1
                if total % 100 == 0:
                    log.info("… %d términos guardados", total)

    log.info("Listo: %d nuevos | %d sin notas | %d fallidos", total, sin_notas, len(fallidos))
    if fallidos:
        Path("fallidos.txt").write_text("\n".join(map(str, fallidos)), encoding="utf-8")
        log.info("IDs fallidos en fallidos.txt (volvé a correr para reintentar)")


if __name__ == "__main__":
    main()
