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
