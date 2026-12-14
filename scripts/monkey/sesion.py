"""Abre el informe de una sesión de monkey con la versión y el estado del entorno.

Plan: vault/Proyecto/Pruebas de mono (monkey testing).md, puntos 5 y 6. No lanza ninguna
prueba: solo crea el fichero donde se anota la sesión.

    python scripts/monkey/sesion.py "Subida de ficheros"
    python scripts/monkey/sesion.py "Contratos de API" --salida C:\\temp\\monkey
"""

import subprocess
import sys
from datetime import date
from pathlib import Path

PLANTILLA = """# Monkey test — {capa} — {fecha}

- **Commit**: `{commit}`
- **Entorno**: {entorno}
- **Capa**: {capa}

## Casos ejecutados

| # | Caso | Petición | Respuesta | Esperado | Impacto | Reproducible | Notas |
|---|---|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |  |

## Comprobación de la base de datos

- Documentos en estados imposibles:
- Revisiones duplicadas:
- Auditoría sin evento:

## Resumen

- Casos ejecutados:
- Graves:
- Medios:
- Leves:
"""


def _ejecutar(*cmd: str) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        return (r.stdout or r.stderr).strip() or "(sin salida)"
    except (OSError, subprocess.SubprocessError) as e:
        return f"(no disponible: {e})"


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    capa = argv[0]
    salida = Path(".")
    if "--salida" in argv:
        salida = Path(argv[argv.index("--salida") + 1])
    salida.mkdir(parents=True, exist_ok=True)
    hoy = date.today().isoformat()
    slug = "".join(c if c.isalnum() else "-" for c in capa.lower()).strip("-")[:40]
    destino = salida / f"monkey-{hoy}-{slug}.md"
    destino.write_text(PLANTILLA.format(
        capa=capa, fecha=hoy,
        commit=_ejecutar("git", "rev-parse", "--short", "HEAD"),
        entorno=_ejecutar("docker", "compose", "ps").replace("\n", "<br>")), encoding="utf-8")
    print(destino)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
