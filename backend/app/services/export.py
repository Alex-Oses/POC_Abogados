"""PDF final reconstruido desde el texto (0007, docs/export/pdf.md, modo secuencial).

Ningún píxel del original: lienzo nuevo con ReportLab y el texto ya sustituido.
`invariant=1` hace el PDF determinista, así el hash es reproducible.
"""

import hashlib
import io
from xml.sax.saxutils import escape

from psycopg import Connection

from app.core import storage
from app.core.errors import AppError
from app.core.logging import log
from app.db.queries import SQL
from app.services import audit, imagenes, richtext, tablas
from app.services.documents import imagen_pagina

AVISO_TACHADO = "Documento NO anonimizado: tachado solo para revisión interna"


def marcar(contenido: str, anotaciones: list[dict]) -> tuple[str, bool]:
    """Marcado de ReportLab de un bloque con cada forma como en la vista previa.
    censurar/borrar dibujan relleno del mismo ancho: los caracteres originales no se escriben."""
    salida, pos, tachado = [], 0, False
    for a in sorted(anotaciones, key=lambda a: a["inicio_offset"]):
        if a["decision_revisor"] == "falso_positivo" or a["accion_aplicada"] == "mantenido":
            continue
        # Solapes: se recorta a lo que queda sin tratar. Descartar la anotación dejaría
        # texto original a la vista en el PDF (A-09), así que nunca se salta un tramo.
        inicio, fin = max(a["inicio_offset"], pos), a["fin_offset"]
        if inicio >= fin:
            continue
        original = contenido[inicio:fin].replace("\n", " ")
        accion = a["accion_aplicada"]
        if accion == "censurar":
            trozo = (f'<font color="#3A3A3A" backColor="#3A3A3A">'
                     f'{richtext._relleno(original, chr(0xA0))}</font>')
        elif accion == "eliminado":
            trozo = f'<font color="#C8C8C8">{richtext._relleno(original, chr(0xA6))}</font>'  # ¦ rayado claro
        elif accion == "tachado":
            tachado = True
            trozo = f'<font backColor="#E6E6E6"><strike>{escape(original)}</strike></font>'
        else:  # etiqueta, pseudonimizado, iniciales
            nuevo = (a["texto_sustitucion"] or "").replace("\n", " ") or "█"
            trozo = f'<font color="#FFFFFF" backColor="#4A4A4A">&nbsp;{escape(nuevo)}&nbsp;</font>'
        salida += [escape(contenido[pos:inicio]), trozo]
        pos = fin
    salida.append(escape(contenido[pos:]))
    return "".join(salida), tachado


def _tramo(contenido: str, anotaciones: list[dict], a: int, b: int) -> tuple[str, bool]:
    """`marcar` de contenido[a:b] con las anotaciones recortadas a ese tramo (nunca se pierde
    una: la parte que cae dentro se trata igual)."""
    dentro = [{**x, "inicio_offset": max(x["inicio_offset"], a) - a, "fin_offset": min(x["fin_offset"], b) - a}
              for x in anotaciones if x["fin_offset"] > a and x["inicio_offset"] < b]
    return marcar(contenido[a:b], dentro)


def _tablas_ocr(conexion: Connection, version_id) -> dict:
    """Metadatos del OCR por página: tablas (decisión 0023) e imágenes detectadas."""
    fila = conexion.execute(
        "SELECT o.metadatos_proceso->'paginas' AS paginas FROM versiones_documento v "
        "JOIN versiones_documento o ON o.documento_id = v.documento_id AND o.tipo_version = 'ocr_texto' "
        "WHERE v.id = %(id)s ORDER BY o.numero_version DESC LIMIT 1", {"id": version_id}).fetchone()
    return {int(n): p for n, p in ((fila or {}).get("paginas") or {}).items()}


