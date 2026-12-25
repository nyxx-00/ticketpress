#!/usr/bin/env python3
"""Ticketpresse: liefert die Seite aus und speichert Poster."""
import base64, json, os, re
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlencode, urlsplit
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DATA_DIR", BASE))
ENV_KEY = os.environ.get("TMDB_API_KEY", "").strip()
LIB = DATA / "posters"
LOGOS = DATA / "logos"
TICKETS = DATA / "tickets"
KEY = DATA / "tmdb_key"
TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX = 15 * 1024 * 1024

def tmdb(path, key=None, **query):
    key = key or ENV_KEY or KEY.read_text().strip()
    headers = {}
    if key.startswith("eyJ"):  # langes "Read Access Token"
        headers["Authorization"] = "Bearer " + key
    else:
        query["api_key"] = key
    url = f"https://api.themoviedb.org/3{path}?{urlencode(query)}"
    with urlopen(Request(url, headers=headers), timeout=15) as r:
        return r.read()

RUNTIMES = DATA / "runtimes.json"

ICON = base64.b64decode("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")
MANIFEST = {"name": "Ticketpress", "short_name": "Ticketpress", "start_url": "/ticketpress", "display": "standalone",
            "background_color": "#151c1b", "theme_color": "#1f6b5a",
            "icons": [{"src": "/icon.png", "sizes": "512x512", "type": "image/png"}]}

def visits_data():
    f = DATA / "visits.json"
    return json.loads(f.read_text()) if f.is_file() else {}

def norm(t):
    return "".join(c for c in t.lower() if c.isalnum())

def runtimes():
    return json.loads(RUNTIMES.read_text()) if RUNTIMES.is_file() else {}

