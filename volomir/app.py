"""Miniature Tag Explorer.  uv run streamlit run volomir/app.py"""
import json
import math
import subprocess
import sys
from pathlib import Path

import streamlit as st
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from volomir import store  # noqa: E402
from volomir.config import DATA_DIR, ROOT, THUMBS_DIR  # noqa: E402
from volomir.taxonomy import CATEGORIES, SINGLE_VALUE, TAXONOMY  # noqa: E402

PER_PAGE = 48
COLS = 4
PREVIEW = ["model_type", "race_species", "setting"]

st.set_page_config(page_title="Miniature Tag Explorer", layout="wide")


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


@st.dialog("Detalle y tags", width="large")
def details(row: dict):
    c1, c2 = st.columns([2, 1])
    with c1:
        st.image(str(DATA_DIR / row["path"]))
        st.caption(f"{row['title'] or ''} · modelo: {row['model'] or '—'} · estado: {row['status']}")
        if row["external_link"]:
            st.link_button("🌐 Ver original", row["external_link"], width="stretch")
        if row["source_text"]:
            with st.expander("Texto del artículo"):
                st.write(row["source_text"])
    with c2:
        new = {f: st.text_input(f.title(), row["tags"].get(f, ""), key=f"t_{row['path']}_{f}")
               for f in ("subject", "painter", "brand")}
        for cat in CATEGORIES:
            cur = [v for v in row["tags"].get(cat, []) if v in TAXONOMY[cat]]
            new[cat] = st.multiselect(cat.replace("_", " ").title(), TAXONOMY[cat], default=cur,
                                      max_selections=1 if cat in SINGLE_VALUE else None,
                                      key=f"e_{row['path']}_{cat}")
        new["description"] = st.text_area("Descripción", row["description"] or "", height=120)
        b1, b2 = st.columns(2)
        if b1.button("💾 Guardar", type="primary", width="stretch"):
            with store.db() as con:
                store.save_tags(con, row["path"], new, model=row["model"] or "manual", status="edited")
            load_rows.clear()
            st.rerun()
        if b2.button("🤖 Re-tag IA", width="stretch"):
            with st.spinner("Llamando a OpenCode Go..."):
                res = subprocess.run([sys.executable, "-m", "volomir.tagger", "--path", row["path"]],
                                     cwd=ROOT, capture_output=True, text=True)
            if res.returncode:
                st.error(res.stderr[-800:])
            else:
                load_rows.clear()
                st.rerun()


def main():
    st.title("🎨 Miniature Tag Explorer")
    rows = load_rows()
    if not rows:
        st.error("No hay datos. Ejecuta scripts/migrate_json.py o el scraper.")
        return
    st.session_state.setdefault("page", 1)

    with st.sidebar:
        st.button("Limpiar filtros", on_click=clear_filters, width="stretch")
        text = st.text_input("Buscar (título, descripción, pintor, marca)", key="f_text").lower().strip()
        years = st.multiselect("Año", sorted({r["year"] for r in rows}, reverse=True), key="f_year")
        weeks = st.multiselect("Semana", sorted({r["week"] for r in rows}), key="f_week")
        status = st.multiselect("Estado", sorted({r["status"] for r in rows}), key="f_status")
        sel = {c: st.multiselect(c.replace("_", " ").title(), TAXONOMY[c], key=f"f_{c}") for c in CATEGORIES}

    def ok(r):
        if years and r["year"] not in years or weeks and r["week"] not in weeks:
            return False
        if status and r["status"] not in status:
            return False
        if text and text not in " ".join([r["title"] or "", r["description"] or "", r["source_text"] or "",
                                *(r["tags"].get(f, "") for f in ("subject", "painter", "brand"))]).lower():
            return False
        return all(not v or set(v) & set(r["tags"].get(c, [])) for c, v in sel.items())

    hits = [r for r in rows if ok(r)]
    pages = max(1, math.ceil(len(hits) / PER_PAGE))
    st.session_state.page = min(st.session_state.page, pages)

    nav = st.columns([1, 3, 1])
    if nav[0].button("⬅️ Anterior", disabled=st.session_state.page <= 1):
        st.session_state.page -= 1; st.rerun()
    nav[1].markdown(f"**{len(hits)}** resultados · página **{st.session_state.page}/{pages}**")
    if nav[2].button("Siguiente ➡️", disabled=st.session_state.page >= pages):
        st.session_state.page += 1; st.rerun()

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
                pills = [v for c in PREVIEW for v in r["tags"].get(c, [])][:5]
                st.caption(f"📅 {r['year']} · {r['week']}  \n" + " · ".join(pills))
                if st.button("🔍 Detalle", key=f"d_{r['path']}", width="stretch"):
                    details(r)


main()
