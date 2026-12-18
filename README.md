# fde-registracion

Motor LLM que responde consultas de inscriptores del Registro de la Propiedad Inmueble de la Provincia de Buenos Aires: identifica el acto, lista los requisitos a controlar y propone el modelo de asiento. La respuesta se valida con Pydantic y se informan tokens, costo y latencia de cada llamada.

## Requisitos

- Python 3.10 o superior
- Una API key de Gemini (Google AI Studio, nivel gratuito) o de Anthropic

## Cómo correrlo

En Windows:

```bash
git clone <url-del-repo>
cd fde-registracion
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

En Linux o Mac:

```bash
git clone <url-del-repo>
cd fde-registracion
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Completar `.env`. El motor funciona con dos proveedores y se elige con `PROVEEDOR`:

| Variable | Gemini | Anthropic |
| --- | --- | --- |
| `PROVEEDOR` | `gemini` | `anthropic` |
| `MODELO` | nombre del modelo en Google AI Studio | `claude-haiku-5-5` |
| Clave | `GEMINI_API_KEY` | `ANTHROPIC_API_KEY` |
| `PRECIO_ENTRADA` / `PRECIO_SALIDA` | USD por millón de tokens, según la página de precios del modelo | `0.10` / `0.50` |

Después ejecutar:

```bash
python src/motor.py
python src/medir.py
```

`motor.py` ejecuta una consulta de ejemplo y `medir.py` corre las 5 consultas de medición con sus promedios.

## RAG con permisos

Copiar el Manual de Registración en PDF a `docs/`. Los permisos de cada documento se definen en `docs/permisos.json`. Los usuarios de prueba son `inscriptor@rpba` y `referente@rpba`.

```bash
python src/ingestar.py
pytest
python src/comparar.py
python src/medir_rag.py
python src/consultar.py
```

`ingestar.py` procesa los documentos de `docs/` y los guarda en ChromaDB. `pytest` corre los tests de permisos por rol. `comparar.py` compara la búsqueda híbrida con la solo vectorial. `medir_rag.py` mide el top-k con dos configuraciones de fragmentado usando `preguntas_prueba.json`. `consultar.py` responde dos consultas con sus fuentes: una con evidencia en el Manual y otra sin evidencia.

## Estructura

```
src/
  motor.py        contrato de datos (Entrada y Salida), medición, reintento y manejo de errores
  proveedores.py  llamada a Gemini o Anthropic con una misma interfaz
  prompt.py       plantillas del prompt
  medir.py        ejecuta 5 consultas y calcula promedios
  rag.py          ingesta, búsqueda híbrida con filtro por rol y respuesta con fuentes
  ingestar.py     comando de ingesta
  comparar.py     búsqueda híbrida contra solo vectorial
  medir_rag.py    medición top-k con dos configuraciones de fragmentado
  consultar.py    respuestas con fuentes usando el RAG
tests/
  test_permisos.py  tests de permisos por rol
docs/
  permisos.json          roles que pueden leer cada documento
  criterios_internos.md  documento restringido al referente
preguntas_prueba.json    10 preguntas de prueba con su documento
```
