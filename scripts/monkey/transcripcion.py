"""Compara la transcripción del OCR real con el texto esperado del corpus.

Con mocks (OCR_MOCK=1) no se usa: el texto sale de la capa del PDF o del mock. En la pista
real (MONKEY_CALIDAD_OCR=1) se pide a la app el texto de cada página y se mide la similitud
con el texto del PDF vectorial antes de escanear (o del propio PDF si es vectorial).

La medida es el F1 del multiconjunto de 4-gramas de caracteres normalizados (minúsculas,
sin acentos ni signos): tolera el orden de lectura distinto (columnas, tablas) y errores
aislados de OCR sin dejar pasar una transcripción vacía o inventada.

    python scripts/monkey/transcripcion.py --check
"""

import io
import re
import sys
import unicodedata
from collections import Counter

import pypdfium2 as pdfium

GRAMA = 4
UMBRAL = 0.6


def texto_de_pdf(datos: bytes) -> str:
    """Capa de texto de un PDF vectorial; "" si es solo imagen o no se puede abrir."""
    try:
        doc = pdfium.PdfDocument(io.BytesIO(datos))
        return "\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc)))
    except Exception:  # 4xx esperados en el corpus roto: sin texto no hay calidad que medir
        return ""


def normalizar(texto: str) -> str:
    """Minúsculas sin acentos ni signos, solo letras y cifras sin espacios."""
    sin = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", sin.lower())


def _gramas(texto: str) -> Counter:
    return Counter(texto[i:i + GRAMA] for i in range(len(texto) - GRAMA + 1))


def similitud(esperado: str, transcrito: str) -> float:
    """F1 de 4-gramas de caracteres entre lo esperado y lo transcrito (0..1)."""
    a, b = normalizar(esperado), normalizar(transcrito)
    if not a:
        return 1.0 if not b else 0.0
    if len(a) < GRAMA or len(b) < GRAMA:
        return 0.0
    ga, gb = _gramas(a), _gramas(b)
    comunes = sum((ga & gb).values())
    return 2 * comunes / (sum(ga.values()) + sum(gb.values()))


def texto_de_paginas(items: list[dict]) -> str:
    """Junta el texto de todas las páginas; si hay bloques usa los bloques, no `texto` dos veces."""
    partes = []
    for pagina in items or []:
        bloques = [b.get("texto") or "" for b in (pagina.get("bloques") or [])
                   if isinstance(b, dict)]
        partes.append("\n".join(bloques).strip() or (pagina.get("texto") or ""))
    return "\n".join(partes)


def medir(cliente, url: str, cabeceras: dict, doc_id: str, esperado: str,
          minimo: float = UMBRAL) -> tuple[float | None, str]:
    """Lee las páginas transcritas por la app y devuelve (calidad, nota) para el informe."""
    try:
        r = cliente.get(f"{url}/documents/{doc_id}/pages", headers=cabeceras, timeout=60)
    except Exception as e:  # red, timeout o conexión cortada durante la lectura
        return None, f"no se pudo leer la transcripción: {type(e).__name__}: {e}"[:200]
    if r.status_code != 200:
        return None, f"no se pudo leer la transcripción: HTTP {r.status_code}"
    transcrito = texto_de_paginas((r.json() or {}).get("items") or [])
    valor = similitud(esperado, transcrito)
    nota = f"similitud {valor:.2f} · {len(transcrito)} caracteres transcritos"
    if valor < minimo:
        nota = f"bajo el mínimo {minimo:.2f} · {nota}"
    return round(valor, 3), nota


def _check() -> None:
    assert normalizar("Página Nº 3, acentúó") == "paginano3acentuo"
    assert similitud("Solicitud de justicia gratuita", "solicitud de justicia gratuita") == 1.0
    assert similitud("abc", "") == 0.0
    assert similitud("abc", "xyz") == 0.0
    # El orden de lectura distinto (dos columnas o tabla) no hunde la medida.
    assert similitud("columna izquierda columna derecha",
                     "columna derecha columna izquierda") > 0.9
    # Un error de OCR aislado tampoco; basura sí.
    assert similitud("Documento ficticio de prueba", "Documento ficticio de pruebo") > 0.8
    assert similitud("Documento ficticio de prueba", "zzzzzzzzzzzzzzzzzzzzzzzz") < 0.1
    paginas = [{"texto": "primero", "bloques": [{"texto": "primero"}, {"texto": "segundo"}]},
               {"texto": "tercero", "bloques": []}]
    assert texto_de_paginas(paginas) == "primero\nsegundo\ntercero"

    class Falso:
        status_code = 200

        def get(self, url, headers=None, timeout=None):
            assert url == "http://app/api/v1/documents/d/pages"
            return self

        def json(self):
            return {"items": [{"texto": "primero", "bloques": [{"texto": "primero"}]}]}

    valor, nota = medir(Falso(), "http://app/api/v1", {}, "d", "primero")
    assert valor == 1.0 and "1.00" in nota
    print("ok: similitud de transcripción y lectura de páginas")


if __name__ == "__main__":
    if "--check" in sys.argv:
        _check()
    else:
        raise SystemExit("Uso: transcripcion.py --check")
