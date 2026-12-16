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

## Web pública (GitHub Pages)
🌐 **https://jarmurillo-p.github.io/VolomirScrap/**

Web estática de solo lectura en `docs/`: filtros, búsqueda y fichas. Las imágenes **no se suben**: se enlazan
a las originales de volomir.com por HTTPS.

Publicar o actualizar los datos:
```
uv run python scripts/export_site.py     # trae a la BD las correcciones de la web y exporta docs/data/
git add docs/data && git commit -m "Actualizar datos" && git push
```
El workflow `pages.yml` publica la web en cada push a `main` que toque `docs/`.

**Correcciones**: el botón «Proponer corrección» abre un issue `[corrección] …` con un bloque JSON.
`apply-edit.yml` comprueba que el autor está en `.github/editors.txt`. Si lo está, valida los valores con la
taxonomía, actualiza `docs/data/miniatures.json`, hace commit y cierra el issue; si no, lo cierra sin cambios.
Para dar o quitar permisos basta con editar `.github/editors.txt`.

**Copias de seguridad**: cada corrección queda en el historial de git; además `backup.yml` crea cada lunes una
release `backup-AAAA-MM-DD` con un zip de `docs/data/`.

Configuración inicial en GitHub: *Settings → Pages → Source: GitHub Actions*; *Settings → Actions → General →
Workflow permissions: Read and write*; y, recomendado, proteger `main` contra force-push.

## Próximos pasos
- **Evaluación**: script `volomir/eval.py` que compare las predicciones con las imágenes corregidas a mano
  (`status='edited'`, objetivo 40–50) y saque precisión/recall por categoría, para comparar modelos y versiones del prompt
  (p. ej. `gpt-6-luna` frente a `qwen3.8-flash`) antes de reetiquetar todo.
