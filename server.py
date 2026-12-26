#!/usr/bin/env python3
"""Ticketpresse: liefert die Seite aus und speichert Poster."""
import base64, hashlib, hmac, json, os, re, secrets, shutil, threading, time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlencode, urlsplit
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DATA_DIR", BASE))
ENV_KEY = os.environ.get("TMDB_API_KEY", "").strip()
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


ICON = base64.b64decode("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")
MANIFEST = {"name": "Ticketpress", "short_name": "Ticketpress", "start_url": "/ticketpress", "display": "standalone",
            "background_color": "#151c1b", "theme_color": "#1f6b5a",
            "icons": [{"src": "/icon.png", "sizes": "512x512", "type": "image/png"}]}

def visits_data():
    f = udir("visits.json")
    return json.loads(f.read_text()) if f.is_file() else {}

ctx = threading.local()

def udir(name):
    return DATA / "users" / ctx.user / name

def norm(t):
    return "".join(c for c in t.lower() if c.isalnum())

def runtimes():
    return json.loads(udir("runtimes.json").read_text()) if udir("runtimes.json").is_file() else {}

def stats():
    cache, visits, started = runtimes(), set(), time.time()
    for p in udir("tickets").glob("*.png"):
        m = re.match(r"(\d{4}-\d\d-\d\d) Platz \S+ (.+)\.png$", p.name)
        if m and m[1] <= date.today().isoformat():
            visits.add((m[1], m[2]))  # mehrere Plaetze = ein Besuch
    for film in {f for _, f in visits if "genres" not in cache.get(f, {})}:
        if time.time() - started > 20:
            break  # der Rest folgt beim naechsten Aufruf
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
        except Exception as e:  # ein Film darf die Auswertung nicht abbrechen
            print(f"Auswertung: {film}: {e!r}", flush=True)
            if isinstance(e, OSError):
                break  # TMDB nicht erreichbar
    udir("runtimes.json").write_text(json.dumps(cache))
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
        for prefix, folder in (("/posters/", udir("posters")), ("/tickets/", udir("tickets"))):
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
            f = udir("logos") / os.path.basename(unquote(self.path[7:]))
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
            names = sorted((p.name for p in udir("tickets").glob("*.png")), reverse=True)
            return self.send(200, json.dumps(names).encode(), "application/json")
        if self.path == "/posters":
            names = sorted(p.name for p in udir("posters").iterdir() if p.suffix in TYPES.values())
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
            (udir("visits.json")).write_text(json.dumps(info))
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
            udir("runtimes.json").write_text(json.dumps(cache))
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
            (udir("tickets") / (title + ".png")).write_bytes(data)
            return self.send(201)
        if self.path == "/logos":
            (udir("logos") / (title + ".png")).write_bytes(data)
            return self.send(201)
        (udir("logos") / (title + ".png")).unlink(missing_ok=True)
        for old in TYPES.values():
            (udir("posters") / (title + old)).unlink(missing_ok=True)
        (udir("posters") / (title + ext)).write_bytes(data)
        self.send(201)

    def do_DELETE(self):
        f = self.film()
        if not (f and f.is_file()):
            return self.send(404)
        f.unlink()
        if f.parent == udir("posters"):
            (udir("logos") / (f.stem + ".png")).unlink(missing_ok=True)
        self.send(204)

# ---------- Benutzerverwaltung ----------
USERS, SESSIONS = DATA / "users.json", DATA / "sessions.json"
LOCK, FAILS, AGE = threading.Lock(), {}, 30 * 24 * 3600

def load(f):
    return json.loads(f.read_text()) if f.is_file() else {}

def store(f, d):
    f.touch(mode=0o600)
    f.write_text(json.dumps(d))

def hashed(pw, salt):
    return hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()

def add_user(name, pw, admin=False):
    if not re.fullmatch(r"[a-z0-9_-]{2,30}", name) or not 8 <= len(pw) <= 200:
        return False
    users = load(USERS)
    if name in users:
        return False
    salt = secrets.token_hex(16)
    users[name] = {"salt": salt, "hash": hashed(pw, salt), "admin": admin}
    store(USERS, users)
    for d in ("posters", "logos", "tickets"):
        (DATA / "users" / name / d).mkdir(parents=True, exist_ok=True)
    return True

