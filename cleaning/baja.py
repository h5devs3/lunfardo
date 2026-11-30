#!/usr/bin/env python3
"""
Inserta un salto de línea después de un punto (y elimina el espacio que lo
seguía) cuando lo que viene a continuación es una secuencia de palabras en
MAYÚSCULAS que suma al menos 3 letras mayúsculas.

Cubre, entre otros:
    ". XXX"          ->  ". ARZOBISPO:"
    ". X XX"         ->  ". A LA ORDEN:"
    ". XX X..."      ->  ". AS DE BASTOS:"
    ". ¡XXX"         ->  ". ¡ANDASCA!:"

No corta en frases normales como ". Otra frase" o ". ¡Araca!", porque una
palabra que sigue en minúsculas no cuenta como palabra en mayúsculas.

Uso:
    python3 cortar_mayusculas.py entrada.txt [salida.txt]

Si no se indica salida, se genera <entrada>_cortado.txt.
"""

import re
import sys
from pathlib import Path

MIN_MAYUSCULAS = 3

# Mayúsculas y minúsculas, incluidas acentuadas y Ñ/ñ.
M = r"A-ZÀ-ÖØ-Þ"
m = r"a-zß-öø-ÿ"
# Cualquier espacio horizontal (común, tabulación, espacio duro U+00A0...),
# pero NO saltos de línea.
ESP = r"[^\S\r\n]"
# Signos de apertura opcionales antes de las mayúsculas: ¡ ¿ " “ « ( [ '
ABRE = r"[¡¿\"“«(\[']*"

# Palabra en mayúsculas: una o más mayúsculas NO seguidas de minúscula.
PALABRA = rf"[{M}]+(?![{m}])"

PATRON = re.compile(
    rf"\.{ESP}+(?={ABRE}(?P<seq>{PALABRA}(?:{ESP}+{PALABRA})*))"
)


def leer_texto(ruta: Path) -> tuple[str, str]:
    """Lee el archivo probando codificaciones comunes."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return ruta.read_text(encoding=enc), enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo decodificar {ruta}")


def cortar(texto: str) -> tuple[str, int]:
    cortes = 0

    def reemplazo(mt: re.Match) -> str:
        nonlocal cortes
        letras = sum(c.isupper() for c in mt.group("seq"))
        if letras >= MIN_MAYUSCULAS:
            cortes += 1
            return ".\n"
        return mt.group(0)  # no cumple: se deja igual

    return PATRON.sub(reemplazo, texto), cortes


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    entrada = Path(sys.argv[1])
    salida = Path(sys.argv[2]) if len(sys.argv) > 2 else entrada.with_name(
        f"{entrada.stem}_cortado{entrada.suffix}"
    )

    texto, enc = leer_texto(entrada)
    nuevo, cortes = cortar(texto)

    enc_salida = "utf-8" if enc == "utf-8-sig" else enc
    salida.write_text(nuevo, encoding=enc_salida)

    print(f"Cortes realizados: {cortes}")
    print(f"Archivo generado: {salida}")


if __name__ == "__main__":
    main()