def stats():
    cache, visits = runtimes(), set()
    for p in TICKETS.glob("*.png"):
        m = re.match(r"(\d{4}-\d\d-\d\d) Platz \S+ (.+)\.png$", p.name)
        if m and m[1] <= date.today().isoformat():
            visits.add((m[1], m[2]))  # mehrere Plaetze = ein Besuch
    for film in {f for _, f in visits if "genres" not in cache.get(f, {})}:
        try:
            hits = json.loads(tmdb("/search/movie", query=film, language="de-DE"))["results"]
            if not hits:
                continue
            hit = next((h for h in hits if norm(film) in (norm(h["title"]), norm(h.get("original_title", "")))), hits[0])
            d = json.loads(tmdb(f"/movie/{hit['id']}", language="de-DE", append_to_response="credits"))
            old = cache.get(film, {})
            credits = d.get("credits", {})
            cache[film] = {"minutes": d.get("runtime"), "match": f"{d['title']} ({d.get('release_date', '')[:4]})",
                           "genres": [g["name"] for g in d.get("genres", [])],
                           "directors": [c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"],
                           "actors": [c["name"] for c in credits.get("cast", [])[:5]]}
            if old.get("match") == "von Hand eingetragen":
                cache[film].update(old)
        except OSError:
            pass
    RUNTIMES.write_text(json.dumps(cache))
    info = visits_data()
    return [{"date": d, "film": f, **cache.get(f, {}), **info.get(f"{d}|{f}", {})} for d, f in sorted(visits, reverse=True)]

class Handler(BaseHTTPRequestHandler):
    def send(self, code, body=b"", ctype="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def film(self):
        """Dateipfad zu /posters/<Name>, ohne Zugriff ausserhalb des Ordners."""
        for prefix, folder in (("/posters/", LIB), ("/tickets/", TICKETS)):
            if self.path.startswith(prefix):
                break
        else:
            return None
        name = os.path.basename(unquote(self.path[len(prefix):]))
        return folder / name if Path(name).suffix in TYPES.values() else None

    def tmdb_get(self):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/tmdb/key":
            return self.send(200, json.dumps(bool(ENV_KEY) or KEY.is_file()).encode(), "application/json")
        try:
            if u.path == "/tmdb/search":
                body = tmdb("/search/movie", query=q.get("q", ""), language="en-US" if q.get("lang") == "en" else "de-DE")
                return self.send(200, body, "application/json")
            if u.path == "/tmdb/images" and q.get("id", "").isdigit():
                body = tmdb(f"/movie/{q['id']}/images", include_image_language="de,en,null")
                return self.send(200, body, "application/json")
            p = q.get("path", "")
            if u.path == "/tmdb/img" and re.fullmatch(r"/[\w-]+\.(jpg|png)", p) and q.get("size") in ("w185", "w500", "w780"):
                with urlopen(f"https://image.tmdb.org/t/p/{q['size']}{p}", timeout=15) as r:
                    return self.send(200, r.read(), r.headers.get_content_type())
        except OSError:  # kein Schluessel, falscher Schluessel oder kein Netz
            return self.send(502)
        self.send(404)

    def do_GET(self):
        if self.path.startswith("/tmdb/"):
            return self.tmdb_get()
        if self.path.startswith("/logos/"):
            f = LOGOS / os.path.basename(unquote(self.path[7:]))
            if f.suffix == ".png" and f.is_file():
                return self.send(200, f.read_bytes(), "image/png")
            return self.send(404)
        if self.path in ("/", "/index.html", "/ticketpress/", "/ticketalbum/"):
            self.send_response(302)
            self.send_header("Location", "/ticketalbum" if "album" in self.path else "/ticketpress")
            return self.end_headers()
        page = {"/ticketpress": "index.html", "/ticketalbum": "album.html", "/ticketsettings": "index.html"}.get(self.path)
        if page:
            return self.send(200, (BASE / page).read_bytes(), "text/html; charset=utf-8")
        if self.path == "/icon.png":
            return self.send(200, ICON, "image/png")
        if self.path == "/manifest.json":
            return self.send(200, json.dumps(MANIFEST).encode(), "application/manifest+json")
        if self.path == "/visits":
            return self.send(200, json.dumps(visits_data()).encode(), "application/json")
        if self.path == "/stats":
            return self.send(200, json.dumps(stats()).encode(), "application/json")
        if self.path == "/tickets":
            names = sorted((p.name for p in TICKETS.glob("*.png")), reverse=True)
            return self.send(200, json.dumps(names).encode(), "application/json")
        if self.path == "/posters":
            names = sorted(p.name for p in LIB.iterdir() if p.suffix in TYPES.values())
            return self.send(200, json.dumps(names).encode(), "application/json")
        f = self.film()
        if f and f.is_file():
            ctype = next(t for t, e in TYPES.items() if e == f.suffix)
            return self.send(200, f.read_bytes(), ctype)
        self.send(404)

    def do_POST(self):
        if self.path == "/visit":
            if self.headers.get("Content-Type") != "application/json":
                return self.send(400)
            try:
                d = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 5000)))
                key = str(d["key"])[:120]
                new = {k: str(d[k])[:500] for k in ("note", "cinema") if k in d}
                if "rating" in d:
                    new["rating"] = max(0, min(5, int(d["rating"])))
            except (ValueError, KeyError, TypeError):
                return self.send(400)
            info = visits_data()
            info.setdefault(key, {}).update(new)
            (DATA / "visits.json").write_text(json.dumps(info))
            return self.send(204)
        if self.path == "/runtime":
            if self.headers.get("Content-Type") != "application/json":
                return self.send(400)
            try:
                d = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 2000)))
                film, minutes = str(d["film"]), int(d["minutes"])
            except (ValueError, KeyError, TypeError):
                return self.send(400)
            if not 0 < minutes < 1000:
                return self.send(400)
            cache = runtimes()
            cache.setdefault(film, {}).update(minutes=minutes, match="von Hand eingetragen")
            RUNTIMES.write_text(json.dumps(cache))
            return self.send(204)
        if self.path == "/tmdb/key":
            if ENV_KEY:
                return self.send(409)
            size = int(self.headers.get("Content-Length", 0))
            if self.headers.get("Content-Type") != "application/json" or not 0 < size < 2000:
                return self.send(400)
            try:
                key = str(json.loads(self.rfile.read(size))).strip()
                tmdb("/configuration", key=key)  # prueft den Schluessel
            except (OSError, ValueError):
                return self.send(400)
            KEY.touch(mode=0o600)
            KEY.write_text(key)
            return self.send(204)
        ext = TYPES.get(self.headers.get("Content-Type"))
        size = int(self.headers.get("Content-Length", 0))
        title = unquote(self.headers.get("X-Title", ""))
        title = re.sub(r"[^\w .,()&!'-]", "", title).strip()[:80]
        if not (ext and title and 0 < size <= MAX):
            return self.send(400)
        data = self.rfile.read(size)
        if self.path == "/tickets":
            (TICKETS / (title + ".png")).write_bytes(data)
            return self.send(201)
        if self.path == "/logos":
            (LOGOS / (title + ".png")).write_bytes(data)
            return self.send(201)
        (LOGOS / (title + ".png")).unlink(missing_ok=True)
        for old in TYPES.values():
            (LIB / (title + old)).unlink(missing_ok=True)
        (LIB / (title + ext)).write_bytes(data)
        self.send(201)

    def do_DELETE(self):
        f = self.film()
        if not (f and f.is_file()):
            return self.send(404)
        f.unlink()
        if f.parent == LIB:
            (LOGOS / (f.stem + ".png")).unlink(missing_ok=True)
        self.send(204)

if __name__ == "__main__":
    LIB.mkdir(parents=True, exist_ok=True)
    LOGOS.mkdir(exist_ok=True)
    TICKETS.mkdir(exist_ok=True)
    ThreadingHTTPServer(("", int(os.environ.get("PORT", 80))), Handler).serve_forever()
