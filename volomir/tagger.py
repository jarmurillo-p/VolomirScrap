"""Tag miniature images with a vision model via the OpenCode Go subscription.

uv run python -m volomir.tagger --limit 20            # tag pending images
uv run python -m volomir.tagger --list-models          # show models available to the key
uv run python -m volomir.tagger --dry-run --limit 4    # print request without sending
"""
import argparse
import base64
import io
import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

import json_repair
import requests
from PIL import Image
from tqdm import tqdm

from . import config as cfg
from . import store
from .taxonomy import PROMPT_VERSION, batch_schema, prompt_block, validate_tags

SYSTEM = f"""You are an expert miniature painter and tabletop wargaming hobbyist.
For each miniature image, return tags using ONLY these allowed values (exactly as written).
Use [] when nothing clearly fits; do not pad categories with weak guesses.
{prompt_block()}

Text fields (strings, "" if unknown):
- description: one concise English sentence describing the miniature.
- subject: what/who the miniature depicts, taken from the title (e.g. "Legolas", "Nurgle Plaguebearers").
- painter: the artist credited in the title (painter and/or sculptor, usually after "por"/"by"), else "".
- brand: the manufacturer/sculpting company if named in the title or text, else "".
Title and article text are given before each image; use them for subject, painter, brand and scale,
and as a hint for the rest, but tag what the image shows.

Answer ONLY with JSON: {{"results": [{{"index": <n>, ...all fields...}}]}}, one entry per image, in order."""


class QuotaExceeded(Exception):
    pass


class GoClient:
    def __init__(self, model: str, require_key: bool = True):
        if require_key and not cfg.OPENCODE_API_KEY:
            raise SystemExit("Falta OPENCODE_API_KEY en .env")
        self.model = model
        self.s = requests.Session()
        self.s.headers.update({
            "Authorization": f"Bearer {cfg.OPENCODE_API_KEY}",
            "User-Agent": cfg.USER_AGENT,
            "x-opencode-session": str(uuid.uuid4()),
        })

    def models(self) -> list:
        r = self.s.get(cfg.OPENCODE_BASE_URL.rstrip("/") + "/models", timeout=30)
        r.raise_for_status()
        return r.json().get("data", r.json())

    def usage(self) -> dict | None:
        try:
            r = self.s.get(cfg.OPENCODE_USAGE_URL, timeout=15)
            return r.json() if r.ok else None
        except requests.RequestException:
            return None

    def chat(self, payload: dict, retries: int = 5) -> str:
        url = cfg.OPENCODE_BASE_URL.rstrip("/") + "/chat/completions"
        for attempt in range(retries):
            r = self.s.post(url, json=payload, timeout=180)
            if r.status_code == 429:
                if "limit" in r.text.lower() and attempt == retries - 1:
                    raise QuotaExceeded(r.text[:300])
                time.sleep(min(60, 2 ** attempt * 5))
                continue
            if r.status_code >= 500:
                time.sleep(2 ** attempt * 2)
                continue
            if r.status_code == 400 and "response_format" in payload:
                # strict schema unsupported -> fall back to plain JSON mode, then to no constraint
                fmt = payload["response_format"]
                payload = {**payload, "response_format": {"type": "json_object"}} \
                    if fmt.get("type") == "json_schema" else {k: v for k, v in payload.items() if k != "response_format"}
                continue
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        raise RuntimeError(f"Fallo tras {retries} intentos: {r.status_code} {r.text[:200]}")


def encode_image(key: str) -> str:
    img = Image.open(cfg.DATA_DIR / key).convert("RGB")
    img.thumbnail((cfg.MAX_IMAGE_SIDE, cfg.MAX_IMAGE_SIDE))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def build_payload(model: str, rows) -> dict:
    content = []
    for i, row in enumerate(rows):
        ctx = f"Image {i}. Title: {row['title'] or '-'}. Article text: {(row['source_text'] or '')[:400]}"
        content += [{"type": "text", "text": ctx},
                    {"type": "image_url", "image_url": {"url": encode_image(row["path"])}}]
    return {"model": model, "temperature": 0.1,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "miniature_tags", "strict": True, "schema": batch_schema()}},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]}


def parse(raw: str, n: int) -> list[dict | None]:
    data = json_repair.loads(raw)
    items = data.get("results", data) if isinstance(data, dict) else data
    if isinstance(items, dict):
        items = [items]
    out: list[dict | None] = [None] * n
    for pos, item in enumerate(items or []):
        if isinstance(item, dict):
            idx = item.get("index", pos)
            if isinstance(idx, int) and 0 <= idx < n:
                out[idx] = validate_tags(item)
    return out


def tag_batch(client: GoClient, rows, dry_run=False):
    payload = build_payload(client.model, rows)
    if dry_run:
        shown = json.dumps(payload, ensure_ascii=False)
        print(shown[:1500] + (" ...[imágenes en base64 omitidas]" if len(shown) > 1500 else ""))
        return [None] * len(rows), None
    raw = client.chat(payload)
    return parse(raw, len(rows)), raw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=cfg.TAG_MODEL)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--batch", type=int, default=cfg.IMAGES_PER_REQUEST)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--retag", action="store_true",
                    help="re-tag images tagged by another model or an older prompt version")
    ap.add_argument("--path", help="tag a single image (key relative to data/)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list-models", action="store_true")
    a = ap.parse_args()

    client = GoClient(a.model, require_key=not a.dry_run)
    if a.list_models:
        for m in client.models():
            print(m.get("id", m) if isinstance(m, dict) else m)
        return

    with store.db() as con:
        if a.path:
            q, params = "SELECT * FROM images WHERE path=?", [a.path]
        elif a.retag:
            q = ("SELECT * FROM images WHERE status!='edited' AND "
                 "(IFNULL(model,'')!=? OR IFNULL(prompt_version,'')!=?) ORDER BY path DESC")
            params = [a.model, PROMPT_VERSION]
        else:
            q, params = "SELECT * FROM images WHERE status IN ('pending','error') ORDER BY path DESC", []
        rows = con.execute(q + (f" LIMIT {a.limit}" if a.limit else ""), params).fetchall()

    batches = [rows[i:i + a.batch] for i in range(0, len(rows), a.batch)]
    print(f"{len(rows)} imágenes en {len(batches)} peticiones con {a.model}")
    if a.dry_run:
        tag_batch(client, batches[0], dry_run=True) if batches else None
        return

    ok = err = 0
    con = store.connect()
    try:
        with ThreadPoolExecutor(a.workers) as ex, tqdm(total=len(rows)) as bar:
            futs = {ex.submit(tag_batch, client, b): b for b in batches}
            for fut in as_completed(futs):
                batch = futs[fut]
                try:
                    results, raw = fut.result()
                except QuotaExceeded as e:
                    print(f"\nLímite de OpenCode Go alcanzado, parando: {e}")
                    ex.shutdown(cancel_futures=True)
                    break
                except Exception as e:  # noqa: BLE001
                    results, raw, msg = [None] * len(batch), None, str(e)
                else:
                    msg = "invalid/missing JSON for this image"
                for row, tags in zip(batch, results):
                    if tags:
                        store.save_tags(con, row["path"], tags, a.model, raw=raw,
                                        prompt_version=PROMPT_VERSION); ok += 1
                    else:
                        store.mark_error(con, row["path"], msg); err += 1
                con.commit()
                bar.update(len(batch))
    finally:
        con.commit(); con.close()
    print(f"OK: {ok}  errores: {err}")
    if (u := client.usage()) is not None:
        print("Uso OpenCode Go:", json.dumps(u, ensure_ascii=False))


if __name__ == "__main__":
    main()
