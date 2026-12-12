# Modos de distribución y generación

Todas las modalidades usan el mismo `SKILL.md`, las mismas referencias de arquitectura y el
mismo validador. La diferencia es dónde vive la skill y si el proyecto se adapta mediante
Codex o se produce como un baseline determinista.

| Modalidad | Elegir cuando | Instalación o comando | Resultado |
| --- | --- | --- | --- |
| Skill personal | Una persona genera proyectos en distintos repositorios | `$skill-installer` desde la carpeta publicada en `main` | Generación adaptativa |
| Skill de repositorio | Un equipo versiona el generador junto a su código | `.agents/skills/create-mlops-project/` | Generación adaptativa compartida |
| Plugin | Se distribuye la capacidad completa como unidad instalable | raíz con `.codex-plugin/plugin.json` | Skill y metadatos versionados |
| CLI | CI, scripts o bootstrap repetible sin conversación | `create-mlops-project DESTINO --name NOMBRE` | Baseline determinista |
| Agensi | Se vende o comparte en el marketplace de skills de Agensi | `uv run python tools/build_agensi_package.py` | Skill pack ZIP con tres skills |

## Skill personal

Solicita a Codex:

```text
Usa $skill-installer para instalar create-mlops-project desde
https://github.com/cristopheranbus/mlops_project/tree/main/skills/create-mlops-project
```

Después invoca `$create-mlops-project` desde cualquier workspace. Si no aparece tras la
instalación, inicia una sesión nueva.

## Skill versionada en el repositorio

Codex descubre skills bajo `.agents/skills`. Para generar y conservar una copia de esta skill:

```powershell
create-mlops-project C:\proyectos\risk_model `
  --name risk-model `
  --profile python-ml `
  --embed-skill
```

No crees primero `.agents/skills` en el destino: dejaría de estar vacío. Genera con
`--embed-skill` o incorpora la carpeta después con autorización explícita.

## Plugin

El manifiesto `.codex-plugin/plugin.json` distribuye la carpeta `skills/`. Antes de publicar
una versión, mantén alineadas las versiones del manifiesto y `pyproject.toml`, ejecuta la suite
completa y actualiza el changelog.

## CLI determinista

Instala desde un checkout confiable:

```powershell
uv tool install .
create-mlops-project C:\proyectos\forecasting `
  --name demand-forecasting `
  --package demand_forecasting `
  --profile mlflow-local
```

El comando ejecuta `uv lock` por defecto. `--skip-lock` permite crear archivos sin acceso al
índice, pero exige ejecutar `uv lock` antes de `uv sync --locked`. El CLI rechaza destinos no
vacíos y nunca inicializa Git, publica repositorios, cambia controles hospedados ni usa
credenciales.

El baseline contiene la estructura, configuración, pruebas y workflows comunes. No conoce el
contrato de negocio. Para implementar una fuente de datos, target, métrica, umbral, modelo o
serving concretos, invoca la skill de forma adaptativa sobre un destino vacío.

## Skill pack para Agensi

Agensi publica skills en formato `SKILL.md` empaquetadas en un ZIP. Con dos o más
`SKILL.md` el ZIP se lista como *skill pack*. El constructor genera el pack desde las mismas
referencias y scripts de esta skill, así que no hay una segunda copia que mantener:

```text
uv run python tools/build_agensi_package.py
```

El resultado queda en `dist/agensi/`: la carpeta `create-mlops-project-pack/` y el ZIP
`create-mlops-project-agensi-<versión>.zip` listo para subir. El pack contiene:

| Skill | Uso |
| --- | --- |
| `create-mlops-project` | Generación adaptativa para un contrato de dominio |
| `scaffold-mlops-baseline` | Baseline determinista con `scaffold_project.py` |
| `validate-mlops-project` | Auditoría de solo lectura con los tres scripts del validador |

Reglas de Agensi que el constructor aplica y verifica:

- cada script corre solo desde un archivo temporal: el scaffolder recibe los selectores de
  Ruff incrustados y ambos scripts declaran sus dependencias con metadatos PEP 723 para
  `uv run --script`;
- Agensi sugiere menos de 20 KB de lógica por script, así que el validador se divide en
  `validate_project_quality.py`, `validate_project_code.py` y `validate_project_platform.py`.
  Cada uno incluye sólo las funciones y constantes que usa, y juntos reportan exactamente los
  mismos issues que `validate_project.py` (lo verifica `tests/test_agensi_package.py`);
- `--embed-skill` no está disponible fuera de una instalación de la skill y falla antes de
  escribir archivos;
- `distribution.md` no se incluye, porque enlaza a la copia pública del repositorio y Agensi
  no permite enviar compradores a otra versión;
- sin ejecutables, sin `os.system`, `shell=True` ni frases de inyección de prompt;
- `name` en minúsculas con guiones e igual al nombre de la carpeta.

El texto del listado (nombre, resumen, descripción, categorías) está en
[`agensi/LISTING.md`](../agensi/LISTING.md). Crear la cuenta, aceptar los términos,
configurar pagos y publicar se hacen en Agensi por el mantenedor.

## Verificación común

Después de cualquier modalidad:

```powershell
uv run python RUTA_A_LA_SKILL\scripts\validate_project.py C:\ruta\proyecto --profile auto
cd C:\ruta\proyecto
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
uv build
```

La creación del remoto y la configuración del flujo `feature → dev → main` son pasos
posteriores que requieren autorización separada.