def _htmls_ocr(conexion: Connection, version_id) -> dict:
    """HTML saneado por página guardado al editar la transcripción (formato del mini Word)."""
    fila = conexion.execute(
        "SELECT o.metadatos_proceso->'paginas_html' AS html FROM versiones_documento v "
        "JOIN versiones_documento o ON o.documento_id = v.documento_id AND o.tipo_version = 'ocr_texto' "
        "WHERE v.id = %(id)s ORDER BY o.numero_version DESC LIMIT 1", {"id": version_id}).fetchone()
    return {int(n): h for n, h in ((fila or {}).get("html") or {}).items() if h}


def _htmls_marcados(conexion: Connection, version_id, bloques_version_id) -> tuple[dict, bool]:
    """HTML de cada página con las sustituciones aplicadas, solo si sigue casando con el texto
    revisado (si no, esa página va en plano: nunca se sustituye en el sitio equivocado)."""
    htmls = _htmls_ocr(conexion, bloques_version_id)
    if not htmls:
        return {}, False
    anotaciones = conexion.execute(SQL["anotaciones_para_aplicar"],
                                   {"version_id": version_id}).fetchall()
    bloques = conexion.execute(SQL["bloques_version"], {
        "version_id": bloques_version_id, "pagina": None, "limit": 100000, "offset": 0}).fetchall()
    salida, tachado = {}, False
    for b in bloques:
        html = htmls.get(b["pagina_numero"])
        if not html:
            continue
        saneado, texto = richtext.sanear(html)
        if texto != b["contenido"]:
            continue
        propias = [a for a in anotaciones if a["bloque_id"] == b["id"]]
        nuevo, t = richtext.aplicar(saneado, texto, propias)
        if nuevo is not None:
            salida[str(b["pagina_numero"])] = nuevo
            tachado |= t
    return salida, tachado


def _layout_imagenes(conexion: Connection, version_id) -> dict:
    """Ajustes de las imágenes en el visor: {pagina: [{i, ancho_pct, offset}]}."""
    fila = conexion.execute(
        "SELECT metadatos_proceso->'imagenes_layout' AS l FROM versiones_documento WHERE id = %(id)s",
        {"id": version_id}).fetchone()
    return {int(n): v for n, v in ((fila or {}).get("l") or {}).items()}


def paginas_marcadas(conexion: Connection, version_id, bloques_version_id) -> tuple[list[list], bool]:
    """Como `anonymize.texto_plano`, pero en marcado con las formas de la maqueta. Cada página es
    una lista de elementos: texto marcado (str), {"tabla": filas de celdas marcadas} o
    {"imagen": {"pagina", "bbox"}} (rótulo o recorte, lo decide `componer`)."""
    anotaciones = conexion.execute(SQL["anotaciones_para_aplicar"],
                                   {"version_id": version_id}).fetchall()
    bloques = conexion.execute(SQL["bloques_version"], {
        "version_id": bloques_version_id, "pagina": None, "limit": 100000, "offset": 0}).fetchall()
    meta_de = _tablas_ocr(conexion, bloques_version_id)
    layout_de = _layout_imagenes(conexion, bloques_version_id)
    paginas: dict[int, list] = {}
    hay_tachado = False
    for b in bloques:
        contenido, propias = b["contenido"], [a for a in anotaciones if a["bloque_id"] == b["id"]]
        n, meta = b["pagina_numero"], meta_de.get(b["pagina_numero"]) or {}
        cortes: list[tuple[int, int, dict]] = []  # (inicio, fin, elemento) sobre el contenido
        for t in tablas.vigentes(meta.get("tablas"), contenido):
            filas = [["" for _ in range(t["columnas"])] for _ in range(t["filas"])]
            for celda in t["celdas"]:  # fuera de las celdas no se pinta nada de la tabla
                if celda["inicio"] is not None:
                    filas[celda["f"]][celda["c"]], tachado = _tramo(contenido, propias, celda["inicio"], celda["fin"])
                    hay_tachado |= tachado
            cortes.append((t["rango"]["inicio"], t["rango"]["fin"], {"tabla": filas, "spans": t.get("spans") or []}))
        for idx, im in enumerate(meta.get("imagenes") or []):
            im = dict(im)
            for aj in layout_de.get(n) or []:
                if aj.get("i") == idx:
                    im.update(w=aj.get("w"), x=aj.get("x"), borrada=aj.get("borrada"))
                    if aj.get("offset") is not None:
                        im["offset"] = aj["offset"]
                        im["hash_contenido"] = tablas.huella(contenido)
            # Texto editado tras el OCR: el offset ya no vale y la imagen va al final de la página.
            sitio = im["offset"] if im.get("hash_contenido") == tablas.huella(contenido) else len(contenido)
            sitio = min(sitio, len(contenido))
            if im.get("borrada"):  # el revisor la quitó
                continue
            cortes.append((sitio, sitio, {"imagen": {"pagina": n, "bbox": im["bbox"], "w": im.get("w"), "x": im.get("x")}}))
        elementos: list = []
        pos = 0
        for inicio, fin, elemento in sorted(cortes, key=lambda c: c[0]):
            inicio = max(inicio, pos)  # una imagen dentro de una tabla va detrás de la tabla
            texto, tachado = _tramo(contenido, propias, pos, inicio)
            hay_tachado |= tachado
            elementos += [texto, elemento]
            pos = max(pos, fin, inicio)
        texto, tachado = _tramo(contenido, propias, pos, len(contenido))
        hay_tachado |= tachado
        elementos.append(texto)
        paginas.setdefault(b["pagina_numero"], []).extend(elementos)
    return [v for _, v in sorted(paginas.items())], hay_tachado


