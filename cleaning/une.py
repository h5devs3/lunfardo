#!/usr/bin/env python3
"""
Une renglones de un TXT según su primera letra.

Reglas (para cada renglón):
  - Empieza con la LETRA DE CONTROL -> queda como renglón nuevo.
  - Empieza con "¡"                 -> no se toca, queda como renglón nuevo.
  - Empieza con cualquier otro carácter -> se agrega al final del renglón
    anterior, precedido por un espacio.
  - Renglón vacío                   -> se descarta.

La primera letra se toma ignorando espacios o tabulaciones iniciales.

Uso:
    python3 unir_renglones.py entrada.txt B [salida.txt]

Si no se indica salida, se genera <entrada>_unido.txt.
"""

import sys
from pathlib import Path

CARACTER_EXCEPCION = "¡"


def leer_texto(ruta: Path) -> tuple[str, str]:
    """Lee el archivo probando codificaciones comunes."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return ruta.read_text(encoding=enc), enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo decodificar {ruta}")


def unir(texto: str, control: str) -> tuple[list[str], int]:
    resultado: list[str] = []
    unidos = 0

    for linea in texto.splitlines():
        contenido = linea.strip()
        if not contenido:
            continue  # renglón vacío

        primera = contenido[0]

        if primera == control or primera == CARACTER_EXCEPCION or not resultado:
            # Renglón nuevo (o primer renglón del archivo, que no tiene anterior)
            resultado.append(contenido)
        else:
            resultado[-1] = f"{resultado[-1]} {contenido}"
            unidos += 1

    return resultado, unidos


def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)

    entrada = Path(sys.argv[1])
    control = sys.argv[2]
    if len(control) != 1:
        sys.exit("Error: la letra de control debe ser un único carácter (ej.: B).")

    salida = Path(sys.argv[3]) if len(sys.argv) > 3 else entrada.with_name(
        f"{entrada.stem}_unido{entrada.suffix}"
    )

    texto, enc = leer_texto(entrada)
    lineas, unidos = unir(texto, control)
    enc_salida = "utf-8" if enc == "utf-8-sig" else enc
    salida.write_text("\n".join(lineas) + "\n", encoding=enc_salida)

    print(f"Letra de control: {control}")
    print(f"Renglones unidos al anterior: {unidos}")
    print(f"Renglones resultantes: {len(lineas)}")
    print(f"Archivo generado: {salida}")


if __name__ == "__main__":
    main()