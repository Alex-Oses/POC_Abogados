"""Fase de anonimización del monkey test: las 24 categorías con OCR real.

Flujo por documento del corpus ficticio de `sensibles.py` (16 sensibles + 2 trampa):
subir → esperar OCR → anonimizar con su modo (los 6) → anotaciones → comprobar detección,
modo y solapes → abrir/tomar revisión → decidir cada anotación (y una manual en el primero)
→ aprobar → texto plano sin fugas → exportar PDF sin fugas (salvo `tachar`, que por diseño
conserva el texto tachado). Escribe un informe separado del resto del monkey:
`informe-anonimizacion-AAAA-MM-DD-HHMM.md` y `.json`.

Un fallo de detección de cualquiera de las 24 categorías (o un falso positivo, fuga o error
del flujo) es defecto, no un hueco informativo.

    python scripts/monkey/anonimizacion.py --check
"""

import hashlib
import json
import re
import sys
import time
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

import httpx

import sensibles
import transcripcion

ACCION = {"censurar": "censurar", "borrar": "eliminado", "tachar": "tachado",
          "etiqueta": "etiqueta", "seudonimo": "pseudonimizado", "iniciales": "iniciales"}
_CATEGORIAS = set(sensibles.CATEGORIAS)


class FaseError(Exception):
    """Fallo del contrato HTTP que impide seguir con el documento."""


def coincide(a: str, b: str) -> bool:
    """Iguales normalizados, uno contiene al otro o casi iguales (tolera ruido de OCR)."""
    na, nb = transcripcion.normalizar(a or ""), transcripcion.normalizar(b or "")
    if not na or not nb:
        return False
    if na == nb:
        return True
    if min(len(na), len(nb)) >= 4 and (na in nb or nb in na):
        return True
    return SequenceMatcher(None, na, nb).ratio() >= 0.85


def emparejar(ocurrencias: list[dict], anotaciones: list[dict]) -> tuple[list[dict], list[dict]]:
    """Empareja cada ocurrencia esperada con una anotación de su categoría (uno a uno).

    Devuelve `(pares, extras)`: pares `{ocurrencia, anotacion | None}` y anotaciones que no
    corresponden a ninguna ocurrencia esperada (falsos positivos / extras)."""
    usadas: set[int] = set()
    pares: list[dict] = []
    for occ in ocurrencias:
        mejor, mejor_ratio = None, -1.0
        for i, ann in enumerate(anotaciones):
            if i in usadas or ann.get("categoria") != occ.get("categoria"):
                continue
            if not coincide(ann.get("texto_original", ""), occ.get("texto", "")):
                continue
            ratio = SequenceMatcher(None, transcripcion.normalizar(ann.get("texto_original", "")),
                                    transcripcion.normalizar(occ.get("texto", ""))).ratio()
            if ratio > mejor_ratio:
                mejor, mejor_ratio = i, ratio
        if mejor is not None:
            usadas.add(mejor)
            pares.append({"ocurrencia": occ, "anotacion": anotaciones[mejor]})
        else:
            pares.append({"ocurrencia": occ, "anotacion": None})
    extras = [a for i, a in enumerate(anotaciones) if i not in usadas]
    return pares, extras


def fugas(texto: str, valores: list[str]) -> list[str]:
    """Valores originales que siguen visibles en el texto de salida (normalizado)."""
    norm = transcripcion.normalizar(texto or "")
    vistas: list[str] = []
    for valor in valores:
        n = transcripcion.normalizar(valor)
        if n and n in norm and valor not in vistas:
            vistas.append(valor)
    return vistas


def sustitucion_ok(accion: str, texto: str, codigo: str, sustitucion) -> bool:
    """Forma exacta que el backend debe haber aplicado para cada acción."""
    if not isinstance(sustitucion, str):
        return False
    if accion in ("censurar", "tachado"):
        return sustitucion == "█" * len(texto)
    if accion == "eliminado":
        return sustitucion == ""
    if accion == "etiqueta":
        return sustitucion == f"[{codigo}]"
    if accion == "iniciales":
        esperado = " ".join(p[0].upper() + "." for p in texto.split() if p[0].isalpha()) or "█"
        return sustitucion == esperado
    if accion == "pseudonimizado":
        if codigo == "NOMBRE_PERSONA":
            return (re.fullmatch(r"Persona [A-Z]\d*", sustitucion) is not None
                    and not coincide(sustitucion, texto))
        return re.fullmatch(rf"\[{re.escape(codigo)} \d+\]", sustitucion) is not None
    return False


