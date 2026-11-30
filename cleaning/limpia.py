#!/usr/bin/env python3
"""
Elimina del archivo TXT todos los registros del tipo:
    Página XXX de XXX
donde XXX es un número (1 a 700).

Uso:
    python eliminar_paginas.py entrada.txt [salida.txt]

Si no se indica salida, se genera <entrada>_limpio.txt.
"""

import re
import sys
from pathlib import Path

# Admite "Página" o "Pagina", mayúsculas/minúsculas y espacios variables.
PATRON = re.compile(r"P[áa]gina\s+\d{1,3}\s+de\s+\d{1,3}", re.IGNORECASE)


def leer_texto(ruta: Path) -> tuple[str, str]:
    """Lee el archivo probando codificaciones comunes."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return ruta.read_text(encoding=enc), enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo decodificar {ruta}")


def limpiar(texto: str) -> tuple[str, int]:
    lineas_salida = []
    eliminados = 0
    for linea in texto.splitlines():
        coincidencias = PATRON.findall(linea)
        if not coincidencias:
            lineas_salida.append(linea)
            continue
        eliminados += len(coincidencias)
        resto = PATRON.sub("", linea)
        # Si la línea solo contenía el registro, se descarta entera.
        if resto.strip():
            lineas_salida.append(resto.rstrip())
    return "\n".join(lineas_salida) + "\n", eliminados


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    entrada = Path(sys.argv[1])
    salida = Path(sys.argv[2]) if len(sys.argv) > 2 else entrada.with_name(
        f"{entrada.stem}_limpio{entrada.suffix}"
    )

    texto, enc = leer_texto(entrada)
    limpio, eliminados = limpiar(texto)
    salida.write_text(limpio, encoding=enc)

    print(f"Registros eliminados: {eliminados}")
    print(f"Archivo generado: {salida}")


if __name__ == "__main__":
    main()