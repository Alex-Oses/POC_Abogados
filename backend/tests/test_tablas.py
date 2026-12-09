"""Tablas (decisión 0023): detección barata, OTSL, ubicación en el texto y export anonimizado."""
import pypdfium2 as pdfium

from app.services import export, tablas

# Salida real de PaddleOCR-VL («OCR:» y «Table Recognition:») de una nómina escaneada con ruido.
OCR = ("Nómina enero 2026\n\nTrabajadora: Laura Martín Soler · DNI 87654321X\n\n"
       "Concepto: Unidades Precio Devengos Deducciones\nSalario base: 30 38,00 1.140,00\n"
       "Plus convenio: 30 5,00 150,00\nPlus transporte: 1 60,00 60,00\n"
       "Contingencias comunes: 4,70 % 63,45\nDesempleo: 1,55 % 20,93\nIRPF: 5,79 % 78,22\n"
       "Total: 1.350,00 162,60\n\nLíquido a percibir: 1.187,40 €")
OTSL = ("<fcel>Nómina enero 2026<lcel><lcel><lcel><lcel><nl>"
        "<fcel>Trabajadora: Laura Martin Soler : DNI 87654321X<lcel><lcel><lcel><lcel><nl>"
        "<fcel>Concepto<fcel>Unidades<fcel>Precio<fcel>Devengos<fcel>Deducciones<nl>"
        "<fcel>Salario base<fcel>30<fcel>38,00<fcel>1.140,00<ecel><nl>"
        "<fcel>Plus convenio<fcel>30<fcel>5,00<fcel>150,00<ecel><nl>"
        "<fcel>Plus transporte<fcel>1<fcel>60,00<fcel>60,00<ecel><nl>"
        "<fcel>Contingencias comunes<ecel><fcel>4,70 %<ecel><fcel>63,45<nl>"
        "<fcel>Desempleo<ecel><fcel>1,55 %<ecel><fcel>20,93<nl>"
        "<fcel>IRPF<ecel><fcel>5,79 %<ecel><fcel>78,22<nl>"
        "<fcel>Total<ecel><ecel><fcel>1.350,00<fcel>162,60<nl>"
        "<fcel>Líquido a percibir: 1.187,40 €<lcel><lcel><lcel><lcel><nl>")
# Tabla sin importes, con datos inventados: el OCR deja cada celda en una línea.
HORARIO = "Bloque\nHorario\nA\n9:00 – 10:00\nB\n9:00 – 10:00\nC\n9:00 – 10:00"
# Tabla de texto inventada (3 columnas de prosa, sin cifras por celda): el OCR aplana una celda
# por línea y el filtro barato debe pedir la rejilla al modelo.
TABLA_TEXTO = (
    "Clave\nDefinición breve\nDetalle de uso\n"
    "alfa\nContrato de prueba\nSe usa cuando el cliente necesita una descripción larga que ocupa "
    "varias palabras en una sola celda.\n"
    "beta\nAnexo simple\nSirve para enlazar documentos y se cita en la cláusula segunda del "
    "acuerdo marco.\n"
    "gamma\nResumen corto\nAgrupa varios anexos bajo un mismo identificador y se revisa cada "
    "trimestre.\n"
    "delta\nNota final\nCierra el expediente y se archiva junto al resto de la documentación "
    "del caso.")
TABLA_TEXTO_FILAS = [TABLA_TEXTO.splitlines()[i:i + 3]
                     for i in range(0, len(TABLA_TEXTO.splitlines()), 3)]
# Misma forma pero con una línea en blanco entre filas y una fila con dos celdas pegadas.
TABLA_TRAMOS = (
    "Código\nEtiqueta\nDescripción\n"
    "\n"
    "alfa\nFicha simple\nSe guarda cuando el expediente llega y todavía no tiene revisión "
    "asignada.\n"
    "\n"
    "beta Ficha doble\nSe usa para enlazar dos expedientes que comparten el mismo cliente.\n"
    "\n"
    "gamma\nFicha corta\nAgrupa varios anexos bajo un identificador común y se revisa cada "
    "trimestre.\n"
    "\n"
    "delta\nNota final\nCierra el expediente y se archiva junto al resto de la documentación.")
# Prosa normal: párrafos con líneas largas, no debe confundirse con una tabla.
PROSA_TRAMOS = (
    "Don Juan Pérez García, con DNI inventado, y domicilio en la calle Mayor,\n"
    "solicita la concesión del beneficio y manifiesta que carece de recursos suficientes.\n"
    "\n"
    "El solicitante aporta la documentación que se relaciona en el anexo primero y\n"
    "pide que se tenga por presentado el escrito con las copias adjuntas.\n"
    "\n"
    "Por todo lo anterior suplica al Juzgado que acuerde lo procedente conforme a derecho,\n"
    "y firma el presente documento en el lugar y la fecha indicados en el encabezamiento.\n"
    "\n"
    "Se advierte de que cualquier dato personal se tratará conforme al reglamento vigente,\n"
    "y de que el interesado puede ejercer sus derechos ante la autoridad de control.")