def _ok(respuesta, codigos: tuple[int, ...], que: str):
    if respuesta.status_code not in codigos:
        raise FaseError(f"{que}: HTTP {respuesta.status_code} {respuesta.text[:120]}")
    return respuesta


def _json(respuesta, codigos: tuple[int, ...], que: str) -> dict:
    return _ok(respuesta, codigos, que).json()


def _localizar_bloque(items: list[dict], texto: str):
    """(bloque_id, inicio, fin, texto_real) del primer bloque que contiene `texto`."""
    for pagina in items or []:
        for b in pagina.get("bloques") or []:
            contenido, bid = b.get("texto") or "", b.get("id")
            if not bid or not contenido:
                continue
            pos = contenido.find(texto)
            if pos < 0:
                pos = contenido.lower().find(texto.lower())
            if pos >= 0:
                fin = pos + len(texto)
                return bid, pos, fin, contenido[pos:fin]
    return None


def _defecto(defectos: list[dict], tipo: str, fichero: str, detalle: str, **extra) -> None:
    defectos.append({"tipo": tipo, "fichero": fichero, "detalle": detalle, **extra})


def _subir(cliente: httpx.Client, base: str, cab_tr: dict, nombre: str, pdf: bytes) -> str:
    r = _ok(cliente.post(f"{base}/api/v1/transform/document", headers=cab_tr,
                         files={"file": (nombre, pdf, "application/pdf")},
                         data={"modo": "doble"}, timeout=180), (202,), "subir")
    doc_id = r.json().get("id")
    if not doc_id:
        raise FaseError("subir: respuesta sin id")
    return doc_id