def migrate(name):
    """Daten aus der Zeit ohne Login dem ersten Administrator geben."""
    home = DATA / "users" / name
    for d in ("posters", "logos", "tickets"):
        if (DATA / d).is_dir():
            for f in (DATA / d).iterdir():
                shutil.move(f, home / d / f.name)
    for n in ("visits.json", "runtimes.json"):
        if (DATA / n).is_file():
            shutil.move(DATA / n, home / n)

def drop_sessions(name, keep=None):
    store(SESSIONS, {k: v for k, v in load(SESSIONS).items() if v[0] != name or k == keep})

PAGE = """<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ticketpress</title><style>:root{color-scheme:light dark}body{font:16px system-ui,sans-serif;display:grid;place-items:center;min-height:90vh;margin:0;padding:16px}
form{display:grid;gap:14px;width:min(340px,100%)}label{display:grid;gap:4px}input,button{font:inherit;padding:11px;border-radius:12px;border:1px solid #8886}
button{background:#1f6b5a;color:#fff;border:0;font-weight:600}</style>
<form id="f"><h1>__TITLE__</h1>
<label>Benutzername / Username<input id="name" autocomplete="username" autocapitalize="none" required></label>
<label>Passwort / Password<input id="pw" type="password" autocomplete="__AC__" required></label>__EXTRA__
<button>__BUTTON__</button><output id="msg"></output></form>
<script>
f.onsubmit=async e=>{e.preventDefault();
const v=id=>document.getElementById(id)?.value||'';
if(document.getElementById('pw2')&&v('pw')!==v('pw2')){msg.value='Die Passwörter sind verschieden.';return}
const r=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:v('name').trim().toLowerCase(),password:v('pw'),key:v('key')})});
if(r.ok)location.href='/ticketpress';else msg.value=r.status===429?'Zu viele Versuche. Bitte 5 Minuten warten.':'__ERROR__'};
</script>"""

def page(setup):
    extra = ""
    if setup:
        extra = '<label>Passwort wiederholen<input id="pw2" type="password" autocomplete="new-password" required></label>'
        if not ENV_KEY:
            extra += '<label>TMDB-API-Schlüssel (optional)<input id="key" type="password" autocomplete="off"></label>'
    html = PAGE
    for a, b in (("__TITLE__", "Willkommen bei Ticketpress" if setup else "Ticketpress"), ("__EXTRA__", extra),
                 ("__AC__", "new-password" if setup else "current-password"),
                 ("__BUTTON__", "Administrator anlegen" if setup else "Anmelden / Log in"),
                 ("__ERROR__", "Name: 2-30 Zeichen (a-z, 0-9, _ -), Passwort: mindestens 8 Zeichen. Schlüssel prüfen." if setup else "Anmeldung fehlgeschlagen.")):
        html = html.replace(a, b)
    return html.encode()

