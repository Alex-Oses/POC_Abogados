"""Versionado «solo cambios» (V16): bloques inmutables compartidos entre versiones.

Comprueba que las versiones nuevas comparten los bloques (sin copiar texto ni geometría),
que editar crea un bloque nuevo y reapunta solo el mapa de la versión, que las anotaciones
siguen al bloque reapuntado, que `final_aprobado` deriva el texto de `version_revisada_id`
y que la búsqueda FTS resuelve esa versión. Datos ficticios (AGENTS.md).
"""

import io
import json
import os
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import hash_password
from app.db.queries import SQL
from app.main import app

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_TEST_URL"), reason="sin DATABASE_TEST_URL")
CLAVE = "una-clave-larga-123"
PAGINAS = [
    "DOCUMENTO NACIONAL DE IDENTIDAD\nDon Juan Pérez García\nDNI 12345678Z",
    "Volante de empadronamiento\nTexto original de la segunda página",
]


def _pdf() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    lienzo = canvas.Canvas(buffer, pagesize=A4)
    lienzo.setTitle(f"versionado-{uuid4().hex}")
    alto = A4[1]
    for texto in PAGINAS:
        y = alto - 72
        for linea in texto.split("\n"):
            lienzo.drawString(72, y, linea)
            y -= 16
        lienzo.showPage()
    lienzo.save()
    return buffer.getvalue()


@pytest.fixture()
def usuario():
    email = f"bloques-{uuid4().hex[:10]}@icat.local"
    with psycopg.connect(settings.database_url) as c:
        uid = c.execute("INSERT INTO usuarios (email, nombre, password_hash) VALUES (%s, 'Bloques', %s) "
                        "RETURNING id", (email, hash_password(CLAVE))).fetchone()[0]
        for rol in ("transcriptor", "revisor"):
            c.execute("INSERT INTO usuarios_roles VALUES (%s, %s)", (uid, rol))
    yield email


def _mapa(conexion, version_id):
    """Mapa página → bloque de la versión."""
    return {fila[1]: fila[0] for fila in conexion.execute(
        "SELECT bloque_id, pagina_numero FROM version_bloques WHERE version_id = %s",
        (version_id,)).fetchall()}