def _procesar_documento(cliente: httpx.Client, base: str, cab_tr: dict, cab_rev: dict,
                        nombre: str, info: dict, doc_id: str | None, estado_ocr: str,
                        ocr_s: float, error_subida: str,
                        categorias_id: dict[str, str], defectos: list[dict]) -> dict:
    """Ejecuta el flujo completo de un documento ya transcrito y devuelve su registro."""
    inicio = time.monotonic()
    reg: dict = {
        "fichero": nombre, "trampa": bool(info["trampa"]), "modo": info["modo"],
        "categorias_esperadas": list(info["categorias"]),
        "errores": [], "fugas_texto": [], "fugas_pdf": [], "fugas_pdf_no_aplica": False,
        "_cat_esperadas": {c: sum(1 for o in info["ocurrencias"] if o["categoria"] == c)
                           for c in info["categorias"]},
        "_cat_detectadas": {c: 0 for c in info["categorias"]},
        "_extras_detalle": [],
    }
    t_ocr = ocr_s
    t_anon = 0.0
    try:
        if error_subida:
            raise FaseError(error_subida)
        reg["doc_id"] = doc_id
        reg["ocr"] = estado_ocr
        if not estado_ocr.startswith("ocr_completado"):
            raise FaseError(f"OCR no completado: {estado_ocr}")

        paginas_ocr = _json(cliente.get(f"{base}/api/v1/documents/{doc_id}/pages",
                                        headers=cab_tr, timeout=60), (200,),
                            "páginas").get("items") or []
        ocr_texto = transcripcion.texto_de_paginas(paginas_ocr)
        reg["paginas"] = len(paginas_ocr)

        t0 = time.monotonic()
        _ok(cliente.post(f"{base}/api/v1/documents/{doc_id}/anonymize", headers=cab_tr,
                         json={"modo": info["modo"]}, timeout=180), (201,), "anonimizar")
        t_anon = time.monotonic() - t0

        anotaciones = _json(cliente.get(f"{base}/api/v1/documents/{doc_id}/annotations",
                                        headers=cab_rev, timeout=60), (200,),
                            "anotaciones").get("items") or []
        pares, extras = emparejar(info["ocurrencias"], anotaciones)
        reg["anotaciones_ia"] = len(anotaciones)
        reg["detectadas"] = sum(1 for p in pares if p["anotacion"] is not None)
        reg["extras"] = len(extras)
        reg["solapes"] = _solapes(anotaciones)
        reg["_cat_detectadas"] = {
            c: sum(1 for p in pares if p["ocurrencia"]["categoria"] == c
                   and p["anotacion"] is not None)
            for c in info["categorias"]}
        reg["_extras_detalle"] = [
            {"categoria": a.get("categoria"), "texto": a.get("texto_original", ""),
             "trampa": bool(info["trampa"])} for a in extras]

        fallos = []
        for p in pares:
            if p["anotacion"] is not None:
                continue
            occ = p["ocurrencia"]
            esperado_norm = transcripcion.normalizar(occ["texto"])
            en_ocr = bool(esperado_norm) and esperado_norm in transcripcion.normalizar(ocr_texto)
            causa = "fallo_detector" if en_ocr else "fallo_ocr"
            fallos.append({"categoria": occ["categoria"], "texto": occ["texto"], "causa": causa})
            _defecto(defectos, "falso_negativo", nombre,
                     f"{causa}: {occ['categoria']} «{occ['texto']}» sin anotar",
                     categoria=occ["categoria"], causa=causa)
        reg["fallos"] = fallos
        for extra in extras:
            _defecto(defectos, "falso_positivo", nombre,
                     f"{extra.get('categoria')}: «{extra.get('texto_original', '')}»",
                     categoria=extra.get("categoria"))
        if reg["solapes"]:
            _defecto(defectos, "solape", nombre, f"{reg['solapes']} anotaciones solapadas")

        # Revisión: abrir, tomar y decidir todas las anotaciones automáticas.
        rev = _json(cliente.post(f"{base}/api/v1/documents/{doc_id}/reviews",
                                 headers=cab_rev, timeout=60), (201,), "abrir revisión")
        rev_id = rev.get("id")
        if not rev_id:
            raise FaseError("abrir revisión: respuesta sin id")
        tomada = _json(cliente.post(f"{base}/api/v1/reviews/{rev_id}/claim",
                                    headers=cab_rev, timeout=60), (200,), "tomar revisión")
        if_match = tomada.get("actualizado_en")
        if not if_match:
            raise FaseError("tomar revisión: respuesta sin actualizado_en")

        manual = None
        if info.get("manual"):
            # Vía manual: el revisor añade a mano un dato que el detector no ve.
            dato = info["manual"]
            # Los bloques deben ser de la versión anonimizada (la vigente), no de la OCR.
            paginas = _json(cliente.get(f"{base}/api/v1/documents/{doc_id}/pages",
                                        headers=cab_tr, timeout=60), (200,),
                            "páginas anonimizadas").get("items") or []
            bloque = _localizar_bloque(paginas, dato["texto"])
            if bloque is None:
                _defecto(defectos, "manual", nombre,
                         f"no se encontró «{dato['texto']}» en los bloques del OCR")
            else:
                bid, ini, fin, original = bloque
                cat_id = categorias_id.get(dato["categoria"])
                if not cat_id:
                    raise FaseError(f"categoría {dato['categoria']} no encontrada en el catálogo")
                res = _json(cliente.post(
                    f"{base}/api/v1/documents/{doc_id}/annotations", headers=cab_rev,
                    json={"bloque_id": bid, "categoria_id": cat_id, "inicio_offset": ini,
                          "fin_offset": fin, "accion_aplicada": "censurar"}, timeout=60),
                    (201,), "crear anotación manual")
                manual = {"id": res.get("id"), "bloque_id": bid, "inicio_offset": ini,
                          "fin_offset": fin, "categoria": dato["categoria"],
                          "texto_original": original,
                          "texto_sustitucion": res.get("texto_sustitucion"),
                          "accion_aplicada": "censurar", "decision_revisor": "falso_negativo"}
                reg["manual"] = True

        emparejadas = {id(p["anotacion"]) for p in pares if p["anotacion"] is not None}
        aplicadas = [p["anotacion"] for p in pares if p["anotacion"] is not None]
        for ann in anotaciones:
            decision = "confirmado" if id(ann) in emparejadas else "falso_positivo"
            _ok(cliente.patch(f"{base}/api/v1/annotations/{ann['id']}", headers=cab_rev,
                              json={"decision_revisor": decision}, timeout=60),
                (200,), "decidir anotación")
        if manual is not None:
            aplicadas.append(manual)

        cierre = _json(cliente.patch(
            f"{base}/api/v1/reviews/{rev_id}",
            headers={**cab_rev, "If-Match": str(if_match)},
            json={"estado": "aprobado"}, timeout=60), (200,), "aprobar revisión")
        if cierre.get("documento_estado") != "aprobado":
            raise FaseError(f"aprobar: documento queda en {cierre.get('documento_estado')}")

        texto_plano = _json(cliente.post(f"{base}/api/v1/transform/plain-text",
                                         headers=cab_tr, json={"id": doc_id}, timeout=60),
                            (200,), "texto plano").get("result", "")
        export = _ok(cliente.post(f"{base}/api/v1/documents/{doc_id}/export",
                                  headers=cab_tr, timeout=180), (200,), "exportar PDF")
        pdf_salida = export.content
        huella = export.headers.get("x-document-hash", "")
        hash_ok = (pdf_salida.startswith(b"%PDF")
                   and hashlib.sha256(pdf_salida).hexdigest() == huella)
        reg["export_hash_ok"] = hash_ok
        if not hash_ok:
            _defecto(defectos, "export", nombre, "PDF exportado inválido o hash distinto")
        texto_pdf = transcripcion.texto_de_pdf(pdf_salida) if pdf_salida.startswith(b"%PDF") else ""

        valores = [o["texto"] for o in info["ocurrencias"]]
        valores += [a["texto_original"] for a in aplicadas if a.get("texto_original")]
        reg["fugas_texto"] = fugas(texto_plano, valores)
        if info["modo"] == "tachar":
            # El PDF de tachado conserva a propósito el texto tachado y lleva aviso (A-17).
            reg["fugas_pdf_no_aplica"] = True
            aviso = "Documento NO anonimizado: tachado solo para revisión interna"
            reg["aviso_tachado_ok"] = (
                transcripcion.normalizar(aviso) in transcripcion.normalizar(texto_pdf))
            if not reg["aviso_tachado_ok"]:
                _defecto(defectos, "tachar", nombre,
                         "el PDF de tachado no lleva el aviso de no anonimizado")
        else:
            reg["fugas_pdf"] = fugas(texto_pdf, valores)
        for fuga in reg["fugas_texto"]:
            _defecto(defectos, "fuga_texto", nombre, f"«{fuga}» sigue en el texto plano")
        for fuga in reg["fugas_pdf"]:
            _defecto(defectos, "fuga_pdf", nombre, f"«{fuga}» sigue en el PDF exportado")

        # Comprobación del modo: acción y sustitución exactas, y presentes en el texto plano.
        problemas = []
        codigo_accion = ACCION[info["modo"]]
        for a in aplicadas:
            original, codigo = a.get("texto_original", ""), a.get("categoria", "")
            accion = a.get("accion_aplicada")
            sust = a.get("texto_sustitucion")
            if accion != codigo_accion:
                problemas.append(f"acción {accion} != {codigo_accion} en «{original}»")
            elif not sustitucion_ok(accion, original, codigo, sust):
                problemas.append(f"sustitución inesperada para {accion} «{original}»: {sust!r}")
            elif isinstance(sust, str) and sust and sust not in texto_plano:
                problemas.append(f"la sustitución {sust!r} no está en el texto plano")
        reg["modo_ok"] = not problemas
        for problema in problemas:
            _defecto(defectos, "modo", nombre, problema)
    except Exception as error:  # noqa: BLE001 - un fallo de un documento no corta la tanda
        reg["error"] = f"{type(error).__name__}: {error}"[:300]
        reg["errores"].append(reg["error"])
        _defecto(defectos, "flujo", nombre, reg["error"])
        if "fallos" not in reg:
            reg["fallos"] = [{"categoria": o["categoria"], "texto": o["texto"],
                              "causa": "fallo_flujo"} for o in info["ocurrencias"]]
    reg["tiempos"] = {"ocr_s": round(t_ocr, 2), "anonimizacion_s": round(t_anon, 2),
                      "total_s": round(time.monotonic() - inicio, 2)}
    reg["defectos"] = sum(1 for d in defectos if d["fichero"] == nombre)
    return reg


