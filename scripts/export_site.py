"""Sync local SQLite <-> published site data (docs/data/).

1. Pull: edits approved on the web (status 'edited' in docs/data/miniatures.json, applied by the
   GitHub Action) are written back into the local DB if they are newer than the local row.
2. Push: the DB is exported to docs/data/miniatures.json (image links only, never image files)
   plus docs/data/taxonomy.json (categories, values and Spanish labels for the site).

uv run python scripts/export_site.py [--repo owner/name]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from volomir import labels_es as es  # noqa: E402
from volomir import store  # noqa: E402
from volomir.config import ROOT  # noqa: E402
from volomir.taxonomy import CATEGORIES, PROMPT_VERSION, SINGLE_VALUE, TAXONOMY, validate_tags  # noqa: E402

OUT = ROOT / "docs" / "data"
TEXT = ("subject", "painter", "brand")


def https(url: str | None) -> str:
    return (url or "").replace("http://", "https://", 1)


def detect_repo() -> str:
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout.strip()
    except subprocess.CalledProcessError:
        return ""
    url = url.removesuffix(".git")
    return url.split("github.com")[-1].lstrip(":/") if "github.com" in url else ""


def pull_web_edits(con, published: dict) -> int:
    n = 0
    for item in published.get("items", []):
        if item.get("status") != "edited" or not item.get("edited_at"):
            continue
        row = con.execute("SELECT tagged_at, status FROM images WHERE path=?", (item["id"],)).fetchone()
        if not row or (row["status"] == "edited" and (row["tagged_at"] or "") >= item["edited_at"]):
            continue
        tags = validate_tags({**item.get("tags", {}), **{f: item.get(f, "") for f in TEXT},
                              "description": item.get("description", "")})
        store.save_tags(con, item["id"], tags, model=f"web:{item.get('edited_by', '?')}", status="edited")
        con.execute("UPDATE images SET tagged_at=? WHERE path=?", (item["edited_at"], item["id"]))
        n += 1
    return n


def export(con, previous: dict) -> list[dict]:
    prev = {i["id"]: i for i in previous.get("items", [])}
    items = []
    for r in con.execute("SELECT * FROM images ORDER BY year = 'Other', path DESC"):
        tags = json.loads(r["tags"]) if r["tags"] else {}
        item = {
            "id": r["path"], "year": r["year"], "week": r["week"], "title": r["title"] or "",
            "img": https(r["image_url"]), "link": r["external_link"] or "", "article": https(r["article_url"]),
            "description": (r["description"] or "") if r["status"] != "error" else "",
            **{f: tags.get(f, "") for f in TEXT},
            "tags": {c: tags[c] for c in CATEGORIES if tags.get(c)},
            "status": r["status"] if r["status"] in ("tagged", "edited") else "pending",
            "model": r["model"] or "", "prompt": r["prompt_version"] or "",
        }
        old = prev.get(r["path"], {})
        if r["status"] == "edited":
            item["edited_at"] = r["tagged_at"]
            item["edited_by"] = old.get("edited_by") or (r["model"] or "").removeprefix("web:") or "local"
        items.append(item)
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="", help="owner/name of the GitHub repo (default: git remote origin)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    data_file = OUT / "miniatures.json"
    published = json.loads(data_file.read_text(encoding="utf-8")) if data_file.exists() else {}

    with store.db() as con:
        pulled = pull_web_edits(con, published)
        con.commit()
        items = export(con, published)

    repo = a.repo or detect_repo() or published.get("repo", "")
    data_file.write_text(json.dumps({"repo": repo, "items": items}, ensure_ascii=False, separators=(",", ":")),
                         encoding="utf-8")
    taxonomy = {
        "prompt_version": PROMPT_VERSION,
        "categories": [{"key": c, "label": es.cat(c), "single": c in SINGLE_VALUE,
                        "values": [{"key": v, "label": es.val(v)} for v in TAXONOMY[c]]} for c in CATEGORIES],
        "status": es.STATUS_ES,
    }
    (OUT / "taxonomy.json").write_text(json.dumps(taxonomy, ensure_ascii=False, indent=1), encoding="utf-8")
    tagged = sum(i["status"] != "pending" for i in items)
    print(f"Correcciones web traídas a la BD: {pulled}")
    print(f"Exportadas {len(items)} miniaturas ({tagged} etiquetadas) a {data_file.relative_to(ROOT)}"
          f" · repo: {repo or '(sin configurar, usa --repo owner/nombre)'}")


if __name__ == "__main__":
    main()
