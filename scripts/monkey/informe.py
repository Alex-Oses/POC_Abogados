"""Informe de calidad y tiempos del monkey con OCR real.

Se genera solo cuando el runner corre con `MONKEY_CALIDAD_OCR=1` (pista real, nunca en
mocks). Toma los datos por documento recogidos por `run.py` y los agrupa por temas para
ver de un vistazo qué tal van las tablas, las tipografías, los encabezados, los defectos
de escaneo o los PDFs maliciosos, además de los tiempos de cada documento.

    python scripts/monkey/informe.py --check
"""

import json
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path

UMBRAL = 0.6
TEMAS = (
    "Volumen y páginas",
    "Escaneos limpios y encabezados",
    "Defectos de escaneo",
    "Tablas y maquetación",
    "Maquetación (hojas, giros, márgenes)",
    "Tipografías",
    "Texto seleccionable",
    "Estructura y PDFs rotos",
    "Maliciosos, activos y polyglot",
    "Imágenes",
    "Auxiliares",
    "Otros",
)
SCAN_THEMES = {"Volumen y páginas", "Escaneos limpios y encabezados", "Defectos de escaneo"}
PELIGROSOS = {
    "estructura/pdf_bomba_flate_64mb.pdf",
    "estructura/pdf_5000_anotaciones.pdf",
    "estructura/pdf_formulario_1000_campos.pdf",
    "estructura/pdf_anidamiento_500.pdf",
    "estructura/pdf_kids_ciclico.pdf",
}


def tema_de(ruta: str, seccion: str) -> str:
    if seccion == "base":
        if ruta == "pdf_100_paginas.pdf":
            return "Volumen y páginas"
        if ruta == "pdf_escaneado_limpio.pdf":
            return "Escaneos limpios y encabezados"
        if ruta.startswith("pdf_escaneado_"):
            return "Defectos de escaneo"
        if ruta.startswith(("png_", "jpg_")):
            return "Imágenes"
        if ruta == "pdf_con_javascript.pdf":
            return "Maliciosos, activos y polyglot"
        return "Estructura y PDFs rotos"
    if seccion in ("enorme", "nombres", "ui"):
        return "Auxiliares"
    if seccion != "tortura":
        return "Otros"
    if ruta.startswith("texto-seleccionable/"):
        return "Texto seleccionable"
    if ruta.startswith("escaneo/"):
        if ruta.startswith("escaneo/tabla_"):
            return "Tablas y maquetación"
        if any(x in ruta for x in ("limpio_", "encabezado_pie", "nombre_con_espacios",
                                   "importe_con_euro", "dos_columnas_escaneado")):
            return "Escaneos limpios y encabezados"
        return "Defectos de escaneo"
    if ruta.startswith("tipografia/"):
        return "Tipografías"
    if ruta.startswith("maqueta/"):
        return "Tablas y maquetación" if "tabla" in ruta else "Maquetación (hojas, giros, márgenes)"
    if ruta.startswith("estructura/"):
        return "Maliciosos, activos y polyglot" if ruta in PELIGROSOS else "Estructura y PDFs rotos"
    if ruta.startswith(("activo/", "polyglot/")):
        return "Maliciosos, activos y polyglot"
    if ruta.startswith("imagen/"):
        return "Imágenes"
    return "Otros"


def tipo_de(ruta: str, seccion: str) -> str:
    if seccion == "base":
        if ruta == "pdf_100_paginas.pdf" or ruta.startswith("pdf_escaneado_"):
            return "escaneo"
        if ruta.startswith(("png_", "jpg_")):
            return "imagen"
        return "vectorial" if ruta.startswith("pdf_") else "otro"
    if seccion == "tortura":
        if ruta.startswith("texto-seleccionable/"):
            return "vectorial"
        if ruta.startswith(("escaneo/", "tipografia/", "maqueta/")):
            return "escaneo"
        if ruta.startswith("imagen/"):
            return "imagen"
        return "vectorial" if ruta.endswith((".pdf", ".jpg")) else "otro"
    return "otro"


def gravedad_de(doc: dict, umbral: float) -> str:
    if doc.get("gravedad") == "grave":
        return "grave"
    estado = doc.get("estado_ocr") or ""
    if estado.startswith(("sin terminar", "ocr fallido")):
        return "medio"
    if doc.get("calidad") is not None and doc["calidad"] < umbral:
        return "medio"
    return doc.get("gravedad") or ("grave" if (doc.get("http") or 0) >= 500 or
                                   doc.get("http") is None else "ok")


