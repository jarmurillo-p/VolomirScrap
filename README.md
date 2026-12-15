# volomirScrap

Archiva las miniaturas "Imprescindibles" de volomir.com, las etiqueta con un modelo de visión (suscripción OpenCode Go) y permite explorarlas y corregirlas.

## Configuración
`.env`:
```
OPENCODE_API_KEY=...
TAG_MODEL=gemini-4-argon   # opcional; ver --list-models
```

## Flujo
```
uv run python -m volomir.scraper            # descarga incremental (--full para todo)
uv run python -m volomir.tagger --list-models
uv run python -m volomir.tagger --limit 20   # etiqueta pendientes (--retag, --dry-run, --path)
uv run streamlit run volomir/app.py
```
Datos: imágenes en `data/`, metadatos y tags en `data/tags.db` (SQLite).
La taxonomía vive en `volomir/taxonomy.py` (prompt, validación y opciones de la UI).
`scripts/migrate_json.py` importa los JSON antiguos de `archive/`.

## Taxonomía (prompt v2)
Categorías: `completion_state`, `setting`, `tone`, `race_species`, `class_role`, `model_type`, `scale`,
`surface_materials`, `equipment_loadout`, `anatomy`, `environment_basing`, `predominant_colors`,
más los campos de texto `description`, `subject`, `painter` y `brand` (sacados del título).
`scale` solo se rellena si el título o el texto la mencionan, nunca a partir de la imagen.
Cambiar la taxonomía o el prompt implica subir `PROMPT_VERSION`; `--retag` reprocesa lo que tenga otra versión.

## Próximos pasos
- **Evaluación**: script `volomir/eval.py` que compare las predicciones con las imágenes corregidas a mano
  (`status='edited'`, objetivo 40–50) y saque precisión/recall por categoría, para comparar modelos y versiones del prompt
  (p. ej. `gpt-6-luna` frente a `qwen3.8-flash`) antes de reetiquetar todo.
