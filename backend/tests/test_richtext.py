"""Saneado del texto con formato y formas del PDF exportado (sin BD)."""

from app.services import export, richtext


def _texto_pdf(datos: bytes) -> str:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(datos)
    try:
        textpage = doc[0].get_textpage()
        try:
            return textpage.get_text_range()
        finally:
            textpage.close()
    finally:
        doc.close()


def test_sanear_quita_xss():
    sucio = ('<p style="color:#ff0000;background:url(javascript:alert(1));font-family:Arial">Hola'
             '<img src=x onerror="alert(1)"><script>alert(2)</script>'
             '<a href="javascript:alert(3)" class="c" data-x="1">enlace</a></p>'
             '<div onclick="x()" style="background-color:url(javascript:a)">otra</div>')
    html, texto = richtext.sanear(sucio)
    for veneno in ("img", "onerror", "script", "alert(2)", "javascript", "href", "<a", "class",
                   "data-x", "onclick", "url("):
        assert veneno not in html, veneno
    assert html == '<p style="color: #ff0000; font-family: arial">Holaenlace</p><div>otra</div>'
    assert texto == "Holaenlace\notra"


def test_sanear_formato_y_texto():
    html, texto = richtext.sanear('a<div><b>b</b><br></div><div><font face="Georgia" size="5" '
                                  'color="#00f" onmouseover="x">c</font></div><u>&lt;d&gt;')
    assert html == ('a<div><b>b</b><br></div><div><font face="georgia" size="5" color="#00f">c'
                    '</font></div><u>&lt;d&gt;</u>')
    assert texto == "a\nb\nc\n<d>"  # el <br> final de un div es el relleno del navegador
    marcado, mayor = richtext.a_reportlab(html)
    assert '<font face="Times-Roman" size="18" color="#00f">' in marcado and mayor == 18
    assert export.componer(["x"], False, {"1": html}).startswith(b"%PDF")


def test_pdf_censurar_y_borrar_sin_original():
    contenido = "Don Juan Pérez García, DNI 12345678Z, vive en Reus."
    notas = [{"inicio_offset": 4, "fin_offset": 21, "accion_aplicada": "censurar"},
             {"inicio_offset": 27, "fin_offset": 36, "accion_aplicada": "eliminado"}]
    for n in notas:
        n |= {"decision_revisor": "confirmado", "texto_sustitucion": None}
    marcado, tachado = export.marcar(contenido, notas)
    pdf = export.componer([marcado], True)
    texto = _texto_pdf(pdf)
    assert not tachado and "vive en Reus" in texto
    for original in ("Juan", "Pérez", "García", "12345678Z"):
        assert original not in texto and original.encode() not in pdf


def test_pdf_tachado_avisa():
    nota = {"inicio_offset": 0, "fin_offset": 4, "accion_aplicada": "tachado",
            "decision_revisor": "confirmado", "texto_sustitucion": None}
    marcado, tachado = export.marcar("Juan vive", [nota])
    pdf = export.componer([marcado], False, tachado=tachado)
    texto = _texto_pdf(pdf)
    assert tachado and export.AVISO_TACHADO in texto and "Juan" in texto


def test_tabla_del_editor_se_sanea_y_sale_en_el_pdf():
    html, texto = richtext.sanear(
        '<p>Antes</p><table><tbody><tr><td><b>A</b></td><td>B</td></tr>'
        '<tr><td colspan="2">C</td></tr></tbody></table><p>Después</p><script>x()</script>')
    assert "<table>" in html and 'colspan="2"' in html and "script" not in html
    assert texto == "Antes\nA\tB\nC\nDespués"  # celdas con tabulador, filas con salto
    salida = _texto_pdf(export.componer(["texto plano"], False, {"1": html}))
    assert "Antes" in salida and "A" in salida and "C" in salida and "Después" in salida