def _celda(valor) -> str:
    if valor is None:
        return "—"
    return "".join(c for c in str(valor) if c >= " ").replace("|", "\\|")


def _tabla(cabeceras: tuple[str, ...], filas: list[list[str]]) -> list[str]:
    lineas = ["| " + " | ".join(cabeceras) + " |", "|" + "---|" * len(cabeceras)]
    lineas += ["| " + " | ".join(_celda(c) for c in fila) + " |" for fila in filas]
    return lineas


def _s(valor) -> str:
    return f"{valor:.1f} s" if isinstance(valor, (int, float)) else "—"


def _f1(valor) -> str:
    return f"{valor:.2f}" if isinstance(valor, (int, float)) else "—"


def _diagnostico(valor: float, umbral: float) -> str:
    return "alta" if valor >= 0.85 else "aceptable" if valor >= umbral else "baja"


def _p95(valores: list[float]) -> float:
    orden = sorted(valores)
    return orden[max(0, math.ceil(0.95 * len(orden)) - 1)]


def _calidad_celda(doc: dict, umbral: float) -> str:
    valor = doc.get("calidad")
    if valor is not None:
        return f"{valor:.2f} · {_diagnostico(valor, umbral)}"
    if (doc.get("estado_ocr") or "").startswith(("sin terminar", "ocr fallido")):
        return "— (OCR no completado)"
    if doc.get("error"):
        return "— (error de lectura)"
    if not doc.get("doc_id"):
        return "— (sin documento)"
    return "— (sin texto esperado)"


def _tiempo_pagina(doc: dict):
    paginas = doc.get("paginas")
    if isinstance(paginas, int) and paginas > 0 and isinstance(doc.get("tiempo_ocr_s"), (int, float)):
        return round(doc["tiempo_ocr_s"] / paginas, 1)
    return None


def _observacion(doc: dict) -> str:
    partes = []
    if doc.get("nota_calidad"):
        partes.append(str(doc["nota_calidad"]))
    if doc.get("riesgo"):
        partes.append(str(doc["riesgo"]))
    if doc.get("error"):
        partes.append(str(doc["error"]))
    if doc.get("nota") and not doc.get("doc_id"):
        partes.append(str(doc["nota"])[:120])
    if doc.get("dudosas"):
        partes.append(f"{doc['dudosas']} palabras dudosas")
    if doc.get("tablas"):
        partes.append(f"{doc['tablas']} tabla(s)")
    if doc.get("contraste_min") is not None and tipo_de(doc["ruta"], doc.get("seccion", "")) == "escaneo":
        partes.append(f"contraste mín. {doc['contraste_min']:.0f}")
    if doc.get("app_viva") is False:
        partes.append("la app no responde tras el documento")
    return "; ".join(partes) or "—"


def _efecto(doc: dict) -> str:
    http = doc.get("http")
    estado = doc.get("estado_ocr") or ""
    if isinstance(http, int) and 400 <= http < 500:
        texto = f"rechazado limpiamente (HTTP {http})"
    elif estado.startswith("ocr_completado"):
        texto = f"aceptado; OCR completado ({doc.get('paginas', '?')} pág.)"
    elif estado.startswith(("sin terminar", "ocr fallido")):
        texto = f"aceptado; {estado}"
    elif http == 202:
        texto = "aceptado (HTTP 202)"
    elif http is None:
        texto = "sin respuesta"
    elif http >= 500:
        texto = f"error del servidor (HTTP {http})"
    else:
        texto = f"HTTP {http}"
    if doc.get("app_viva") is False:
        texto += "; la app no responde después"
    return texto


