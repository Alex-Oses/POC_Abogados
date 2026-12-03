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


def test_parece_tabla_solo_con_varias_lineas_de_importes():
    assert tablas.parece_tabla(OCR)
    assert not tablas.parece_tabla("Don Juan, con DNI 12345678Z,\nsolicita justicia gratuita.\nTarragona, 2026")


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
    assert tablas.vigentes([t], OCR) == [t] and tablas.vigentes([t], OCR + " editado") == []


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