def test_parece_tabla_solo_con_varias_lineas_de_importes():
    assert tablas.parece_tabla(OCR)
    assert not tablas.parece_tabla("Don Juan, con DNI 12345678Z,\nsolicita justicia gratuita.\nTarragona, 2026")


def test_parece_tabla_con_horarios_aunque_no_haya_importes():
    # Horario en dos columnas que el OCR devuelve con una celda por línea.
    assert tablas.parece_tabla(HORARIO)


def test_parece_tabla_con_horas_escritas_con_punto():
    texto = "A\n1.00 – 2.00\nB\n1.00 – 2.00\nC\n1.00 – 2.00"
    assert tablas.parece_tabla(texto)


def test_detectar_tabla_de_texto_sin_cifras():
    # Tabla de 3 columnas de prosa: antes la descartaba el filtro barato y nunca se preguntaba al
    # modelo. Con la rejilla del modelo, las celdas se ubican en el texto aplanado.
    assert tablas.parece_tabla(TABLA_TEXTO)
    otsl = "".join("".join(f"<fcel>{c}" for c in fila) + "<nl>" for fila in TABLA_TEXTO_FILAS)
    [t] = tablas.detectar(b"", TABLA_TEXTO, lambda *_: (0, otsl))
    assert t["origen"] == "paddleocr-vl" and (t["filas"], t["columnas"]) == (5, 3)
    texto, [otra] = tablas.con_tabs(TABLA_TEXTO, [t])
    assert "alfa\tContrato de prueba\tSe usa cuando el cliente necesita" in texto
    assert "gamma\tResumen corto\tAgrupa varios anexos" in texto
    assert tablas.vigentes([otra], texto) == [otra]


def test_detectar_filas_separadas_por_linea_en_blanco():
    # Un enter entre columnas y una línea en blanco entre filas; el OCR pegó dos celdas cortas
    # («beta Ficha doble»). Se reconstruye una tabla con tabulador entre columnas.
    assert tablas.parece_tabla(TABLA_TRAMOS)
    otsl = "".join(f"<fcel>{l}<nl>" for l in TABLA_TRAMOS.splitlines() if l.strip())
    [t] = tablas.detectar(b"", TABLA_TRAMOS, lambda *_: (0, otsl))
    assert t["origen"] == "rejilla" and (t["filas"], t["columnas"]) == (5, 3)
    texto, [otra] = tablas.con_tabs(TABLA_TRAMOS, [t])
    assert "Código\tEtiqueta\tDescripción" in texto
    assert "beta\tFicha doble\tSe usa para enlazar dos expedientes" in texto
    assert "\n\n" not in texto  # la línea en blanco entre filas desaparece
    assert tablas.vigentes([otra], texto) == [otra]


def test_rejilla_no_inventa_tabla_con_parrafos_de_prosa():
    assert tablas.rejilla(PROSA_TRAMOS) == []


def test_detectar_empareja_etiqueta_y_valor_si_el_otsl_da_una_columna():
    # El modelo devuelve una sola celda por línea: se emparejan etiqueta (corta) y valor.
    par = ("Concepto\nDescripción del servicio\nAlfa\n1:00 – 2:00, 3:00 – 4:00\n"
           "Beta\n1:00 – 2:30\nGamma\n1:00 – 2:30")
    otsl = "".join(f"<fcel>{l}<nl>" for l in par.splitlines())
    [t] = tablas.detectar(b"", par, lambda *_: (0, otsl))
    assert t["origen"] == "rejilla" and (t["filas"], t["columnas"]) == (4, 2)
    texto, [otra] = tablas.con_tabs(par, [t])
    assert "Alfa\t1:00 – 2:00, 3:00 – 4:00" in texto
    assert tablas.vigentes([otra], texto) == [otra]


def test_detectar_infiere_tres_columnas_si_el_otsl_da_una_columna():
    # Cada celda en su línea (un enter entre columnas) y el modelo aplana la rejilla: el número
    # de columnas sale del patrón de cifras, no de suponer 2.
    tabla = ("Perfil\nJornadas\nHoras\nPuesto A\n10\n40\nPuesto B\n5\n20")
    otsl = "".join(f"<fcel>{l}<nl>" for l in tabla.splitlines())
    [t] = tablas.detectar(b"", tabla, lambda *_: (0, otsl))
    assert t["origen"] == "rejilla" and (t["filas"], t["columnas"]) == (3, 3)
    texto, _ = tablas.con_tabs(tabla, [t])
    assert "Puesto A\t10\t40" in texto and "Puesto B\t5\t20" in texto