def _tabla_documentos(docs: list[dict], umbral: float, scan: bool = False) -> list[str]:
    cabeceras = ["Ruta", "Tipo", "Esperado", "Resultado", "Calidad (F1)",
                 "Car. norm. esp./trans.", "Págs", "T total", "T OCR", "T/pág"]
    if scan:
        cabeceras.append("Cabecera/pie")
    cabeceras.append("Observación")
    filas = []
    for d in docs:
        gravedad = gravedad_de(d, umbral)
        http = d.get("http")
        resultado = f"{gravedad} ({http if http is not None else '—'})"
        chars = (f"{d['caracteres_esperados']}/{d['caracteres_transcritos']}"
                 if d.get("caracteres_esperados") is not None
                 and d.get("caracteres_transcritos") is not None else "—")
        fila = [f"`{d['ruta']}`", tipo_de(d["ruta"], d.get("seccion", "")), d.get("esperado", "—"),
                resultado, _calidad_celda(d, umbral), chars,
                d.get("paginas", "—"), _s(d.get("tiempo_total_s")),
                _s(d.get("tiempo_ocr_s")), _s(_tiempo_pagina(d))]
        if scan:
            cab = "sí" if d.get("cabecera") else "no"
            pie = "sí" if d.get("pie") else "no"
            fila.append(f"{cab}/{pie}")
        fila.append(_observacion(d))
        filas.append(fila)
    return _tabla(tuple(cabeceras), filas)


def _tabla_riesgo(docs: list[dict], umbral: float) -> list[str]:
    cabeceras = ("Ruta", "Riesgo", "Esperado", "HTTP", "Estado final", "F1",
                 "Págs", "T total", "T OCR", "App viva", "Efecto observado")
    filas = []
    for d in docs:
        estado = d.get("estado_ocr") or ("rechazado" if isinstance(d.get("http"), int)
                                         and 400 <= d["http"] < 500 else "—")
        filas.append([f"`{d['ruta']}`", d.get("riesgo") or "—",
                      d.get("esperado", "—"),
                      d.get("http", "—"), estado, _f1(d.get("calidad")),
                      d.get("paginas", "—"), _s(d.get("tiempo_total_s")),
                      _s(d.get("tiempo_ocr_s")),
                      "sí" if d.get("app_viva") is True else
                      "no" if d.get("app_viva") is False else "—",
                      _efecto(d)])
    return _tabla(cabeceras, filas)


def _tabla_auxiliares(docs: list[dict], umbral: float) -> list[str]:
    cabeceras = ("Ruta", "Tipo", "Esperado", "Resultado", "Págs", "T total", "Observación")
    filas = [[f"`{d['ruta']}`", tipo_de(d["ruta"], d.get("seccion", "")),
              d.get("esperado", "—"),
              f"{gravedad_de(d, umbral)} ({d.get('http') if d.get('http') is not None else '—'})",
              d.get("paginas", "—"), _s(d.get("tiempo_total_s")), _observacion(d)]
             for d in docs]
    return _tabla(cabeceras, filas)


def _resumen_tema(docs: list[dict], umbral: float) -> dict:
    cal = [d["calidad"] for d in docs if isinstance(d.get("calidad"), (int, float))]
    tiempos = [d["tiempo_total_s"] for d in docs if isinstance(d.get("tiempo_total_s"), (int, float))]
    ocr = [d for d in docs if isinstance(d.get("tiempo_ocr_s"), (int, float))
           and isinstance(d.get("paginas"), int) and d["paginas"] > 0]
    paginas_ocr = sum(d["paginas"] for d in ocr)
    gravedades = [gravedad_de(d, umbral) for d in docs]
    return {
        "docs": len(docs), "con_calidad": len(cal),
        "f1_medio": statistics.mean(cal) if cal else None,
        "f1_min": min(cal) if cal else None,
        "sobre_umbral": sum(1 for v in cal if v >= umbral),
        "t_medio": statistics.mean(tiempos) if tiempos else None,
        "t_ocr_pag": (sum(d["tiempo_ocr_s"] for d in ocr) / paginas_ocr
                      if paginas_ocr else None),
        "ok": gravedades.count("ok"), "medio": gravedades.count("medio"),
        "grave": gravedades.count("grave"),
        "peor": min((d for d in docs if isinstance(d.get("calidad"), (int, float))),
                    key=lambda d: d["calidad"], default=None),
    }