def test_vista_marca_los_offsets_del_texto_con_formato():
    html, texto = richtext.sanear('<p><b>Hola</b> mundo</p><p>Adiós</p>')
    assert texto == "Hola mundo\nAdiós"
    assert richtext.vista(html) == (
        '<p><b><span data-o="0">Hola</span></b><span data-o="4"> mundo</span></p>'
        '<p><span data-o="11">Adiós</span></p>')


def test_aplicar_conserva_formato_y_no_deja_el_original():
    html, texto = richtext.sanear('<p><b>Hola</b> mundo</p>')
    notas = [{"inicio_offset": 0, "fin_offset": 4, "accion_aplicada": "seudonimo",
              "decision_revisor": "confirmado", "texto_sustitucion": "Persona A"}]
    nuevo, tachado = richtext.aplicar(html, texto, notas)
    assert not tachado and "<b>" in nuevo and "Persona A" in nuevo and "Hola" not in nuevo
    salida = _texto_pdf(export.componer(["plano"], False, {"1": nuevo}))
    assert "Persona A" in salida and "Hola" not in salida


def test_aplicar_en_una_tabla_mantiene_la_rejilla():
    html, texto = richtext.sanear('<table><tr><td><b>Nombre</b></td><td>Juan</td></tr></table>')
    assert texto == "Nombre\tJuan"
    notas = [{"inicio_offset": 7, "fin_offset": 11, "accion_aplicada": "seudonimo",
              "decision_revisor": "confirmado", "texto_sustitucion": "Persona A"}]
    nuevo, _ = richtext.aplicar(html, texto, notas)
    assert "<table>" in nuevo and "<td>" in nuevo and "Persona A" in nuevo and "Juan" not in nuevo
    salida = _texto_pdf(export.componer(["plano"], False, {"1": nuevo}))
    assert "Nombre" in salida and "Persona A" in salida


def test_aplicar_no_sustituye_si_el_html_ya_no_casa():
    html, _ = richtext.sanear('<p><b>Hola</b></p>')
    assert richtext.aplicar(html, "otro texto", []) == (None, False)


def test_tabla_del_editor_con_fondo_de_columna():
    from reportlab.lib.styles import ParagraphStyle

    html, _ = richtext.sanear(
        '<table><tbody><tr><td style="background-color:#ffd6e0">A</td><td>B</td></tr>'
        '<tr><td style="background-color:#ffd6e0">C</td><td>D</td></tr></tbody></table>')
    assert html.count("background-color: #ffd6e0") == 2
    tabla = next(f for f in richtext.a_flowables(html, ParagraphStyle("x"), 400)
                 if hasattr(f, "_bkgrndcmds"))
    rangos = [(c[1], c[2]) for c in tabla._bkgrndcmds if c[0] == "BACKGROUND"]
    assert rangos == [((0, 0), (0, 0)), ((0, 1), (0, 1))]

def test_alineacion_se_conserva_y_llega_al_pdf():
    from reportlab.lib.styles import ParagraphStyle

    html, texto = richtext.sanear('<div style="text-align: center">Centrado</div>'
                                  '<div>Izquierda</div>'
                                  '<div style="text-align: justify">Justificado</div>')
    assert html == ('<div style="text-align: center">Centrado</div><div>Izquierda</div>'
                    '<div style="text-align: justify">Justificado</div>')
    assert texto == "Centrado\nIzquierda\nJustificado"
    flujo = richtext.a_flowables(html, ParagraphStyle("x"), 400)
    assert [f.style.alignment for f in flujo] == [1, 0, 4]


def test_alineacion_en_una_celda():
    from reportlab.lib.styles import ParagraphStyle

    html, _ = richtext.sanear('<table><tr><td style="text-align: right">A</td><td>B</td></tr></table>')
    tabla = next(f for f in richtext.a_flowables(html, ParagraphStyle("x"), 400) if hasattr(f, "_cellvalues"))
    assert tabla._cellvalues[0][0].style.alignment == 2
    assert tabla._cellvalues[0][1].style.alignment == 0
