import json
import re
import sys
from urllib.request import urlopen, Request
from urllib.parse import urljoin

MANIFEST_URLS = [
    "https://falsisdev.github.io/anthology/manifest.json",
    "https://repo.bigbullapp.com/nuvio/manifest.json",
    "https://raw.githubusercontent.com/onrcvndev/nuvio-plugin-tr/main/manifest.json",
    "https://raw.githubusercontent.com/justemir84/nuvio-dexter-plugin/main/manifest.json",
    "https://raw.githubusercontent.com/mooncrown04/nuviotr/refs/heads/main/manifest.json",
    "https://burhanb3.github.io/nuvio-tr-hd/manifest.json",
    "https://raw.githubusercontent.com/Wekmed/nuvio/refs/heads/main/manifest.json",
]

ANIME_KEYWORDS = ["anime", "manga"]
HINDI_KEYWORDS = ["hindi", "bollywood", "hint"]
TR_KEYWORDS = ["türk", "turk", "turkce", "tr dublaj", "tr altyazi", "tr sub"]

def download_json(url):
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[WARN] fetch failed: {url} -> {e}")
        return None

def text_of(scraper):
    parts = []
    for k in ("name", "title", "description", "id", "author"):
        v = scraper.get(k)
        if isinstance(v, str):
            parts.append(v)
    return " ".join(parts).lower()

def get_languages(scraper):
    for k in ("contentLanguage", "contentLanguages", "languages", "language", "langs", "lang"):
        v = scraper.get(k)
        if isinstance(v, str):
            return [v.lower()]
        if isinstance(v, list):
            return [str(x).lower() for x in v if x]
    return []

def is_anime(scraper):
    return any(kw in text_of(scraper) for kw in ANIME_KEYWORDS)

def is_hindi_only(scraper):
    langs = get_languages(scraper)
    if langs and all(l.startswith("hi") for l in langs):
        return True
    t = text_of(scraper)
    has_hi = any(kw in t for kw in HINDI_KEYWORDS)
    has_tr = any(kw in t for kw in TR_KEYWORDS) or any(l.startswith("tr") for l in langs)
    return has_hi and not has_tr

def should_keep(scraper):
    if is_anime(scraper):
        return False
    if is_hindi_only(scraper):
        return False
    return True

def fix_urls(scraper, base_url):
    for key in ("url", "scriptUrl", "script_url", "file", "filename", "source"):
        if key in scraper and isinstance(scraper[key], str):
            v = scraper[key]
            if not v.startswith(("http://", "https://")):
                scraper[key] = urljoin(base_url, v)
    return scraper

def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "item"

def build_manifest():
    collected = []
    seen_urls = set()

    for url in MANIFEST_URLS:
        if url in seen_urls:
            continue
        seen_urls.add(url)
        print(f"[INFO] fetching {url}")
        m = download_json(url)
        if not m:
            continue

        scrapers = (m.get("scrapers") or m.get("providers") or m.get("plugins") or m.get("sources") or m.get("scraper") or [])
        if not isinstance(scrapers, list):
            continue

        try:
            repo_tag = slug(url.split("/")[2])
        except Exception:
            repo_tag = slug(url)

        for s in scrapers:
            if isinstance(s, dict):
                s = dict(s)
                s["_src"] = repo_tag
                fix_urls(s, url)
                collected.append(s)

    filtered = [s for s in collected if should_keep(s)]

    used_names = set()
    used_ids = set()
    final = []

    for s in filtered:
        src = s.pop("_src", "repo")
        name = s.get("name") or s.get("title") or "scraper"
        sid = s.get("id") or slug(name)

        if name in used_names:
            candidate = f"{name} [{src}]"
            i = 2
            while candidate in used_names:
                candidate = f"{name} [{src}-{i}]"
                i += 1
            name = candidate
        used_names.add(name)

        base = sid
        candidate_id = base
        i = 2
        while candidate_id in used_ids:
            candidate_id = f"{base}_{i}"
            i += 1
        used_ids.add(candidate_id)

        s["name"] = name
        s["id"] = candidate_id
        final.append(s)

    return {
        "name": "Combined Nuvio Repository",
        "version": "1.0.0",
        "author": "combiner",
        "description": "Merged Turkish movie and TV providers from multiple repos.",
        "scrapers": final,
    }

if __name__ == "__main__":
    try:
        m = build_manifest()
        with open("manifest.json", "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, indent=2)
        print(f"[OK] wrote manifest.json with {len(m['scrapers'])} scrapers")
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)
