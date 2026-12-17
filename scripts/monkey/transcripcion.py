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


CABECERA = normalizar("JUZGADO DE PRIMERA INSTANCIA Nº 3 - FICTICIO")
PIE = normalizar("Documento ficticio - no válido")


def _metricas(items: list[dict], esperado: str = "") -> dict:
    """Datos por documento a partir de las páginas de `GET /documents/{id}/pages`."""
    paginas = [p for p in items or [] if isinstance(p, dict)]
    transcrito = texto_de_paginas(paginas)
    norm = normalizar(transcrito)
    tiempos = [float(p["tiempo"]) for p in paginas
               if isinstance(p.get("tiempo"), (int, float))]
    contrastes = [float(p["contraste_bruto"]) for p in paginas
                  if isinstance(p.get("contraste_bruto"), (int, float))]
    dudosas = sum(1 for p in paginas for d in (p.get("diferencias") or [])
                  if isinstance(d, dict) and d.get("diff"))
    total = len(paginas)
    datos = {
        "caracteres_esperados": len(normalizar(esperado)) if esperado else None,
        "caracteres_transcritos": len(norm),
        "paginas": total,
        "tiempo_ocr_s": round(sum(tiempos), 1) if tiempos else None,
        "tiempo_pagina_max_s": round(max(tiempos), 1) if tiempos else None,
        "contraste_min": round(min(contrastes), 1) if contrastes else None,
        "dudosas": dudosas,
        "tablas": sum(len(p.get("tablas") or []) for p in paginas),
        "imagenes": sum(len(p.get("imagenes") or []) for p in paginas),
        "cabecera": CABECERA in norm,
        "pie": total > 0 and PIE in norm and all(
            f"pagina{n}de{total}" in norm for n in range(1, total + 1)),
    }
    if esperado:
        datos["calidad"] = round(similitud(esperado, transcrito), 3)
    return datos


def leer_paginas(cliente, url: str, cabeceras: dict,
                 doc_id: str) -> tuple[list[dict] | None, str]:
    try:
        r = cliente.get(f"{url}/documents/{doc_id}/pages", headers=cabeceras, timeout=60)
    except Exception as e:  # red, timeout o conexión cortada durante la lectura
        return None, f"no se pudo leer la transcripción: {type(e).__name__}: {e}"[:200]
    if r.status_code != 200:
        return None, f"no se pudo leer la transcripción: HTTP {r.status_code}"
    return (r.json() or {}).get("items") or [], ""


def medir(cliente, url: str, cabeceras: dict, doc_id: str, esperado: str,
          minimo: float = UMBRAL) -> tuple[float | None, str, dict]:
    """Lee las páginas transcritas y devuelve (calidad, nota, detalle) para el informe."""
    items, error = leer_paginas(cliente, url, cabeceras, doc_id)
    if items is None:
        return None, error, {"caracteres_esperados": len(normalizar(esperado)),
                             "error": error}
    datos = _metricas(items, esperado)
    valor = datos["calidad"]
    nota = f"similitud {valor:.2f} · {datos['caracteres_transcritos']} caracteres transcritos"
    if valor < minimo:
        nota = f"bajo el mínimo {minimo:.2f} · {nota}"
    return valor, nota, datos


def detalle_documento(cliente, url: str, cabeceras: dict, doc_id: str) -> dict:
    """Páginas, tiempos y marcas de un documento sin texto esperado (p. ej. malicioso)."""
    items, error = leer_paginas(cliente, url, cabeceras, doc_id)
    if items is None:
        return {"error": error}
    return _metricas(items)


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

    valor, nota, det = medir(Falso(), "http://app/api/v1", {}, "d", "primero")
    assert valor == 1.0 and "1.00" in nota
    assert det["caracteres_esperados"] == 7 and det["caracteres_transcritos"] == 7
    assert det["paginas"] == 1 and det["tiempo_ocr_s"] is None

    cabecera = "JUZGADO DE PRIMERA INSTANCIA Nº 3 - FICTICIO\nDocumento ficticio - no válido"
    det = _metricas([
        {"texto": f"{cabecera}\nPágina 1 de 2", "tiempo": 2.5, "contraste_bruto": 120,
         "diferencias": [{"diff": True}, {"diff": False}], "tablas": [{}], "imagenes": []},
        {"texto": f"{cabecera}\nPágina 2 de 2", "tiempo": 3.5, "contraste_bruto": 90,
         "diferencias": [], "tablas": [], "imagenes": [{}]},
    ])
    assert det["cabecera"] and det["pie"] and det["paginas"] == 2
    assert det["tiempo_ocr_s"] == 6.0 and det["tiempo_pagina_max_s"] == 3.5
    assert det["contraste_min"] == 90 and det["dudosas"] == 1
    assert det["tablas"] == 1 and det["imagenes"] == 1
    assert "calidad" not in det
    print("ok: similitud de transcripción y lectura de páginas")


if __name__ == "__main__":
    if "--check" in sys.argv:
        _check()
    else:
        raise SystemExit("Uso: transcripcion.py --check")