def test_versionado_solo_cambios(usuario):
    with TestClient(app) as cliente:
        token = cliente.post("/api/v1/user/login",
                             json={"email": usuario, "password": CLAVE}).json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}

        # Subida OCR: una versión ocr_texto con un bloque por página.
        r = cliente.post("/api/v1/transform/document", headers={**h, "Accept": "application/x-ndjson"},
                         files={"file": ("versionado.pdf", _pdf(), "application/pdf")},
                         data={"modo": "doble"})
        eventos = [json.loads(linea) for linea in r.text.splitlines()]
        doc_id = eventos[-1]["id"]
        with psycopg.connect(settings.database_url) as c:
            v_ocr, num_ocr = c.execute(
                "SELECT id, numero_version FROM versiones_documento WHERE documento_id = %s "
                "AND tipo_version = 'ocr_texto'", (doc_id,)).fetchone()
            mapa_ocr = _mapa(c, v_ocr)
            assert set(mapa_ocr) == {1, 2}
            bloque_p1, bloque_p2 = mapa_ocr[1], mapa_ocr[2]
            assert c.execute("SELECT count(*) FROM bloques_layout WHERE documento_id = %s",
                             (doc_id,)).fetchone()[0] == 2

        # Editar página 2 (copy-on-write): bloque nuevo y mapa reapuntado; el original sigue.
        nuevo_p2 = "Texto editado con palabraunica de la segunda página"
        assert cliente.patch(f"/api/v1/documents/{doc_id}/pages/2", headers=h,
                             json={"texto": nuevo_p2}).status_code == 204
        with psycopg.connect(settings.database_url) as c:
            mapa_ocr = _mapa(c, v_ocr)
            bloque_p2_nuevo = mapa_ocr[2]
            assert bloque_p2_nuevo != bloque_p2 and mapa_ocr[1] == bloque_p1
            assert c.execute("SELECT contenido FROM bloques_layout WHERE id = %s",
                             (bloque_p2,)).fetchone()[0] == PAGINAS[1]
            assert c.execute("SELECT contenido FROM bloques_layout WHERE id = %s",
                             (bloque_p2_nuevo,)).fetchone()[0] == nuevo_p2
            assert c.execute("SELECT count(*) FROM bloques_layout WHERE documento_id = %s",
                             (doc_id,)).fetchone()[0] == 3

        # El texto de la versión se deriva del mapa de bloques.
        ver_ocr = cliente.get(f"/api/v1/documents/{doc_id}/versions/{num_ocr}", headers=h).json()
        assert nuevo_p2 in ver_ocr["contenido_texto"] and ver_ocr["contenido_html"] is None
        p2 = cliente.get(f"/api/v1/documents/{doc_id}/versions/{num_ocr}/blocks",
                         headers=h, params={"pagina": 2}).json()["items"]
        assert p2[0]["contenido"] == nuevo_p2

        # Búsqueda FTS sobre los bloques de la versión vigente.
        lista = cliente.get("/api/v1/documents", headers=h, params={"q": "palabraunica"}).json()
        fila = next(d for d in lista["items"] if d["id"] == doc_id)
        assert "palabraunica" in (fila["fragmento"] or "")
        vieja = cliente.get("/api/v1/documents", headers=h, params={"q": "empadronamiento"}).json()
        assert all(d["id"] != doc_id for d in vieja["items"])

        # Anonimizar comparte el mismo mapa de bloques (sin copiar texto ni geometría).
        an = cliente.post(f"/api/v1/documents/{doc_id}/anonymize", headers=h,
                          json={"modo": "seudonimo"})
        assert an.status_code == 201, an.text
        with psycopg.connect(settings.database_url) as c:
            v_anon, num_anon = c.execute(
                "SELECT id, numero_version FROM versiones_documento WHERE documento_id = %s "
                "AND tipo_version = 'anonimizado_ia'", (doc_id,)).fetchone()
            assert _mapa(c, v_anon) == mapa_ocr
            assert c.execute("SELECT count(*) FROM bloques_layout WHERE documento_id = %s",
                             (doc_id,)).fetchone()[0] == 3
            cat_id = c.execute("SELECT id FROM categorias_sensibles WHERE codigo = 'DNI_NIE' "
                               "LIMIT 1").fetchone()[0]
            auto = c.execute("SELECT bloque_id FROM anotaciones_entidad WHERE version_id = %s "
                             "LIMIT 1", (v_anon,)).fetchone()[0]
            assert auto == bloque_p1

        # Abrir revisión para poder añadir una anotación manual en la página 2.
        rev = cliente.post(f"/api/v1/documents/{doc_id}/reviews", headers=h).json()
        tomada = cliente.post(f"/api/v1/reviews/{rev['id']}/claim", headers=h).json()
        manual = cliente.post(f"/api/v1/documents/{doc_id}/annotations", headers=h, json={
            "bloque_id": str(bloque_p2_nuevo), "categoria_id": str(cat_id),
            "inicio_offset": 0, "fin_offset": 5, "accion_aplicada": "censurar"})
        assert manual.status_code == 201, manual.text
        notas = cliente.get(f"/api/v1/documents/{doc_id}/annotations", headers=h).json()["items"]
        manual_id = manual.json()["id"]
        assert any(n["id"] == manual_id and n["pagina_numero"] == 2 for n in notas)

        # Copy-on-write del query sobre la versión anonimizada: nuevo bloque, mapa de v_anon
        # reapuntado y la anotación hereda el bloque por ON UPDATE CASCADE; v_ocr no cambia.
        with psycopg.connect(settings.database_url) as c:
            with c.transaction():
                nuevo_id = c.execute(SQL["bloque_derivar"], {
                    "id": bloque_p2_nuevo, "version_id": v_anon,
                    "contenido": nuevo_p2, "semaforo": "verde"}).fetchone()[0]
            assert nuevo_id != bloque_p2_nuevo
            assert _mapa(c, v_anon) == {1: bloque_p1, 2: nuevo_id}
            assert _mapa(c, v_ocr) == {1: bloque_p1, 2: bloque_p2_nuevo}
            assert c.execute("SELECT bloque_id FROM anotaciones_entidad WHERE id = %s",
                             (manual_id,)).fetchone()[0] == nuevo_id
            assert c.execute("SELECT contenido FROM bloques_layout WHERE id = %s",
                             (bloque_p2_nuevo,)).fetchone()[0] == nuevo_p2
            assert c.execute("SELECT count(*) FROM bloques_layout WHERE documento_id = %s",
                             (doc_id,)).fetchone()[0] == 4

        # Aprobar la revisión crea final_aprobado sin bloques ni texto: se deriva de v_anon.
        for n in notas:
            assert cliente.patch(f"/api/v1/annotations/{n['id']}", headers=h,
                                 json={"decision_revisor": "confirmado"}).status_code == 200
        cierre = cliente.patch(f"/api/v1/reviews/{rev['id']}",
                               headers={**h, "If-Match": tomada["actualizado_en"]},
                               json={"estado": "aprobado"})
        assert cierre.status_code == 200, cierre.text
        with psycopg.connect(settings.database_url) as c:
            final = c.execute("SELECT id, metadatos_proceso ->> 'version_revisada_id' "
                              "FROM versiones_documento WHERE documento_id = %s "
                              "AND tipo_version = 'final_aprobado'", (doc_id,)).fetchone()
            assert final and final[1] == str(v_anon)
            assert c.execute("SELECT count(*) FROM version_bloques WHERE version_id = %s",
                             (final[0],)).fetchone()[0] == 0
            columnas = {f[0] for f in c.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'versiones_documento'").fetchall()}
            assert "contenido_texto" not in columnas and "contenido_html" not in columnas
            estado = c.execute("SELECT tipo_version FROM versiones_documento "
                               "WHERE documento_id = %s AND es_actual", (doc_id,)).fetchone()[0]
            assert estado == "final_aprobado"

        ver_anon = cliente.get(f"/api/v1/documents/{doc_id}/versions/{num_anon}", headers=h).json()
        ver_final = cliente.get(f"/api/v1/documents/{doc_id}/versions/{num_anon + 1}",
                                headers=h).json()
        assert ver_final["contenido_texto"] == ver_anon["contenido_texto"]
        assert ver_final["contenido_html"] is None
        # La búsqueda de la vigente (final_aprobado) resuelve version_revisada_id.
        lista_final = cliente.get("/api/v1/documents", headers=h, params={"q": "palabraunica"}).json()
        assert any(d["id"] == doc_id for d in lista_final["items"])
        vieja_final = cliente.get("/api/v1/documents", headers=h,
                                  params={"q": "empadronamiento"}).json()
        assert all(d["id"] != doc_id for d in vieja_final["items"])

        # La vista v_documento_actual deriva el texto de la revisada.
        with psycopg.connect(settings.database_url) as c:
            assert c.execute("SELECT contenido_texto FROM v_documento_actual WHERE documento_id = %s",
                             (doc_id,)).fetchone()[0] == ver_anon["contenido_texto"]

        # Borrado físico del documento (purga): bloques y mapa caen por cascada.
        with psycopg.connect(settings.database_url) as c:
            c.execute("DELETE FROM documentos WHERE id = %s", (doc_id,))
            assert c.execute("SELECT count(*) FROM bloques_layout WHERE documento_id = %s",
                             (doc_id,)).fetchone()[0] == 0
            assert c.execute("SELECT count(*) FROM version_bloques WHERE documento_id = %s",
                             (doc_id,)).fetchone()[0] == 0
