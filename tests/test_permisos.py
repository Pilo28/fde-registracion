import json

import pytest

import motor
import rag
from motor import Entrada

RESTRINGIDO = "criterios_internos"
CONSULTA = "criterio interno CI-01 sobre embargos en moneda extranjera"


@pytest.fixture(scope="module")
def coleccion(tmp_path_factory):
    return rag.ingestar(ruta_db=tmp_path_factory.mktemp("db"))


@pytest.fixture
def prompts(monkeypatch):
    enviados = []

    def modelo_falso(mensaje, sistema):
        enviados.append(mensaje)
        salida = {"categoria": "C", "acto": "Embargo", "requisitos": [], "requiere_humano": True, "confianza": 0.2}
        return json.dumps(salida), 0, 0

    monkeypatch.setattr(motor, "llamar_modelo", modelo_falso)
    return enviados


def lineas_restringidas():
    texto = (rag.CARPETA_DOCS / "criterios_internos.md").read_text(encoding="utf-8")
    return [l.strip() for l in texto.splitlines() if len(l.strip()) > 40 and not l.startswith("#")]


def test_inscriptor_no_recibe_documento_restringido_ni_en_resultados_ni_en_prompt(coleccion, prompts):
    resultados = rag.buscar(CONSULTA, "inscriptor@rpba", 10, coleccion)
    assert resultados
    assert all(f["documento"] != RESTRINGIDO for f in resultados)

    respuesta = rag.responder(Entrada(consulta=CONSULTA), "inscriptor@rpba", 10, coleccion)
    assert all(f["documento"] != RESTRINGIDO for f in respuesta["fuentes"])
    assert prompts
    assert all(linea not in prompts[0] for linea in lineas_restringidas())


def test_inscriptor_recibe_el_manual(coleccion):
    resultados = rag.buscar("requisitos de la compraventa", "inscriptor@rpba", 5, coleccion)
    assert resultados
    assert all(f["documento"] != RESTRINGIDO for f in resultados)


def test_referente_recibe_documento_restringido(coleccion, prompts):
    resultados = rag.buscar(CONSULTA, "referente@rpba", 10, coleccion)
    assert any(f["documento"] == RESTRINGIDO for f in resultados)

    rag.responder(Entrada(consulta=CONSULTA), "referente@rpba", 10, coleccion)
    assert any(linea in prompts[0] for linea in lineas_restringidas())


def test_usuario_sin_rol_no_recibe_nada(coleccion, prompts):
    assert rag.buscar(CONSULTA, "desconocido@rpba", 10, coleccion) == []
    respuesta = rag.responder(Entrada(consulta=CONSULTA), "desconocido@rpba", 10, coleccion)
    assert respuesta["salida"]["requiere_humano"] is True
    assert respuesta["fuentes"] == []
    assert prompts == []