class Secure(Handler):
    timeout = 30

    def end_headers(self):
        for k, v in (("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "same-origin")):
            self.send_header(k, v)
        super().end_headers()

    def token(self):
        m = re.search(r"(?:^|; )tp=([\w-]+)", self.headers.get("Cookie", ""))
        return hashlib.sha256(m[1].encode()).hexdigest() if m else ""

    def user(self):
        s, users = load(SESSIONS).get(self.token()), load(USERS)
        return s[0] if s and s[1] > time.time() and s[0] in users else None

    def cookie(self, value, age):
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
        self.send_response(204)
        self.send_header("Set-Cookie", f"tp={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={age}{secure}")
        self.end_headers()

    def login(self, name):
        token = secrets.token_urlsafe(32)
        s = {k: v for k, v in load(SESSIONS).items() if v[1] > time.time()}
        s[hashlib.sha256(token.encode()).hexdigest()] = [name, time.time() + AGE]
        store(SESSIONS, s)
        self.cookie(token, AGE)

    def body(self):
        size = int(self.headers.get("Content-Length", 0))
        if self.headers.get("Content-Type") != "application/json" or not 0 < size < 3000:
            raise ValueError
        return json.loads(self.rfile.read(size))

    def redirect(self, to):
        self.send_response(302)
        self.send_header("Location", to)
        self.end_headers()

    def do_GET(self):
        if self.path in ("/icon.png", "/manifest.json"):
            return super().do_GET()
        if not load(USERS):
            return self.send(200, page(True), "text/html; charset=utf-8") if self.path == "/setup" else self.redirect("/setup")
        if self.path == "/login":
            return self.send(200, page(False), "text/html; charset=utf-8")
        name = self.user()
        if not name:
            if self.path in ("/", "/ticketpress", "/ticketalbum", "/ticketsettings", "/setup"):
                return self.redirect("/login")
            return self.send(401)
        ctx.user = name
        if self.path == "/api/me":
            users = load(USERS)
            admin = users[name]["admin"]
            data = {"name": name, "admin": admin, "users": sorted(users) if admin else []}
            return self.send(200, json.dumps(data).encode(), "application/json")
        super().do_GET()

    def same_origin(self):
        origin = self.headers.get("Origin")
        return not origin or urlsplit(origin).netloc == self.headers.get("Host")

    def do_POST(self):
        if not self.same_origin():
            return self.send(403)
        try:
            with LOCK:
                if self.path in ("/setup", "/login"):
                    return self.enter()
                name = self.user()
                if not name:
                    return self.send(401)
                ctx.user = name
                if self.path.startswith("/api/"):
                    return self.account(name)
                if self.path == "/tmdb/key" and not load(USERS)[name]["admin"]:
                    return self.send(403)
            super().do_POST()
        except (ValueError, KeyError, TypeError, AttributeError):
            self.send(400)

    def enter(self):
        ip = self.client_address[0]
        count, since = FAILS.get(ip, (0, 0))
        if time.time() - since > 300:
            count = 0
        if count >= 5:
            return self.send(429)
        d = self.body()
        name, pw = str(d["name"]), str(d["password"])[:200]
        if self.path == "/setup":
            if load(USERS):
                return self.send(403)
            key = str(d.get("key", "")).strip()
            if key:
                try:
                    tmdb("/configuration", key=key)
                except OSError:
                    return self.send(400)
            if not add_user(name, pw, admin=True):
                return self.send(400)
            if key:
                KEY.touch(mode=0o600)
                KEY.write_text(key)
            migrate(name)
            return self.login(name)
        u = load(USERS).get(name)
        ok = hmac.compare_digest(hashed(pw, u["salt"] if u else "00" * 16), u["hash"] if u else "")
        if not ok:
            FAILS[ip] = (count + 1, time.time())
            return self.send(401)
        FAILS.pop(ip, None)
        self.login(name)

    def account(self, name):
        if self.path == "/api/logout":
            s = load(SESSIONS)
            s.pop(self.token(), None)
            store(SESSIONS, s)
            return self.cookie("", 0)
        d, users = self.body(), load(USERS)
        if self.path == "/api/password":
            u, new = users[name], str(d["new"])
            if not hmac.compare_digest(hashed(str(d["old"])[:200], u["salt"]), u["hash"]) or not 8 <= len(new) <= 200:
                return self.send(400)
            u["salt"] = secrets.token_hex(16)
            u["hash"] = hashed(new, u["salt"])
            store(USERS, users)
            drop_sessions(name, keep=self.token())
            return self.send(204)
        if not users[name]["admin"]:
            return self.send(403)
        if self.path == "/api/users":
            return self.send(204 if add_user(str(d["name"]), str(d["password"])) else 400)
        if self.path == "/api/users/delete":
            other = str(d["name"])
            if other == name or other not in users:
                return self.send(400)
            del users[other]
            store(USERS, users)
            drop_sessions(other)
            shutil.rmtree(DATA / "users" / other, ignore_errors=True)
            return self.send(204)
        self.send(404)

    def do_DELETE(self):
        name = self.user()
        if not name or not self.same_origin():
            return self.send(401)
        ctx.user = name
        super().do_DELETE()

if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer(("", int(os.environ.get("PORT", 80))), Secure).serve_forever()
