#!/usr/bin/env python3
"""Ticketpresse: liefert die Seite aus und speichert Poster."""
import json, os, re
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
    for film in {f for _, f in visits} - cache.keys():
        try:
            hits = json.loads(tmdb("/search/movie", query=film, language="de-DE"))["results"]
            if not hits:
                continue
            hit = next((h for h in hits if norm(film) in (norm(h["title"]), norm(h.get("original_title", "")))), hits[0])
            d = json.loads(tmdb(f"/movie/{hit['id']}", language="de-DE"))
            if d.get("runtime"):
                cache[film] = {"minutes": d["runtime"], "match": f"{d['title']} ({d.get('release_date', '')[:4]})"}
        except OSError:
            pass
    RUNTIMES.write_text(json.dumps(cache))
    return [{"date": d, "film": f, **cache.get(f, {})} for d, f in sorted(visits, reverse=True)]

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
        page = {"/ticketpress": "index.html", "/ticketalbum": "album.html"}.get(self.path)
        if page:
            return self.send(200, (BASE / page).read_bytes(), "text/html; charset=utf-8")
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
            cache[film] = {"minutes": minutes, "match": "von Hand eingetragen"}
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
