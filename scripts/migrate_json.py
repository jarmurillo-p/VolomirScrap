"""Import data/ images, .txt sidecars and legacy tagging JSONs into SQLite."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from volomir import store  # noqa: E402
from volomir.config import DATA_DIR, IMAGE_EXTS, ROOT  # noqa: E402
from volomir.taxonomy import validate_tags  # noqa: E402

TAGS_FILE = ROOT / "archive" / "tagging_results_gemma.json"
LINKS_FILE = ROOT / "archive" / "tagging_results.json"


def parse_sidecar(txt: Path) -> dict:
    meta = {}
    if not txt.exists():
        return meta
    head, _, body = txt.read_text(encoding="utf-8", errors="replace").partition("\n\n")
    for line in head.splitlines():
        k, _, v = line.partition(": ")
        meta[{"Title": "title", "URL": "image_url", "External Link": "external_link"}.get(k, k)] = v.strip()
    meta["source_text"] = body.strip()
    return {k: v for k, v in meta.items() if k in {"title", "image_url", "external_link", "source_text"}}


def load(p: Path) -> dict:
    return {store.to_key(k): v for k, v in json.loads(p.read_text(encoding="utf-8")).items()} if p.exists() else {}


def main():
    tags, links = load(TAGS_FILE), load(LINKS_FILE)
    n = tagged = 0
    with store.db() as con:
        for img in DATA_DIR.rglob("*"):
            if img.suffix.lower() not in IMAGE_EXTS or ".thumbs" in img.parts:
                continue
            key = img.relative_to(DATA_DIR).as_posix()
            meta = parse_sidecar(img.with_suffix(".txt"))
            if not meta.get("external_link") and links.get(key, {}).get("external_link"):
                meta["external_link"] = links[key]["external_link"]
            store.upsert_meta(con, key, **meta)
            n += 1
            t = tags.get(key)
            if isinstance(t, dict) and "error" not in t and t.get("genre") is not None:
                row = con.execute("SELECT status FROM images WHERE path=?", (key,)).fetchone()
                if row["status"] == "pending":
                    store.save_tags(con, key, validate_tags(t), model="gemma3:4b (legacy)")
                    tagged += 1
    print(f"Images: {n} | legacy tags imported: {tagged} | missing on disk: "
          f"{len(set(tags) - {k for k in tags if (DATA_DIR / k).exists()})}")


if __name__ == "__main__":
    main()
