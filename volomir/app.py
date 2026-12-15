"""Explorador de miniaturas.  uv run streamlit run volomir/app.py"""
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

import streamlit as st
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from volomir import labels_es as es  # noqa: E402
from volomir import store  # noqa: E402
from volomir.config import DATA_DIR, ROOT, THUMBS_DIR  # noqa: E402
from volomir.taxonomy import CATEGORIES, SINGLE_VALUE, TAXONOMY  # noqa: E402

PER_PAGE = 48
COLS = 4
PREVIEW = ["model_type", "race_species", "setting"]
TEXT_FILTERS = {"painter": "Artista", "brand": "Marca"}

st.set_page_config(page_title="Explorador de miniaturas", layout="wide")


@st.cache_data(ttl=30)
def load_rows() -> list[dict]:
    with store.db() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM images ORDER BY path DESC")]
    for r in rows:
        r["tags"] = json.loads(r["tags"]) if r["tags"] else {}
    return rows


def thumb(key: str) -> str | None:
    src = DATA_DIR / key
    dst = (THUMBS_DIR / key).with_suffix(".jpg")
    if not src.exists():
        return None
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            im = Image.open(src).convert("RGB")
            im.thumbnail((400, 400))
            im.save(dst, "JPEG", quality=80)
        except OSError:
            return str(src)
    return str(dst)


def clear_filters():
    for k in list(st.session_state):
        if k.startswith("f_"):
            st.session_state[k] = "" if k == "f_text" else []
    st.session_state.page = 1


def reset_page():
    st.session_state.page = 1


def counted(counts: Counter, fmt=lambda v: v):
    """format_func that shows 'label (n)'."""
    return lambda v: f"{fmt(v)} ({counts.get(v, 0)})"