def _solapes(anotaciones: list[dict]) -> int:
    """Pares de anotaciones que se pisan dentro del mismo bloque."""
    por_bloque: dict[str, list[dict]] = {}
    for a in anotaciones:
        if a.get("bloque_id") is not None:
            por_bloque.setdefault(str(a["bloque_id"]), []).append(a)
    total = 0
    for lista in por_bloque.values():
        orden = sorted(lista, key=lambda a: (a.get("inicio_offset") or 0, a.get("fin_offset") or 0))
        fin_prev = -1
        for a in orden:
            ini = a.get("inicio_offset") or 0
            fin = a.get("fin_offset") or 0
            if ini < fin_prev:
                total += 1
            fin_prev = max(fin_prev, fin)
    return total


def _agregar(resultados: list[dict]) -> tuple[dict[str, dict], dict]:
    cats: dict[str, dict] = {
        c: {"esperadas": 0, "detectadas": 0, "fallos_ocr": 0, "fallos_detector": 0,
            "fallos_flujo": 0, "falsos_positivos": 0, "documentos": 0}
        for c in sensibles.CATEGORIAS
    }
    vistos_cat: dict[str, set[str]] = {c: set() for c in sensibles.CATEGORIAS}
    extras: list[dict] = []
    for reg in resultados:
        for c, n in (reg.get("_cat_esperadas") or {}).items():
            if c in cats:
                cats[c]["esperadas"] += n
                vistos_cat[c].add(reg["fichero"])
        for c, n in (reg.get("_cat_detectadas") or {}).items():
            if c in cats:
                cats[c]["detectadas"] += n
        for fallo in reg.get("fallos") or []:
            c = fallo["categoria"]
            if c in cats:
                causa = fallo.get("causa")
                if causa == "fallo_ocr":
                    cats[c]["fallos_ocr"] += 1
                elif causa == "fallo_detector":
                    cats[c]["fallos_detector"] += 1
                else:
                    cats[c]["fallos_flujo"] += 1
        for extra in reg.get("_extras_detalle") or []:
            extras.append({"fichero": reg["fichero"], **extra})
            c = extra.get("categoria")
            if c in cats:
                cats[c]["falsos_positivos"] += 1
    for c, datos in cats.items():
        esperadas = datos["esperadas"]
        detectadas = datos["detectadas"]
        datos["recall"] = round(detectadas / esperadas, 3) if esperadas else None
        tp_fp = detectadas + datos["falsos_positivos"]
        datos["precision"] = round(detectadas / tp_fp, 3) if tp_fp else None
        datos["documentos"] = len(vistos_cat[c])
    total_esp = sum(d["esperadas"] for d in cats.values())
    total_det = sum(d["detectadas"] for d in cats.values())
    fp_total = sum(d["falsos_positivos"] for d in cats.values())
    extras_sens = sum(1 for e in extras if not e.get("trampa"))
    trampa_fp = sum(1 for e in extras if e.get("trampa"))
    resumen = {
        "esperadas": total_esp, "detectadas": total_det,
        "recall": round(total_det / total_esp, 3) if total_esp else None,
        "falsos_positivos": fp_total, "extras": extras_sens,
        "falsos_positivos_trampa": trampa_fp,
        "fallos_ocr": sum(d["fallos_ocr"] for d in cats.values()),
        "fallos_detector": sum(d["fallos_detector"] for d in cats.values()),
        "fallos_flujo": sum(d["fallos_flujo"] for d in cats.values()),
        "solapes": sum(r.get("solapes") or 0 for r in resultados),
        "fugas_texto": sum(len(r.get("fugas_texto") or []) for r in resultados),
        "fugas_pdf": sum(len(r.get("fugas_pdf") or []) for r in resultados),
        "documentos_ok": sum(1 for r in resultados if not r.get("error")
                             and not r.get("defectos")),
    }
    return cats, {"resumen": resumen, "extras": extras}


