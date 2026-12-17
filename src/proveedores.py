import os


class ErrorLimite(Exception):
    pass


class ErrorConexion(Exception):
    pass


class ErrorAPI(Exception):
    def __init__(self, status):
        super().__init__(str(status))
        self.status = status


class ErrorConfiguracion(Exception):
    pass


def _anthropic(sistema: str, mensaje: str, modelo: str) -> tuple[str, int, int]:
    import anthropic

    try:
        cliente = anthropic.Anthropic()
        respuesta = cliente.messages.create(
            model=modelo,
            max_tokens=1024,
            system=sistema,
            messages=[{"role": "user", "content": mensaje}],
        )
    except anthropic.RateLimitError as e:
        raise ErrorLimite() from e
    except anthropic.APIConnectionError as e:
        raise ErrorConexion() from e
    except anthropic.APIStatusError as e:
        raise ErrorAPI(e.status_code) from e
    except anthropic.AnthropicError as e:
        raise ErrorConfiguracion(str(e)) from e

    texto = "".join(b.text for b in respuesta.content if b.type == "text")
    return texto, respuesta.usage.input_tokens, respuesta.usage.output_tokens


def _gemini(sistema: str, mensaje: str, modelo: str) -> tuple[str, int, int]:
    import openai

    try:
        cliente = openai.OpenAI(
            api_key=os.getenv("GEMINI_API_KEY"),
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )
        respuesta = cliente.chat.completions.create(
            model=modelo,
            messages=[
                {"role": "system", "content": sistema},
                {"role": "user", "content": mensaje},
            ],
        )
    except openai.RateLimitError as e:
        raise ErrorLimite() from e
    except openai.APIConnectionError as e:
        raise ErrorConexion() from e
    except openai.APIStatusError as e:
        raise ErrorAPI(e.status_code) from e
    except openai.OpenAIError as e:
        raise ErrorConfiguracion(str(e)) from e

    texto = respuesta.choices[0].message.content or ""
    return texto, respuesta.usage.prompt_tokens, respuesta.usage.completion_tokens


PROVEEDORES = {"anthropic": _anthropic, "gemini": _gemini}


def llamar(proveedor: str, sistema: str, mensaje: str, modelo: str) -> tuple[str, int, int]:
    if proveedor not in PROVEEDORES:
        raise ErrorConfiguracion(f"proveedor desconocido: {proveedor}")
    return PROVEEDORES[proveedor](sistema, mensaje, modelo)