@st.dialog("Detalle y etiquetas", width="large")
def details(row: dict):
    c1, c2 = st.columns([2, 1])
    with c1:
        st.image(str(DATA_DIR / row["path"]))
        st.caption(f"{row['title'] or ''} · modelo IA: {row['model'] or '—'} · "
                   f"prompt: {row['prompt_version'] or '—'} · estado: {es.STATUS_ES.get(row['status'], row['status'])}")
        if row["external_link"]:
            st.link_button("🌐 Ver publicación original", row["external_link"], width="stretch")
        if row["source_text"]:
            with st.expander("Texto del artículo"):
                st.write(row["source_text"])
    with c2:
        labels = {"subject": "Tema", "painter": "Artista", "brand": "Marca"}
        new = {f: st.text_input(lbl, row["tags"].get(f, ""), key=f"t_{row['path']}_{f}")
               for f, lbl in labels.items()}
        for cat in CATEGORIES:
            cur = [v for v in row["tags"].get(cat, []) if v in TAXONOMY[cat]]
            new[cat] = st.multiselect(es.cat(cat), TAXONOMY[cat], default=cur, format_func=es.val,
                                      max_selections=1 if cat in SINGLE_VALUE else None,
                                      placeholder="Elige una opción", key=f"e_{row['path']}_{cat}")
        new["description"] = st.text_area("Descripción", row["description"] or "", height=120)
        b1, b2 = st.columns(2)
        if b1.button("💾 Guardar", type="primary", width="stretch"):
            with store.db() as con:
                store.save_tags(con, row["path"], new, model=row["model"] or "manual", status="edited")
            load_rows.clear()
            st.rerun()
        if b2.button("🤖 Reetiquetar con IA", width="stretch"):
            with st.spinner("Consultando a OpenCode Go..."):
                res = subprocess.run([sys.executable, "-m", "volomir.tagger", "--path", row["path"]],
                                     cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
            if res.returncode:
                st.error(res.stderr[-800:])
            else:
                load_rows.clear()
                st.rerun()


def main():
    st.title("🎨 Explorador de miniaturas")
    rows = load_rows()
    if not rows:
        st.error("No hay datos. Ejecuta scripts/migrate_json.py o el scraper.")
        return
    st.session_state.setdefault("page", 1)

    # Option counts over the whole collection
    tag_counts = {c: Counter(v for r in rows for v in r["tags"].get(c, [])) for c in CATEGORIES}
    text_counts = {f: Counter(r["tags"].get(f) for r in rows if r["tags"].get(f)) for f in TEXT_FILTERS}
    status_counts = Counter(r["status"] for r in rows)
    model_counts = Counter(r["model"] or "sin etiquetar" for r in rows)
    prompt_counts = Counter(r["prompt_version"] or "v1 (antiguo)" for r in rows)

    with st.sidebar:
        c1, c2 = st.columns(2)
        c1.button("🧹 Limpiar filtros", on_click=clear_filters, width="stretch")
        if c2.button("🔄 Recargar", width="stretch", help="Lee los datos nuevos que vaya guardando el etiquetador"):
            load_rows.clear()
            st.rerun()
        ms = dict(on_change=reset_page, placeholder="Todas")
        text = st.text_input("Buscar (título, descripción, tema, artista, marca)", key="f_text",
                             on_change=reset_page).lower().strip()

        st.subheader("Fecha")
        years = st.multiselect("Año", sorted({r["year"] for r in rows}, reverse=True), key="f_year", **ms)
        weeks = st.multiselect("Semana", sorted({r["week"] for r in rows}), format_func=es.week,
                               key="f_week", **ms)

        st.subheader("Etiquetas")
        sel = {}
        for c in CATEGORIES:
            opts = sorted(TAXONOMY[c], key=lambda v: -tag_counts[c][v])
            sel[c] = st.multiselect(es.cat(c), opts, format_func=counted(tag_counts[c], es.val),
                                    key=f"f_{c}", **ms)

        st.subheader("Autoría")
        text_sel = {f: st.multiselect(lbl, [v for v, _ in text_counts[f].most_common()],
                                      format_func=counted(text_counts[f]), key=f"f_{f}", **ms)
                    for f, lbl in TEXT_FILTERS.items()}

        st.subheader("Etiquetado")
        status = st.multiselect("Estado", list(status_counts),
                                format_func=counted(status_counts, lambda s: es.STATUS_ES.get(s, s)),
                                key="f_status", **ms)
        models = st.multiselect("Modelo IA", list(model_counts), format_func=counted(model_counts),
                                key="f_model", **ms)
        prompts = st.multiselect("Versión del prompt", list(prompt_counts), format_func=counted(prompt_counts),
                                 key="f_prompt", **ms)
        match_all = st.toggle("Exigir todas las etiquetas elegidas dentro de cada categoría", key="opt_match_all")

    def ok(r):
        if years and r["year"] not in years or weeks and r["week"] not in weeks:
            return False
        if status and r["status"] not in status:
            return False
        if models and (r["model"] or "sin etiquetar") not in models:
            return False
        if prompts and (r["prompt_version"] or "v1 (antiguo)") not in prompts:
            return False
        if any(v and r["tags"].get(f) not in v for f, v in text_sel.items()):
            return False
        if text and text not in " ".join([r["title"] or "", r["description"] or "", r["source_text"] or "",
                                          *(r["tags"].get(f, "") for f in ("subject", "painter", "brand"))]).lower():
            return False
        for c, v in sel.items():
            have = set(r["tags"].get(c, []))
            if v and not (set(v) <= have if match_all else set(v) & have):
                return False
        return True

    hits = [r for r in rows if ok(r)]
    pages = max(1, math.ceil(len(hits) / PER_PAGE))
    st.session_state.page = min(st.session_state.page, pages)

    tagged = sum(r["status"] in ("tagged", "edited") for r in rows)
    st.caption(f"{len(rows)} imágenes en total · {tagged} etiquetadas · {status_counts.get('pending', 0)} pendientes")

    nav = st.columns([1, 3, 1])
    if nav[0].button("⬅️ Anterior", disabled=st.session_state.page <= 1):
        st.session_state.page -= 1
        st.rerun()
    nav[1].markdown(f"**{len(hits)}** resultados · página **{st.session_state.page}/{pages}**")
    if nav[2].button("Siguiente ➡️", disabled=st.session_state.page >= pages):
        st.session_state.page += 1
        st.rerun()

    start = (st.session_state.page - 1) * PER_PAGE
    page_rows = hits[start:start + PER_PAGE]
    for i in range(0, len(page_rows), COLS):
        for col, r in zip(st.columns(COLS), page_rows[i:i + COLS]):
            with col:
                t = thumb(r["path"])
                if t:
                    st.image(t, width="stretch")
                else:
                    st.warning("Imagen no encontrada")
                pills = [es.val(v) for c in PREVIEW for v in r["tags"].get(c, [])][:5]
                who = r["tags"].get("painter")
                st.caption(f"📅 {r['year']} · {es.week(r['week'])}" + (f" · 🎨 {who}" if who else "")
                           + "  \n" + " · ".join(pills))
                if st.button("🔍 Ver detalle", key=f"d_{r['path']}", width="stretch"):
                    details(r)


main()