def _texto_informe(docs: list[dict], inicio: datetime, meta: dict) -> tuple[str, dict]:
    umbral = meta.get("umbral", UMBRAL)
    fin = meta.get("fin") or datetime.now()
    por_tema = {t: sorted((d for d in docs if tema_de(d["ruta"], d.get("seccion", "")) == t),
                          key=lambda d: d["ruta"]) for t in TEMAS}
    con_calidad = [d for d in docs if isinstance(d.get("calidad"), (int, float))]
    gravedades = [gravedad_de(d, umbral) for d in docs]
    aceptados = sum(1 for d in docs if isinstance(d.get("http"), int) and 200 <= d["http"] < 300)
    rechazados = sum(1 for d in docs if isinstance(d.get("http"), int) and 400 <= d["http"] < 500)
    sin_doc = sum(1 for d in docs if not isinstance(d.get("http"), int) or d["http"] >= 500)
    completados = sum(1 for d in docs if (d.get("estado_ocr") or "").startswith("ocr_completado"))
    fallidos = sum(1 for d in docs if (d.get("estado_ocr") or "").startswith(("sin terminar", "ocr fallido")))
    tiempos = [d["tiempo_total_s"] for d in docs if isinstance(d.get("tiempo_total_s"), (int, float))]
    ocr_docs = [d for d in docs if isinstance(d.get("tiempo_ocr_s"), (int, float))
                and isinstance(d.get("paginas"), int) and d["paginas"] > 0]
    paginas_ocr = sum(d["paginas"] for d in ocr_docs)
    seg_ocr = sum(d["tiempo_ocr_s"] for d in ocr_docs)
    dur = (fin - inicio).total_seconds() if isinstance(fin, datetime) else sum(tiempos)
    excluidos = ", ".join(f"`{x}`" for x in meta.get("excluidos") or []) or "ninguno"
    informe_tecnico = meta.get("informe_tecnico", "")
    json_nombre = meta.get("json", "")
    lineas = [
        "# Informe de calidad y tiempos del monkey — OCR real", "",
        f"- **Fecha**: {inicio:%Y-%m-%d %H:%M}",
        f"- **Commit**: `{meta.get('commit', 'desconocido')}`",
        "- **Entorno**: OCR real, datos ficticios, PostgreSQL temporal en RAM",
        f"- **Umbral de calidad**: F1 de 4-gramas normalizados ≥ {umbral:.2f}",
        f"- **Documentos**: {len(docs)} · **Excluidos**: {excluidos}",
        f"- **Duración total**: {dur:.1f} s · **Suma de esperas de subida/OCR**: "
        f"{sum(tiempos):.1f} s",
        (f"- **Informe técnico**: [{informe_tecnico}]({informe_tecnico})"
         if informe_tecnico else "- **Informe técnico**: —"), "",
        "## Resumen", "",
        f"- **Documentos**: {len(docs)} · aceptados {aceptados} · rechazados {rechazados} · "
        f"errores o sin respuesta {sin_doc}",
        f"- **OCR**: {completados} completados · {fallidos} fallidos o sin terminar",
    ]
    if con_calidad:
        vals = [d["calidad"] for d in con_calidad]
        bajo = [d for d in con_calidad if d["calidad"] < umbral]
        lineas.append(
            f"- **Calidad**: media {statistics.mean(vals):.2f} · mediana "
            f"{statistics.median(vals):.2f} · mínima {min(vals):.2f} · "
            f"{len(bajo)}/{len(vals)} por debajo del umbral {umbral:.2f}")
    else:
        lineas.append("- **Calidad**: ningún documento con texto esperado medido")
    lineas.append(
        f"- **Resultados**: {gravedades.count('ok')} correctos · "
        f"{gravedades.count('medio')} medios · {gravedades.count('grave')} graves")
    if tiempos:
        lento = max(docs, key=lambda d: d.get("tiempo_total_s") or -1)
        lineas.append(
            f"- **Tiempos**: mediana {statistics.median(tiempos):.1f} s · p95 "
            f"{_p95(tiempos):.1f} s · máximo {max(tiempos):.1f} s "
            f"(`{lento['ruta']}`)")
    if paginas_ocr:
        lenta = max(ocr_docs, key=lambda d: d.get("tiempo_pagina_max_s") or -1)
        lineas.append(
            f"- **Tiempo OCR de servidor**: {seg_ocr:.1f} s en {len(ocr_docs)} documentos · "
            f"{seg_ocr / paginas_ocr:.2f} s/página de media · página más lenta "
            f"{lenta.get('tiempo_pagina_max_s', 0):.1f} s (`{lenta['ruta']}`)")
    riesgo = por_tema["Maliciosos, activos y polyglot"]
    if riesgo:
        vivos = [d.get("app_viva") for d in riesgo if d.get("app_viva") is not None]
        estado_app = ("app viva tras todos" if vivos and all(vivos) else
                      "la app no respondió tras alguno" if vivos else "sin comprobación de salud")
        lineas.append(
            f"- **Seguridad**: {len(riesgo)} documentos de riesgo · rechazados limpios "
            f"{sum(1 for d in riesgo if isinstance(d.get('http'), int) and 400 <= d['http'] < 500)} "
            f"· {estado_app}")
    lineas += ["", "## Metodología y lectura", "",
               f"- **Calidad**: F1 de 4-gramas de caracteres normalizados (minúsculas, sin "
               f"acentos ni signos). `alta` ≥ 0,85; `aceptable` {umbral:.2f}–0,84; `baja` < "
               f"{umbral:.2f}; `—` si no hay texto esperado, OCR fallido o rechazo.",
               "- **Resultado**: `grave` si hay 5xx o caída; `medio` si no cumple lo esperado "
               "o el OCR falla o queda por debajo del umbral; `ok` en el resto.",
               "- **T total**: medido en cliente desde justo antes de `POST /transform/document` "
               "hasta el estado final (sondeo cada 2 s, resolución ±2 s). Incluye subida, cola y "
               "OCR. **T OCR**: suma de `tiempo` por página del documento (la doble lectura ya "
               "viene sumada). **T/pág**: T OCR dividido entre las páginas.",
               "- **Car. norm. esp./trans.**: caracteres normalizados del texto esperado y del "
               "texto transcrito por la app; ayuda a interpretar el F1.",
               "- **Cabecera/pie**: solo en escaneos; comprueba los marcadores literales "
               "`JUZGADO DE PRIMERA INSTANCIA Nº 3 - FICTICIO` y `Documento ficticio - no válido` "
               "más `Página N de M` en el texto transcrito.",
               "- **Maliciosos**: describe lo observado en esta app (`/health` tras cada "
               "documento); no es un antivirus ni prueba otros visores.",
               "- **Auxiliares**: nombres hostiles, PDF enorme y documento de interfaz; van "
               "aparte para no contaminar las métricas del corpus.", "",
               "## Resumen por temas", ""]
    cab_resumen = ("Tema", "Docs", "Con calidad", "F1 medio", "F1 mín", "≥ umbral",
                   "T total medio", "T OCR/pág", "ok / medio / grave", "Lectura")
    filas_resumen = []
    for nombre in TEMAS:
        grupo = por_tema[nombre]
        if not grupo:
            continue
        r = _resumen_tema(grupo, umbral)
        lectura = (f"Peor: `{r['peor']['ruta']}` ({r['peor']['calidad']:.2f})"
                   if r["peor"] else "Sin texto esperado")
        filas_resumen.append([
            nombre, r["docs"], r["con_calidad"],
            f"{r['f1_medio']:.2f}" if r["f1_medio"] is not None else "—",
            f"{r['f1_min']:.2f}" if r["f1_min"] is not None else "—",
            f"{r['sobre_umbral']}/{r['con_calidad']}" if r["con_calidad"] else "—",
            _s(r["t_medio"]), _s(r["t_ocr_pag"]),
            f"{r['ok']} / {r['medio']} / {r['grave']}", lectura])
    lineas += _tabla(cab_resumen, filas_resumen) + [""]
    for nombre in TEMAS:
        grupo = por_tema[nombre]
        if not grupo:
            continue
        r = _resumen_tema(grupo, umbral)
        lineas += [f"## {nombre}", ""]
        resumen = f"**{r['docs']} documentos**"
        if r["con_calidad"]:
            resumen += (f" · calidad F1 medio {r['f1_medio']:.2f} (mín. {r['f1_min']:.2f}, "
                        f"{r['sobre_umbral']}/{r['con_calidad']} ≥ umbral)")
        if r["t_medio"] is not None:
            resumen += f" · T total medio {r['t_medio']:.1f} s"
        if r["t_ocr_pag"] is not None:
            resumen += f" · T OCR/pág {r['t_ocr_pag']:.2f} s"
        resumen += f" · {r['ok']} ok / {r['medio']} medio / {r['grave']} grave."
        lineas += [resumen, ""]
        if nombre == "Maliciosos, activos y polyglot":
            rech = sum(1 for d in grupo if isinstance(d.get("http"), int) and 400 <= d["http"] < 500)
            vivos = [d.get("app_viva") for d in grupo if d.get("app_viva") is not None]
            estado = ("la app siguió viva tras todos" if vivos and all(vivos) else
                      "la app no respondió tras alguno" if vivos else "sin comprobación de salud")
            lineas += [f"Efectos en la app: {rech} rechazados con 4xx, "
                       f"{len(grupo) - rech} aceptados o sin rechazo; {estado}. "
                       "Las acciones inertes no se ejecutan en esta app.", ""]
            lineas += _tabla_riesgo(grupo, umbral) + [""]
        elif nombre == "Auxiliares":
            lineas += _tabla_auxiliares(grupo, umbral) + [""]
        else:
            lineas += _tabla_documentos(grupo, umbral, scan=nombre in SCAN_THEMES) + [""]
    if con_calidad:
        lineas += ["## Peores y mejores resultados de calidad", "", "### Peores 10", ""]
        peores = sorted(con_calidad, key=lambda d: (d["calidad"], d["ruta"]))[:10]
        lineas += _tabla(("Ruta", "Tema", "F1", "Diagnóstico", "Car. esp./trans.", "T total", "Observación"),
                         [[f"`{d['ruta']}`", tema_de(d["ruta"], d.get("seccion", "")),
                           _f1(d["calidad"]), _diagnostico(d["calidad"], umbral),
                           f"{d.get('caracteres_esperados')}/{d.get('caracteres_transcritos')}",
                           _s(d.get("tiempo_total_s")), _observacion(d)] for d in peores]) + [""]
        mejores = sorted(con_calidad, key=lambda d: (-d["calidad"], d["ruta"]))[:5]
        lineas += ["### Mejores 5", ""]
        lineas += _tabla(("Ruta", "Tema", "F1", "Diagnóstico", "T total"),
                         [[f"`{d['ruta']}`", tema_de(d["ruta"], d.get("seccion", "")),
                           _f1(d["calidad"]), _diagnostico(d["calidad"], umbral),
                           _s(d.get("tiempo_total_s"))] for d in mejores]) + [""]
    lineas += ["## Tiempos", ""]
    if tiempos:
        lineas.append(
            f"- Suma de esperas: {sum(tiempos):.1f} s · media {statistics.mean(tiempos):.1f} s · "
            f"mediana {statistics.median(tiempos):.1f} s · p95 {_p95(tiempos):.1f} s · "
            f"máximo {max(tiempos):.1f} s.")
    if paginas_ocr:
        lineas.append(
            f"- OCR de servidor: {seg_ocr:.1f} s en {paginas_ocr} páginas · "
            f"{seg_ocr / paginas_ocr:.2f} s/página de media.")
    lineas += ["- `T total` incluye subida, cola y sondeo; `T OCR` es la suma de tiempos de "
               "página. Los rechazados solo tienen `T total`.", "", "### Documentos más lentos (T total)", ""]
    lentos = sorted((d for d in docs if isinstance(d.get("tiempo_total_s"), (int, float))),
                    key=lambda d: -d["tiempo_total_s"])[:10]
    lineas += _tabla(("Ruta", "Tema", "Págs", "T total", "T OCR", "T/pág", "Observación"),
                     [[f"`{d['ruta']}`", tema_de(d["ruta"], d.get("seccion", "")),
                       d.get("paginas", "—"), _s(d.get("tiempo_total_s")),
                       _s(d.get("tiempo_ocr_s")), _s(_tiempo_pagina(d)), _observacion(d)]
                      for d in lentos]) + [""]
    lineas += ["## Hallazgos y recomendaciones", ""]
    bajo = [d for d in con_calidad if d["calidad"] < umbral]
    if bajo:
        lineas += [f"### Calidad baja (< {umbral:.2f})", ""]
        lineas += [f"- `{d['ruta']}` — F1 {d['calidad']:.2f} "
                   f"({d.get('caracteres_esperados')}/{d.get('caracteres_transcritos')} car. norm.)"
                   for d in sorted(bajo, key=lambda d: d["calidad"])] + [""]
    else:
        lineas += [f"### Calidad baja (< {umbral:.2f})", "", "Ninguna transcripción por debajo del umbral.", ""]
    fallos = [d for d in docs if gravedad_de(d, umbral) == "medio"
              and (d.get("estado_ocr") or "").startswith(("sin terminar", "ocr fallido"))]
    if fallos:
        lineas += ["### OCR fallido o sin terminar", ""]
        lineas += [f"- `{d['ruta']}` — {d.get('estado_ocr')}" for d in fallos] + [""]
    if tiempos:
        p95 = _p95(tiempos)
        lentos_out = [d for d in docs if isinstance(d.get("tiempo_total_s"), (int, float))
                      and d["tiempo_total_s"] > p95]
        if lentos_out:
            lineas += ["### Tiempos atípicos (> p95)", ""]
            lineas += [f"- `{d['ruta']}` — {d['tiempo_total_s']:.1f} s"
                       for d in sorted(lentos_out, key=lambda d: -d["tiempo_total_s"])[:10]] + [""]
    apps_muerta = [d for d in docs if d.get("app_viva") is False]
    if apps_muerta:
        lineas += ["### La app no respondió tras estos documentos", ""]
        lineas += [f"- `{d['ruta']}` — {_efecto(d)}" for d in apps_muerta] + [""]
    lineas += ["### Recomendaciones", ""]
    recomendaciones = []
    if gravedades.count("grave"):
        recomendaciones.append(f"Hay {gravedades.count('grave')} hallazgos graves: revisa el "
                               "informe técnico y el Tablero.")
    if bajo:
        recomendaciones.append(f"Revisar el preprocesado o el umbral en los {len(bajo)} documentos "
                               "con F1 bajo.")
    if fallos:
        recomendaciones.append(f"Investigar {len(fallos)} OCR fallidos o sin terminar.")
    if apps_muerta:
        recomendaciones.append("Revisar los documentos tras los que la app dejó de responder.")
    if not recomendaciones:
        recomendaciones.append("Sin acciones críticas: calidad y tiempos dentro de lo esperado.")
    lineas += [f"- {x}" for x in recomendaciones] + [
        "", "## Anexo", "",
        f"- **Excluidos**: {excluidos}",
        (f"- **Datos brutos**: [{json_nombre}]({json_nombre})" if json_nombre else ""),
        f"- **Espera OCR configurada**: {meta.get('espera_ocr', '—')} s/documento · "
        f"**Sondeo**: 2 s",
        "- **Nota**: este informe solo se genera con OCR real (`MONKEY_CALIDAD_OCR=1`); los "
        "mocks no lo producen.", ""]
    lineas = [x for x in lineas if x is not None]
    datos_json = {
        "inicio": inicio.isoformat(),
        "fin": fin.isoformat() if isinstance(fin, datetime) else str(fin),
        "commit": meta.get("commit"), "umbral": umbral,
        "excluidos": meta.get("excluidos") or [],
        "documentos": [{**d, "tema": tema_de(d["ruta"], d.get("seccion", ""))} for d in docs],
    }
    return "\n".join(lineas), datos_json