def _celda(valor) -> str:
    if valor is None:
        return "-"
    return "".join(c for c in str(valor) if c >= " ").replace("|", "\\|") or "-"


def _tabla(cabeceras: tuple[str, ...], filas: list[list]) -> list[str]:
    lineas = ["| " + " | ".join(cabeceras) + " |", "|" + "---|" * len(cabeceras)]
    lineas += ["| " + " | ".join(_celda(v) for v in fila) + " |" for fila in filas]
    return lineas


def _markdown(datos: dict, resultados: list[dict], categorias: dict[str, dict],
              defectos: list[dict]) -> str:
    res = datos["resumen"]
    inicio = datos["inicio"]
    lineas = [
        f"# Informe de anonimización - {inicio[:16].replace('T', ' ')}", "",
        f"- **Commit**: `{datos.get('commit') or 'desconocido'}`",
        f"- **App**: {datos.get('base')} (OCR real, datos ficticios)",
        f"- **Corpus**: {len(resultados)} documentos ({sum(1 for r in resultados if not r['trampa'])}"
        f" sensibles + {sum(1 for r in resultados if r['trampa'])} trampa) · "
        f"{len(sensibles.CATEGORIAS)} categorías · modos: {', '.join(sensibles.MODOS)}",
        f"- **Detección**: {res['detectadas']}/{res['esperadas']} ocurrencias"
        f" (recall {res['recall']}) · falsos positivos {res['falsos_positivos']}"
        f" (extras {res['extras']} · trampas {res['falsos_positivos_trampa']})",
        f"- **Falsos negativos**: {res['fallos_ocr']} por OCR · "
        f"{res['fallos_detector']} por detector · {res.get('fallos_flujo', 0)} por flujo"
        f" · solapes {res['solapes']}",
        f"- **Fugas**: texto plano {res['fugas_texto']} · PDF exportado {res['fugas_pdf']}"
        " (en `tachar` el PDF conserva el texto tachado a propósito)",
        f"- **Defectos**: {len(defectos)} · duración total {datos['resumen']['tiempo_total_s']} s"
        f" (OCR medio {res['tiempo_ocr_medio_s']} s, máx. {res['tiempo_ocr_max_s']} s)", "",
    ]
    if defectos:
        lineas += ["## Defectos", ""]
        lineas += _tabla(("tipo", "fichero", "detalle"),
                         [[d["tipo"], d["fichero"], d["detalle"]] for d in defectos])
        lineas += [""]
    lineas += ["## Por categoría", ""]
    filas_cat = []
    for c in sensibles.CATEGORIAS:
        d = categorias.get(c, {})
        filas_cat.append([c, d.get("documentos", 0), d.get("esperadas", 0),
                          d.get("detectadas", 0), d.get("recall"),
                          d.get("fallos_ocr", 0), d.get("fallos_detector", 0),
                          d.get("fallos_flujo", 0), d.get("falsos_positivos", 0),
                          d.get("precision")])
    lineas += _tabla(("categoría", "docs", "esperadas", "detectadas", "recall",
                      "fallo OCR", "fallo detector", "fallo flujo", "FP", "precisión"),
                     filas_cat)
    lineas += ["", "## Por documento", ""]
    filas_doc = []
    for r in resultados:
        filas_doc.append([
            r["fichero"], "trampa" if r["trampa"] else r["modo"], r.get("ocr"),
            r.get("anotaciones_ia", 0), r.get("detectadas", 0),
            len(r.get("fallos") or []), r.get("extras", 0), r.get("solapes", 0),
            "sí" if r.get("manual") else "-",
            len(r.get("fugas_texto") or []),
            "n/a" if r.get("fugas_pdf_no_aplica") else len(r.get("fugas_pdf") or []),
            "sí" if r.get("modo_ok") else ("-" if r.get("errores") else "no"),
            r.get("tiempos", {}).get("total_s"), r.get("defectos", 0),
            r.get("error", "")[:80],
        ])
    lineas += _tabla(("fichero", "modo", "OCR", "anot.", "TP", "FN", "FP", "solapes",
                      "manual", "fuga texto", "fuga PDF", "modo", "total s", "defectos",
                      "error"), filas_doc)
    lineas += ["", "## Tiempos", ""]
    lineas += _tabla(("métrica", "valor"), [
        ["OCR total", f"{res['tiempo_ocr_total_s']} s"],
        ["OCR medio", f"{res['tiempo_ocr_medio_s']} s"],
        ["OCR máximo", f"{res['tiempo_ocr_max_s']} s"],
        ["Anonimizar total", f"{res['tiempo_anon_total_s']} s"],
        ["Fase completa", f"{res['tiempo_total_s']} s"],
    ])
    if datos.get("extras"):
        lineas += ["", "## Extras (anotaciones fuera del manifiesto)", ""]
        lineas += _tabla(("fichero", "categoría", "texto", "trampa"),
                         [[e["fichero"], e.get("categoria"), e.get("texto"), e.get("trampa")]
                          for e in datos["extras"]])
    lineas += ["", "Un fallo de detección de cualquiera de las 24 categorías es defecto; "
              "la revisión humana sigue siendo la última barrera en datos reales.", ""]
    return "\n".join(lineas)


