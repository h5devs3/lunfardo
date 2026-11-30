#!/usr/bin/env python3
"""
Reporta todas las líneas de un TXT que contienen 2 o más símbolos ":".

Para cada línea muestra: número de línea, cantidad de ":" y el contenido.

Uso:
    python3 buscar_dos_puntos.py entrada.txt [reporte.txt]

Si se indica un archivo de reporte, además de mostrarlo en pantalla lo guarda
en ese archivo.
"""

import sys
from pathlib import Path

SIMBOLO = ":"
MINIMO = 2


def leer_texto(ruta: Path) -> str:
    """Lee el archivo probando codificaciones comunes."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return ruta.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo decodificar {ruta}")


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    entrada = Path(sys.argv[1])
    reporte = Path(sys.argv[2]) if len(sys.argv) > 2 else None

    lineas = leer_texto(entrada).splitlines()
    encontradas = []
    for num, linea in enumerate(lineas, start=1):
        cantidad = linea.count(SIMBOLO)
        if cantidad >= MINIMO:
            encontradas.append(f"Línea {num} ({cantidad} '{SIMBOLO}'): {linea}")

    resumen = (
        f"Líneas analizadas: {len(lineas)}\n"
        f"Líneas con {MINIMO} o más '{SIMBOLO}': {len(encontradas)}"
    )
    salida = "\n".join(encontradas + ["", resumen]) if encontradas else resumen
    print(salida)

    if reporte:
        reporte.write_text(salida + "\n", encoding="utf-8")
        print(f"\nReporte guardado en: {reporte}")


if __name__ == "__main__":
    main()