def generar(salida: Path, docs: list[dict], inicio: datetime,
            meta: dict) -> tuple[Path, Path]:
    salida.mkdir(parents=True, exist_ok=True)
    base = f"informe-monkey-{inicio:%Y-%m-%d-%H%M}"
    md = salida / f"{base}.md"
    js = salida / f"{base}.json"
    texto, datos = _texto_informe(docs, inicio, {**meta, "json": js.name})
    md.write_text(texto, encoding="utf-8")
    js.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return md, js


def _check() -> None:
    assert tema_de("pdf_100_paginas.pdf", "base") == "Volumen y páginas"
    assert tema_de("pdf_escaneado_manchas.pdf", "base") == "Defectos de escaneo"
    assert tema_de("escaneo/tabla_torcida_5grados.pdf", "tortura") == "Tablas y maquetación"
    assert tema_de("escaneo/manchas_humedad.pdf", "tortura") == "Defectos de escaneo"
    assert tema_de("tipografia/tipografia_1.pdf", "tortura") == "Tipografías"
    assert tema_de("maqueta/tabla_2x2.pdf", "tortura") == "Tablas y maquetación"
    assert tema_de("maqueta/pagina_a6.pdf", "tortura") == "Maquetación (hojas, giros, márgenes)"
    assert tema_de("texto-seleccionable/limpio.pdf", "tortura") == "Texto seleccionable"
    assert tema_de("activo/pdf_javascript.pdf", "tortura") == "Maliciosos, activos y polyglot"
    assert tema_de("polyglot/pdf_con_zip.pdf", "tortura") == "Maliciosos, activos y polyglot"
    assert tema_de("estructura/pdf_bomba_flate_64mb.pdf", "tortura") == "Maliciosos, activos y polyglot"
    assert tema_de("estructura/pdf_xref_roto.pdf", "tortura") == "Estructura y PDFs rotos"
    assert tema_de("raro.pdf", "otra") == "Otros"
    assert tipo_de("maqueta/tabla_2x2.pdf", "tortura") == "escaneo"
    assert tipo_de("texto-seleccionable/limpio.pdf", "tortura") == "vectorial"

    bajo = {"ruta": "escaneo/malo.pdf", "seccion": "tortura", "gravedad": "ok",
            "estado_ocr": "ocr_completado", "http": 202, "calidad": 0.3,
            "caracteres_esperados": 100, "caracteres_transcritos": 40,
            "paginas": 1, "tiempo_total_s": 5.0, "tiempo_ocr_s": 3.0}
    assert gravedad_de(bajo, UMBRAL) == "medio"
    assert gravedad_de({**bajo, "calidad": 0.9}, UMBRAL) == "ok"
    assert gravedad_de({**bajo, "gravedad": "grave"}, UMBRAL) == "grave"
    assert gravedad_de({"ruta": "x", "seccion": "tortura", "http": 415,
                        "gravedad": "ok"}, UMBRAL) == "ok"

    docs = [
        {"ruta": "escaneo/limpio_150.pdf", "seccion": "tortura", "esperado": "acepta",
         "nota_calidad": "escaneo limpio a 150 dpi", "http": 202, "doc_id": "d1",
         "estado_ocr": "ocr_completado", "gravedad": "ok", "calidad": 0.91,
         "caracteres_esperados": 1000, "caracteres_transcritos": 980, "paginas": 1,
         "tiempo_total_s": 4.2, "tiempo_ocr_s": 3.0, "tiempo_pagina_max_s": 3.0,
         "cabecera": True, "pie": True, "app_viva": True},
        {"ruta": "escaneo/dpi_72_minimo.pdf", "seccion": "tortura", "esperado": "acepta",
         "nota_calidad": "72 dpi, ilegible por diseño", "http": 202, "doc_id": "d2",
         "estado_ocr": "ocr_completado", "gravedad": "ok", "calidad": 0.31,
         "caracteres_esperados": 1000, "caracteres_transcritos": 300, "paginas": 1,
         "tiempo_total_s": 5.0, "tiempo_ocr_s": 4.0, "tiempo_pagina_max_s": 4.0,
         "cabecera": False, "pie": False, "app_viva": True},
        {"ruta": "activo/pdf_javascript.pdf", "seccion": "tortura", "esperado": "acepta",
         "riesgo": "/OpenAction con JavaScript inerte", "http": 202, "doc_id": "d3",
         "estado_ocr": "ocr_completado", "gravedad": "ok", "paginas": 1,
         "tiempo_total_s": 4.0, "tiempo_ocr_s": 2.5, "app_viva": True},
        {"ruta": "estructura/pdf_1_byte.pdf", "seccion": "tortura", "esperado": "rechaza",
         "riesgo": "sin cabecera", "http": 415, "doc_id": None,
         "tiempo_total_s": 0.3, "app_viva": True},
    ]
    inicio = datetime(2026, 12, 17, 18, 42)
    texto, datos = _texto_informe(docs, inicio,
                                  {"commit": "abc123", "umbral": UMBRAL,
                                   "excluidos": ["pdf_100_paginas.pdf"],
                                   "fin": datetime(2026, 12, 17, 18, 50),
                                   "informe_tecnico": "monkey-2026-12-17-1842.md",
                                   "json": "informe-monkey-2026-12-17-1842.json",
                                   "espera_ocr": 600})
    assert "# Informe de calidad y tiempos del monkey" in texto
    assert "## Resumen por temas" in texto
    assert "## Defectos de escaneo" in texto and "dpi_72_minimo" in texto
    assert "## Maliciosos, activos y polyglot" in texto
    assert "## Peores y mejores resultados de calidad" in texto
    assert "bajo" in texto and "0.31" in texto
    assert _efecto(docs[3]) == "rechazado limpiamente (HTTP 415)"
    assert "`estructura/pdf_1_byte.pdf`" in texto and "415" in texto
    assert len(datos["documentos"]) == 4
    assert datos["documentos"][0]["tema"] == "Escaneos limpios y encabezados"
    print("ok: agrupación por temas y generación del informe")


if __name__ == "__main__":
    if "--check" in sys.argv:
        _check()
    else:
        raise SystemExit("Uso: informe.py --check")
