"""Scrape volomir.com 'Imprescindibles' articles into data/ + SQLite.

uv run python -m volomir.scraper          # incremental: stops at the first known article
uv run python -m volomir.scraper --full   # walk every listing page
"""
import argparse
import re
import time

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import store
from .config import DATA_DIR

BASE_URL = "https://volomir.com/es/category/volomir_es/imprescindibles/"
DELAY = 1.0


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = "volomir-archiver/1.0"
    retry = Retry(total=4, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.mount("http://", HTTPAdapter(max_retries=retry))
    return s


def sanitize(name: str) -> str:
    # Must match the legacy naming so existing files are reused, not duplicated.
    return re.sub(r'[\\/*?:"<>|]', "", name).strip()


def best_src(img) -> str | None:
    srcset = img.get("srcset")
    if srcset:
        cands = [c.strip().split(" ") for c in srcset.split(",") if c.strip()]
        cands = [(c[0], int(c[1].rstrip("w")) if len(c) > 1 and c[1].rstrip("w").isdigit() else 0) for c in cands]
        return max(cands, key=lambda c: c[1])[0]
    return img.get("data-src") or img.get("src")


def external_link(item, title_node) -> str:
    a = title_node.find("a") if title_node else None
    if not a and (img := item.find("img")):
        a = img.find_parent("a")
    return a.get("href", "") if a else ""


def scrape_article(s, con, url: str):
    soup = BeautifulSoup(s.get(url, timeout=20).text, "html.parser")
    h1 = soup.find("h1", class_="entry-title")
    page_title = h1.text.strip() if h1 else url
    m = re.search(r"(\d{4}).*?Semana\s*(\d+)", page_title, re.I)
    rel_dir = f"{m.group(1)}/Semana_{m.group(2).zfill(2)}" if m else f"Other/{sanitize(page_title)}"
    (DATA_DIR / rel_dir).mkdir(parents=True, exist_ok=True)

    smart = soup.find("div", class_="td_smart_list_2")
    if not smart:
        print(f"  sin lista en {url}")
        return 0
    n = 0
    for i, item in enumerate(smart.find_all("div", class_="td-item"), 1):
        tnode = item.find("span", class_="td-sml-current-item-title")
        title = tnode.text.strip() if tnode else f"Item_{i}"
        img = item.find("img")
        src = best_src(img) if img else None
        if not src:
            continue
        ext = src.rsplit(".", 1)[-1].split("?")[0].lower()
        ext = ext if ext in {"jpg", "jpeg", "png", "webp"} else "jpg"
        key = f"{rel_dir}/{i:02d}_{sanitize(title)}.{ext}"
        dest = DATA_DIR / key
        if not dest.exists():
            r = s.get(src, timeout=30)
            if r.ok:
                dest.write_bytes(r.content)
            else:
                continue
        desc = item.find("div", class_="td-sml-description")
        store.upsert_meta(con, key, article_url=url, title=title, image_url=src,
                          external_link=external_link(item, tnode),
                          source_text=desc.text.strip() if desc else "")
        n += 1
    con.commit()
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    s = session()
    with store.db() as con:
        page = 1
        while True:
            url = BASE_URL if page == 1 else f"{BASE_URL}page/{page}/"
            r = s.get(url, timeout=20)
            if r.status_code != 200:
                break
            posts = BeautifulSoup(r.text, "html.parser").find_all("h3", class_="entry-title")
            if not posts:
                break
            for post in posts:
                link = post.find("a")
                href = link.get("href") if link else None
                if not href or not ("/imprescindibles-" in href or "Imprescindibles" in link.text):
                    continue
                if not a.full and store.article_known(con, href):
                    print(f"Artículo ya conocido ({href}); fin del modo incremental.")
                    return
                print(f"-> {href}: {scrape_article(s, con, href)} imágenes")
                time.sleep(DELAY)
            page += 1


if __name__ == "__main__":
    main()