def test_ubicar_tolera_el_orden_por_columnas_del_ocr():
    # El OCR lee una columna entera antes de la siguiente: la tabla se coloca igual.
    texto = "Perfil\nPuesto A\nPuesto B\nJornadas\n10\n5\nHoras\n40\n20"
    t = tablas.ubicar(texto, [["Perfil", "Jornadas", "Horas"], ["Puesto A", "10", "40"],
                              ["Puesto B", "5", "20"]])
    assert (t["filas"], t["columnas"]) == (3, 3)
    nuevo, _ = tablas.con_tabs(texto, [t])
    assert "Perfil\tJornadas\tHoras" in nuevo and "Puesto A\t10\t40" in nuevo


def test_con_tabs_empareja_las_celdas_de_un_horario():
    otsl = ("<fcel>Bloque<fcel>Horario<nl>"
            "<fcel>A<fcel>9:00 – 10:00<nl><fcel>B<fcel>9:00 – 10:00<nl>"
            "<fcel>C<fcel>9:00 – 10:00")
    t = tablas.ubicar(HORARIO, tablas.filas_otsl(otsl))
    texto, [otra] = tablas.con_tabs(HORARIO, [t])
    assert "A\t9:00 – 10:00" in texto
    assert (otra["filas"], otra["columnas"]) == (4, 2)
    assert tablas.vigentes([otra], texto) == [otra]


def test_otsl_quita_titulos_y_respeta_celdas_vacias():
    filas = tablas.filas_otsl(OTSL)
    assert len(filas) == 8 and filas[0][0] == "Concepto" and filas[-1] == ["Total", "", "", "1.350,00", "162,60"]


def test_ubicar_da_tramos_del_texto_original():
    t = tablas.ubicar(OCR, tablas.filas_otsl(OTSL))
    assert (t["filas"], t["columnas"]) == (8, 5)
    for c in t["celdas"]:
        if c["inicio"] is not None:
            assert OCR[c["inicio"]:c["fin"]].strip()  # cada celda es un trozo del texto
    assert OCR[t["rango"]["inicio"]:t["rango"]["fin"]].startswith("Concepto")
    assert tablas.vigentes([t], OCR) == [t]
    # Tras editar el texto, las celdas se recolocan en vez de perder la tabla.
    editado = "Cabecera añadida\n" + OCR + " editado"
    [otra] = tablas.vigentes([t], editado)
    assert otra["hash_contenido"] == tablas.huella(editado)
    assert editado[otra["rango"]["inicio"]:otra["rango"]["fin"]].startswith("Concepto")


def test_con_tabs_separa_las_celdas_y_recoloca_los_tramos():
    t = tablas.ubicar(OCR, tablas.filas_otsl(OTSL))
    texto, [otra] = tablas.con_tabs(OCR, [t])
    assert "Concepto\tUnidades\tPrecio\tDevengos\tDeducciones" in texto
    assert "Salario base\t30\t38,00\t1.140,00\t" in texto
    for c in otra["celdas"]:
        if c["inicio"] is not None:
            assert texto[c["inicio"]:c["fin"]] == c["texto"]  # tramos válidos en el texto nuevo
    assert tablas.vigentes([otra], texto) == [otra]
    assert "1.140,00" in texto


def test_ubicar_sin_coincidencia_no_inventa_tabla():
    assert tablas.ubicar(OCR, [["Concepto", "Importe"], ["Otra cosa", "99,99"]]) is None


def test_detectar_no_llama_al_modelo_si_no_parece_tabla():
    def leer(*_):
        raise AssertionError("no debería llamar al modelo")
    assert tablas.detectar(b"", "Texto corriente sin importes.", leer) == []


def test_export_pinta_tabla_y_anonimiza_dentro_de_una_celda():
    t = tablas.ubicar(OCR, tablas.filas_otsl(OTSL))
    ini = OCR.index("1.140,00")
    anot = [{"inicio_offset": ini, "fin_offset": ini + 8, "decision_revisor": "confirmado",
             "accion_aplicada": "etiqueta", "texto_sustitucion": "[IMPORTE]"}]
    filas = [["" for _ in range(t["columnas"])] for _ in range(t["filas"])]
    for c in t["celdas"]:
        if c["inicio"] is not None:
            filas[c["f"]][c["c"]] = export._tramo(OCR, anot, c["inicio"], c["fin"])[0]
    antes = export._tramo(OCR, anot, 0, t["rango"]["inicio"])[0]
    pdf = export.componer([[antes, {"tabla": filas}, ""]], False)
    texto = "".join(p.get_textpage().get_text_range() for p in pdfium.PdfDocument(pdf))
    assert "[IMPORTE]" in texto and "1.140,00" not in texto and "Deducciones" in texto


