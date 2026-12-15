"""Apply a tag correction submitted as a GitHub issue to docs/data/miniatures.json.

Run by .github/workflows/apply-edit.yml. Inputs come from environment variables (never from
shell interpolation): ISSUE_AUTHOR, ISSUE_BODY. Writes a Markdown reply to $REPLY_FILE and
exits 0 = applied, 2 = rejected (not allowed / invalid), 1 = unexpected error.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from volomir.taxonomy import CATEGORIES, validate_tags  # noqa: E402  (stdlib-only module)

DATA = ROOT / "docs" / "data" / "miniatures.json"
EDITORS = ROOT / ".github" / "editors.txt"
TEXT = ("subject", "painter", "brand")


def editors() -> set[str]:
    if not EDITORS.exists():
        return set()
    return {ln.split("#")[0].strip().lower() for ln in EDITORS.read_text(encoding="utf-8").splitlines()} - {""}


def reply(msg: str, code: int):
    Path(os.environ.get("REPLY_FILE", "reply.md")).write_text(msg, encoding="utf-8")
    print(msg)
    sys.exit(code)


def main():
    author = os.environ.get("ISSUE_AUTHOR", "").strip()
    body = os.environ.get("ISSUE_BODY", "")
    if author.lower() not in editors():
        reply(f"⛔ @{author} no está en la lista de editores (`.github/editors.txt`). "
              "No se ha aplicado ningún cambio.", 2)

    m = re.search(r"```json\s*(\{.*?\})\s*```", body, re.S)
    if not m:
        reply("⚠️ No encuentro el bloque ```json``` con la corrección. No se ha aplicado nada.", 2)
    try:
        edit = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        reply(f"⚠️ El JSON no es válido ({e}). No se ha aplicado nada.", 2)

    data = json.loads(DATA.read_text(encoding="utf-8"))
    item = next((i for i in data["items"] if i["id"] == edit.get("id")), None)
    if not item:
        reply(f"⚠️ No existe ninguna miniatura con id `{edit.get('id')}`.", 2)

    raw = {**(edit.get("tags") or {}), **{f: edit.get(f, item.get(f, "")) for f in TEXT},
           "description": edit.get("description", item.get("description", ""))}
    clean = validate_tags(raw)  # drops anything outside the taxonomy
    before = item.get("tags", {})
    item["tags"] = {c: clean[c] for c in CATEGORIES if clean[c]}
    for f in (*TEXT, "description"):
        item[f] = clean[f][:500]
    item["status"] = "edited"
    item["edited_by"] = author
    item["edited_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    changes = [f"- **{c}**: {', '.join(before.get(c, [])) or '—'} → {', '.join(item['tags'].get(c, [])) or '—'}"
               for c in CATEGORIES if set(before.get(c, [])) != set(item["tags"].get(c, []))]
    reply(f"✅ Corrección aplicada a `{item['id']}` por @{author}.\n\n" + ("\n".join(changes) or "Sin cambios en etiquetas."), 0)


if __name__ == "__main__":
    main()