def ejecutar(cliente: httpx.Client, base: str, cab_tr: dict, cab_rev: dict,
             salida: Path, esperar_ocrs, *, commit: str = "",
             imprimir=print) -> dict:
    """Lanza la fase completa y deja `informe-anonimizacion-*.md/.json` en `salida`.

    Encola los 18 documentos a la vez y espera al OCR de todos antes de anonimizar: así se
    prueba también la cola (y ningún documento queda atascado tras un atasco anterior)."""
    inicio = datetime.now()
    datos_corpus, manifiesto = sensibles.construir()
    docs = manifiesto["documentos"]
    datos_cat = _json(cliente.get(f"{base}/api/v1/categories?activa=true",
                                  headers=cab_rev, timeout=60), (200,), "categorías")
    categorias_id = {c["codigo"]: c["id"] for c in datos_cat.get("items") or []
                     if c.get("id") and c.get("codigo")}
    defectos: list[dict] = []
    resultados: list[dict] = []
    fase_inicio = time.monotonic()
    subidos = []
    for nombre, info in docs.items():
        imprimir(f"  anonimización {nombre} ({info['modo']})")
        t_subida = time.monotonic()
        try:
            doc_id = _subir(cliente, base, cab_tr, nombre, datos_corpus[nombre])
            subidos.append((nombre, info, doc_id, t_subida, ""))
        except Exception as error:  # noqa: BLE001 - un fallo de un documento no corta la tanda
            subidos.append((nombre, info, None, t_subida,
                            f"{type(error).__name__}: {error}"[:300]))
    finales = esperar_ocrs(cliente, cab_tr, [d for _, _, d, _, _ in subidos if d])
    for nombre, info, doc_id, t_subida, error_subida in subidos:
        res = finales.get(doc_id) if doc_id else None
        estado = res["estado"] if res else ""
        ocr_s = round(res["fin"] - t_subida, 2) if res else 0.0
        reg = _procesar_documento(cliente, base, cab_tr, cab_rev, nombre, info, doc_id,
                                  estado, ocr_s, error_subida, categorias_id, defectos)
        resultados.append(reg)
        if reg.get("error"):
            imprimir(f"    {reg['error']}")
    categorias, agregado = _agregar(resultados)
    resumen = agregado["resumen"]
    tiempos_ocr = [r.get("tiempos", {}).get("ocr_s", 0) for r in resultados]
    tiempos_anon = [r.get("tiempos", {}).get("anonimizacion_s", 0) for r in resultados]
    resumen.update({
        "tiempo_ocr_total_s": round(sum(tiempos_ocr), 2),
        "tiempo_ocr_medio_s": round(sum(tiempos_ocr) / len(tiempos_ocr), 2) if tiempos_ocr else 0,
        "tiempo_ocr_max_s": round(max(tiempos_ocr), 2) if tiempos_ocr else 0,
        "tiempo_anon_total_s": round(sum(tiempos_anon), 2),
        "tiempo_total_s": round(time.monotonic() - fase_inicio, 2),
        "defectos": len(defectos),
    })
    fin = datetime.now()
    datos = {
        "inicio": inicio.isoformat(timespec="seconds"), "fin": fin.isoformat(timespec="seconds"),
        "commit": commit, "base": base,
        "corpus": {"documentos": len(resultados),
                   "sensibles": sum(1 for r in resultados if not r["trampa"]),
                   "trampas": sum(1 for r in resultados if r["trampa"]),
                   "categorias": list(sensibles.CATEGORIAS), "modos": list(sensibles.MODOS)},
        "resumen": resumen, "categorias": categorias,
        "documentos": [{k: v for k, v in r.items() if not k.startswith("_")}
                       for r in resultados],
        "extras": agregado["extras"], "defectos": defectos,
    }
    salida.mkdir(parents=True, exist_ok=True)
    base_nombre = f"informe-anonimizacion-{inicio:%Y-%m-%d-%H%M}"
    ruta_json, ruta_md = salida / f"{base_nombre}.json", salida / f"{base_nombre}.md"
    ruta_json.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    ruta_md.write_text(_markdown(datos, resultados, categorias, defectos), encoding="utf-8")
    return {"defectos": len(defectos), "md": str(ruta_md), "json": str(ruta_json),
            "resumen": resumen}


