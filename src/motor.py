import json
import logging
import os
import time
from enum import Enum
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError, model_validator

import proveedores
from prompt import CONSULTA, CORRECCION, SISTEMA

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("motor")
for nombre in ("httpx", "httpx2", "openai", "anthropic"):
    logging.getLogger(nombre).setLevel(logging.WARNING)

PROVEEDOR = os.getenv("PROVEEDOR", "gemini")
MODELO = os.getenv("MODELO", "")
PRECIO_ENTRADA = float(os.getenv("PRECIO_ENTRADA") or 0)
PRECIO_SALIDA = float(os.getenv("PRECIO_SALIDA") or 0)


class Categoria(str, Enum):
    dominio = "D"
    fiduciario = "F"
    hipoteca = "H"
    usufructo = "U"
    propiedad_horizontal = "PH"
    medidas_cautelares = "C"
    regularizacion_dominial = "L"
    vivienda = "V"
    testimonios = "T"
    inscripciones_provisorias = "I"
    anotaciones = "A"
    fuera_de_alcance = "fuera_de_alcance"


class Entrada(BaseModel):
    consulta: str = Field(min_length=10, max_length=1000)
    codigo_acto: Optional[str] = Field(default=None, pattern=r"^\d{1,4}$")


class Salida(BaseModel):
    categoria: Categoria
    acto: str = Field(min_length=3)
    codigo_acto: Optional[str] = Field(default=None, pattern=r"^\d{1,4}$")
    requisitos: list[str]
    modelo_asiento: Optional[str] = None
    requiere_humano: bool
    confianza: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def reglas_de_negocio(self):
        if self.categoria == Categoria.fuera_de_alcance:
            return self
        if not self.requisitos and not self.requiere_humano:
            raise ValueError("sin requisitos hay que derivar a una persona")
        if self.confianza < 0.6 and not self.requiere_humano:
            raise ValueError("con confianza menor a 0.6 hay que derivar a una persona")
        return self


def limpiar(texto: str) -> str:
    texto = texto.strip()
    if texto.startswith("```"):
        texto = texto.split("\n", 1)[1].rsplit("```", 1)[0]
    return texto.strip()


def llamar_modelo(mensaje: str, sistema: str = SISTEMA) -> tuple[str, int, int]:
    texto, t_in, t_out = proveedores.llamar(PROVEEDOR, sistema, mensaje, MODELO)
    return limpiar(texto), t_in, t_out


def errores_legibles(e: ValidationError) -> list[dict]:
    return [
        {"campo": " -> ".join(map(str, err["loc"])) or "(json completo)", "problema": err["msg"]}
        for err in e.errors()
    ]


def motor(entrada: Entrada) -> dict:
    return generar(CONSULTA.format(consulta=entrada.consulta, codigo_acto=entrada.codigo_acto or "no informado"))


def generar(base: str, sistema: str = SISTEMA) -> dict:
    mensaje = base
    tokens_entrada = tokens_salida = 0
    errores: list[dict] = []
    inicio = time.perf_counter()

    def metricas() -> dict:
        costo = tokens_entrada / 1_000_000 * PRECIO_ENTRADA + tokens_salida / 1_000_000 * PRECIO_SALIDA
        return {
            "modelo": f"{PROVEEDOR}/{MODELO}",
            "tokens": {"entrada": tokens_entrada, "salida": tokens_salida},
            "costo_usd": round(costo, 6),
            "latencia_ms": round((time.perf_counter() - inicio) * 1000, 1),
        }

    for intento in (1, 2):
        try:
            texto, t_in, t_out = llamar_modelo(mensaje, sistema)
        except proveedores.ErrorLimite:
            log.error("Límite de uso de la API alcanzado")
            return {"ok": False, "error": "limite_de_uso", **metricas()}
        except proveedores.ErrorConexion:
            log.error("No se pudo conectar con la API")
            return {"ok": False, "error": "sin_conexion", **metricas()}
        except proveedores.ErrorAPI as e:
            log.error("La API respondió con error %s", e.status)
            return {"ok": False, "error": "error_api", "detalle": str(e.status), **metricas()}
        except proveedores.ErrorConfiguracion as e:
            log.error("Error de configuración: %s", e)
            return {"ok": False, "error": "configuracion", "detalle": str(e), **metricas()}

        tokens_entrada += t_in
        tokens_salida += t_out

        try:
            salida = Salida.model_validate_json(texto)
            return {"ok": True, "intentos": intento, "salida": salida.model_dump(mode="json"), **metricas()}
        except ValidationError as e:
            errores = errores_legibles(e)
            log.warning("Intento %s falló: %s", intento, errores)
            mensaje = base + CORRECCION.format(errores=json.dumps(errores, ensure_ascii=False))

    return {"ok": False, "error": "respuesta_invalida", "detalle": errores, **metricas()}


if __name__ == "__main__":
    resultado = motor(Entrada(consulta="¿Qué tengo que controlar en una compraventa?", codigo_acto="100"))
    print(json.dumps(resultado, indent=2, ensure_ascii=False))