def _config(conexion: Connection, clave: str, defecto):
    fila = conexion.execute(SQL["config_valor"], {"clave": clave}).fetchone()
    return fila["valor"] if fila else defecto


def _tabla(filas: list[list[str]], estilo, ancho: float, Paragraph, Table, TableStyle, colors, spans=None):
    """Rejilla con cabecera repetida si salta de página. Las celdas ya vienen marcadas."""
    t = Table([[Paragraph(c or "&nbsp;", estilo) for c in f] for f in filas],
              colWidths=[ancho / len(filas[0])] * len(filas[0]), repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]
                          + [("SPAN", (c0, f), (c1, f)) for f, c0, c1 in spans or []]))
    return t


def _imagen(im: dict, recorte, estilo, ancho: float, Paragraph):
    """Recorte de la imagen (PDF transcrito) o el rótulo «[Imagen]» (anonimizado: ningún píxel)."""
    if recorte:
        from reportlab.platypus import Image
        try:
            png = recorte(im["pagina"], im["bbox"])
            b = im["bbox"]
            if im.get("w"):  # tamaño y margen que dejó el revisor en el visor (fracciones de la columna)
                escala = min(ancho * float(im["w"]) / b["ancho"], 640 / b["alto"])
            else:  # tamaño real del escaneo (150 ppp), con tope para firmas o sellos enormes
                escala = min(ancho / b["ancho"], 220 / b["alto"], 72 / 150)
            foto = Image(io.BytesIO(png), b["ancho"] * escala, b["alto"] * escala, hAlign="LEFT")
            margen = min(float(im.get("x") or 0), 1.0) * ancho
            if margen > 0.5:
                from reportlab.platypus import Table
                foto = Table([[foto]], colWidths=[margen + b["ancho"] * escala], hAlign="LEFT",
                             style=[("LEFTPADDING", (0, 0), (-1, -1), margen), ("RIGHTPADDING", (0, 0), (-1, -1), 0)])
            return foto
        except Exception:  # noqa: BLE001 - sin recorte, el rótulo
            log.warning("export_recorte_fallido", extra={"detalle": f"pagina {im['pagina']}"})
    return Paragraph('<font color="#666666" backColor="#EEEEEE">&nbsp;[Imagen]&nbsp;</font>', estilo)