def _check() -> None:
    assert coincide("María López", "maria lopez")
    assert coincide("ES9121000418450200051332", "ES91 2100 0418 4502 0005 1332")
    assert not coincide("María López", "Juan Pérez")
    assert not coincide("", "")
    pares, extras = emparejar(
        [{"categoria": "DNI_NIE", "texto": "12345678Z"},
         {"categoria": "SEXO", "texto": "mujer"}],
        [{"categoria": "DNI_NIE", "texto_original": "12345678Z"},
         {"categoria": "SALUD", "texto_original": "otra cosa"},
         {"categoria": "SEXO", "texto_original": "hombre"}])
    assert pares[0]["anotacion"] is not None and pares[1]["anotacion"] is None
    assert len(extras) == 2
    assert fugas("hola █████", ["mujer"]) == []
    assert fugas("hola MUJER", ["mujer"]) == ["mujer"]
    assert fugas("maria lopez", ["María López"]) == ["María López"]
    assert sustitucion_ok("censurar", "mujer", "SEXO", "█████")
    assert not sustitucion_ok("censurar", "mujer", "SEXO", "█")
    assert sustitucion_ok("eliminado", "mujer", "SEXO", "")
    assert sustitucion_ok("tachado", "mujer", "SEXO", "█████")
    assert sustitucion_ok("etiqueta", "mujer", "SEXO", "[SEXO]")
    assert sustitucion_ok("iniciales", "María López", "NOMBRE_PERSONA", "M. L.")
    assert sustitucion_ok("pseudonimizado", "María López", "NOMBRE_PERSONA", "Persona A")
    assert sustitucion_ok("pseudonimizado", "mujer", "SEXO", "[SEXO 1]")
    assert not sustitucion_ok("pseudonimizado", "mujer", "SEXO", "mujer")
    datos = {"inicio": "2026-12-18T12:00:00", "fin": "2026-12-18T12:00:01",
             "commit": "x", "base": "http://app:8000", "resumen": {
                 "esperadas": 1, "detectadas": 1, "recall": 1.0, "falsos_positivos": 0,
                 "extras": 0, "falsos_positivos_trampa": 0, "fallos_ocr": 0,
                 "fallos_detector": 0, "fallos_flujo": 0, "solapes": 0,
                 "fugas_texto": 0, "fugas_pdf": 0,
                 "tiempo_ocr_total_s": 1.0, "tiempo_ocr_medio_s": 1.0,
                 "tiempo_ocr_max_s": 1.0, "tiempo_anon_total_s": 0.1,
                 "tiempo_total_s": 1.1}, "extras": []}
    assert _localizar_bloque(
        [{"bloques": [{"id": "b1", "texto": "Dato manual: MANUAL7"}]}], "MANUAL7"
    ) == ("b1", 13, 20, "MANUAL7")
    assert _localizar_bloque(
        [{"bloques": [{"id": "b1", "texto": "otra cosa"}]}], "MANUAL7") is None
    categorias = {c: {"documentos": 0, "esperadas": 0, "detectadas": 0, "recall": None,
                      "fallos_ocr": 0, "fallos_detector": 0, "fallos_flujo": 0,
                      "falsos_positivos": 0, "precision": None}
                  for c in sensibles.CATEGORIAS}
    md = _markdown(datos, [], categorias, [])
    assert "# Informe de anonimización" in md and "## Por categoría" in md
    print("ok: emparejamiento, fugas, modos y render del informe de anonimización")


def main(argv: list[str]) -> int:
    if "--check" in argv:
        _check()
        return 0
    print("Esta fase se lanza desde run.py con MONKEY_ANONIMIZACION=1 y OCR real.")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