def _pdf_con_tabla(rejilla: bool) -> bytes:
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    filas = [["Casilla", "Concepto", "Importe"], ["0003", "Rendimientos del trabajo", "16.200,00"],
             ["0435", "Base imponible general", "14.250,75"]]
    t = Table(filas)
    if rejilla:
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.8, (0, 0, 0))]))
    b = io.BytesIO()
    SimpleDocTemplate(b, pagesize=A4).build([Paragraph("Declaración IRPF 2025", getSampleStyleSheet()["Normal"]), t])
    return b.getvalue()


def _texto(pdf: bytes) -> str:
    return pdfium.PdfDocument(pdf)[0].get_textpage().get_text_range().replace("\r\n", "\n")


def test_pdf_digital_usa_pdfplumber_sin_llamar_al_modelo():
    pdf = _pdf_con_tabla(True)

    def leer(*_):
        raise AssertionError("con capa de texto y tabla no debería llamar al modelo")
    [t] = tablas.detectar(b"", _texto(pdf), leer, pdf, 1)
    assert t["origen"] == "pdfplumber" and (t["filas"], t["columnas"]) == (3, 3)


def test_pdf_digital_sin_tabla_de_pdfplumber_pasa_al_modelo():
    pdf = _pdf_con_tabla(False)  # sin líneas: pdfplumber no la ve
    llamadas = []

    def leer(_png, prompt):
        llamadas.append(prompt)
        return 0, "<fcel>Casilla<fcel>Concepto<fcel>Importe<nl><fcel>0003<fcel>Rendimientos del trabajo<fcel>16.200,00<nl>"
    contenido = _texto(pdf) + "\n0013 Gastos 1.033,20 5,00 %\n0545 Cuota 1.894,32 2,00 %\n0610 Resultado -312,45 1,00 %"
    [t] = tablas.detectar(b"", contenido, leer, pdf, 1)
    assert llamadas == [tablas.PROMPT] and t["origen"] == "paddleocr-vl"


def test_ubicar_tolera_una_letra_distinta_entre_pasadas():
    texto = "Casilla Concepto Importe\n0013 Gastos deducibles 1.033,20\n0435 Base imponible 14.250,75"
    t = tablas.ubicar(texto, [["Casilla", "Concepto", "Importe"], ["0013", "Gastos dedicibles", "1.033,20"],
                              ["0435", "Base imponible", "14.250,75"]])
    celda = next(c for c in t["celdas"] if (c["f"], c["c"]) == (1, 1))
    assert texto[celda["inicio"]:celda["fin"]].strip() == "Gastos deducibles"  # se pinta el texto del OCR


def test_visor_recibe_filas_con_el_texto_de_cada_celda():
    from app.services.documents import _tabla_visor
    t = tablas.ubicar(OCR, tablas.filas_otsl(OTSL))
    v = _tabla_visor(t, OCR)
    assert v["filas"][0] == ["Concepto", "Unidades", "Precio", "Devengos", "Deducciones"]
    assert v["filas"][1][3] == "1.140,00" and v["filas"][1][4] == ""


def test_dos_tablas_y_cabecera_combinada():
    otsl = ("<fcel>Resumen<lcel><lcel><nl>"
            "<fcel>Concepto<fcel>Importes<lcel><nl><fcel>Base<fcel>100,00<fcel>21,00<nl><fcel>Total<fcel>121,00<ecel><nl>"
            "<fcel>Firmado en Tarragona<lcel><lcel><nl>"
            "<fcel>Casilla<fcel>Importe<nl><fcel>0003<fcel>16.200,00<nl>")
    b = tablas.bloques_otsl(otsl)
    assert [len(x["filas"]) for x in b] == [3, 2]  # los títulos a todo lo ancho cortan
    assert b[0]["spans"] == [[0, 1, 2]] and b[0]["filas"][0] == ["Concepto", "Importes", ""]
    texto = ("Resumen\nConcepto Importes\nBase 100,00 21,00\nTotal 121,00\nFirmado en Tarragona\n"
             "Casilla Importe\n0003 16.200,00")
    halladas = tablas.detectar(b"", texto + "\n1,00 2,00\n3,00 4,00", lambda *_: (0, otsl))
    assert [(t["filas"], t["columnas"]) for t in halladas] == [(3, 3), (2, 2)]
    assert halladas[1]["rango"]["inicio"] > halladas[0]["rango"]["fin"]


def test_export_con_celda_combinada():
    pdf = export.componer([[{"tabla": [["Concepto", "Importes", ""], ["Base", "100,00", "21,00"]],
                             "spans": [[0, 1, 2]]}]], False)
    assert "Importes" in "".join(p.get_textpage().get_text_range() for p in pdfium.PdfDocument(pdf))