def componer(paginas: list[str], marca_agua: bool, htmls: dict | None = None,
             tachado: bool = False, recorte=None) -> bytes:
    """`htmls` ({"n": html saneado}) solo sin anonimizar: las sustituciones van sobre offsets del
    texto plano, así que el PDF anonimizado sale sin formato. `paginas` ya viene en marcado
    de ReportLab (`marcar`)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    estilo = getSampleStyleSheet()["BodyText"]
    salida = io.BytesIO()

    def pie(canvas, documento):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        if marca_agua:
            canvas.drawString(70, 815, "ANONIMIZADO - CONFIDENCIAL")
        canvas.drawRightString(525, 30, str(documento.page))
        canvas.restoreState()

    # Metadatos limpios: sin autor, título ni fechas reales.
    doc = SimpleDocTemplate(salida, pagesize=A4, invariant=1, title="", author="", subject="",
                            creator="", producer="", leftMargin=70.9, rightMargin=70.9)
    historia = []
    if tachado:
        historia.append(Paragraph(f'<font color="#B00020"><b>{AVISO_TACHADO}</b></font>', estilo))
    ancho = A4[0] - 2 * 70.9
    for i, elementos in enumerate(paginas or [""]):
        elementos = [elementos] if isinstance(elementos, str) else elementos
        if i:
            historia.append(PageBreak())
        if (htmls or {}).get(str(i + 1)):
            try:
                flujo = richtext.a_flowables(htmls[str(i + 1)], estilo, ancho)
            except ValueError:  # marcado que ReportLab no acepta: la página sale en texto plano
                flujo = []
            if flujo:
                historia += flujo
                # El HTML no lleva las imágenes (van aparte): se añaden al final de la página.
                for elemento in elementos:
                    if isinstance(elemento, dict) and "imagen" in elemento:
                        historia += [Spacer(1, 4),
                                     _imagen(elemento["imagen"], recorte, estilo, ancho, Paragraph),
                                     Spacer(1, 4)]
                continue
        for elemento in elementos:
            if isinstance(elemento, dict) and "tabla" in elemento:
                historia += [Spacer(1, 6), _tabla(elemento["tabla"], estilo, ancho, Paragraph, Table, TableStyle, colors, elemento.get("spans")), Spacer(1, 6)]
                continue
            if isinstance(elemento, dict):  # imagen: recorte solo si quien llama lo da (transcrito)
                historia += [Spacer(1, 4), _imagen(elemento["imagen"], recorte, estilo, ancho, Paragraph), Spacer(1, 4)]
                continue
            for parrafo in elemento.split("\n\n"):
                # El texto que no cabe pasa a la página siguiente: no se corta.
                if parrafo.strip() or len(elementos) == 1:
                    historia.append(Paragraph(parrafo.replace("\n", "<br/>") or "&nbsp;", estilo))
    doc.build(historia, onFirstPage=pie, onLaterPages=pie)
    return salida.getvalue()


def vista_previa(conexion: Connection, doc: dict) -> bytes:
    """`POST /transform/build`: la vigente, sin cambiar estados."""
    version_id = doc["v_id"]
    bloques_de = version_id
    if doc["v_tipo"] == "final_aprobado":
        bloques_de = doc["v_meta"]["version_revisada_id"]
        version_id = bloques_de
    paginas, tachado = paginas_marcadas(conexion, version_id, bloques_de)
    if doc["v_tipo"] == "ocr_texto":
        htmls = (doc["v_meta"] or {}).get("paginas_html")
    else:  # ya anonimizada: el formato se conserva aplicando las sustituciones al HTML
        htmls, t = _htmls_marcados(conexion, version_id, bloques_de)
        tachado |= t
    return componer(paginas, bool(_config(conexion, "pdf_export_incluir_marcas_agua", True)),
                    htmls, tachado)


def exportar(conexion: Connection, documento_id, usuario: dict, request) -> tuple[bytes, str, str]:
    doc = conexion.execute(SQL["doc_bloquear"], {"id": documento_id}).fetchone()
    if not doc or doc["estado"] == "eliminado":
        raise AppError("DOCUMENTO_NO_ENCONTRADO", "El documento no existe", 404)
    if doc["estado"] not in ("aprobado", "exportado"):
        raise AppError("ESTADO_INVALIDO", "Solo se exporta un documento aprobado (A-17)", 409)
    final = conexion.execute(SQL["version_final_doc"], {"documento_id": documento_id}).fetchone()
    if not final:
        raise AppError("ESTADO_INVALIDO", "No hay versión final aprobada", 409)
    nombre = doc["nombre_original"].rsplit(".", 1)[0] + "_anon.pdf"
    huella = final["metadatos_proceso"].get("hash_export")

    if doc["estado"] == "exportado" and final["ruta_pdf"] and huella:
        # A-18: idempotente; nunca se regenera sobre la misma versión.
        try:
            pdf = storage.leer(final["ruta_pdf"], cifrado=False)
        except AppError as error:
            raise AppError("EXPORT_INTEGRITY", "Falta el PDF exportado", 500) from error
        if hashlib.sha256(pdf).hexdigest() != huella:
            raise AppError("EXPORT_INTEGRITY", "El PDF exportado no supera la integridad", 500)
        return pdf, huella, nombre

    revisada = final["metadatos_proceso"]["version_revisada_id"]
    pendientes = conexion.execute(SQL["anotaciones_pendientes"], {"version_id": revisada}).fetchall()
    if pendientes:
        raise AppError("ANOTACIONES_PENDIENTES", "Hay anotaciones sin decisión o sin bloque", 422)
    paginas, tachado = paginas_marcadas(conexion, revisada, revisada)
    htmls, t = _htmls_marcados(conexion, revisada, revisada)
    pdf = componer(paginas, bool(_config(conexion, "pdf_export_incluir_marcas_agua", True)),
                   htmls, tachado or t)
    huella = hashlib.sha256(pdf).hexdigest()
    ruta = f"{documento_id}/v{final['numero_version']}.pdf"
    storage.guardar(ruta, pdf, cifrar=False)  # el PDF ya está anonimizado
    conexion.execute(SQL["version_pdf_set"], {"id": final["id"], "ruta": ruta, "hash": huella})
    conexion.execute(SQL["doc_exportado"], {"id": documento_id})
    audit.registrar(conexion, "PDF_EXPORTADO", request=request, usuario_id=usuario["usuario_id"],
                    entidad_tipo="documento", entidad_id=documento_id,
                    detalle={"version_id": str(final["id"]), "hash": huella, "bytes": len(pdf)})
    return pdf, huella, nombre


def transcrito(conexion: Connection, doc: dict, usuario: dict, request) -> tuple[bytes, str]:
    """PDF de la última transcripción, sin anonimizar y con el formato de la página.
    No se guarda: contiene datos personales y se genera al pedirlo."""
    if doc["estado"] in ("pendiente", "ocr_procesando"):
        raise AppError("ESTADO_INVALIDO", "La transcripción aún no ha terminado", 409)
    ocr = conexion.execute(SQL["version_ocr_ultima"], {"documento_id": doc["id"]}).fetchone()
    if not ocr:
        raise AppError("SIN_TEXTO", "No hay transcripción", 422)
    # Sin anotaciones: la versión OCR no tiene; paginas_marcadas solo escapa el texto.
    paginas, _ = paginas_marcadas(conexion, ocr["id"], ocr["id"])
    def recorte(numero: int, bbox: dict) -> bytes:
        return imagenes.recorte(imagen_pagina(doc, numero), bbox)

    pdf = componer(paginas, False, (ocr["metadatos_proceso"] or {}).get("paginas_html"), recorte=recorte)
    audit.registrar(conexion, "PDF_TRANSCRITO_EXPORTADO", request=request,
                    usuario_id=usuario["usuario_id"], entidad_tipo="documento",
                    entidad_id=doc["id"], detalle={"version_id": str(ocr["id"]), "bytes": len(pdf)})
    return pdf, doc["nombre_original"].rsplit(".", 1)[0] + "_trans.pdf"
