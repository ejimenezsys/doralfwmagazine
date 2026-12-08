"""Servidor independiente de Doral Fashion Week Magazine (FastAPI + bóveda privada de PDFs + sitio estático)."""

import base64
import hashlib
import hmac
import json
import mimetypes
import os
import smtplib
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path
from typing import Any, Dict, List, Optional

import fitz
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from PIL import Image

APP_DIR = Path(__file__).resolve().parent.parent


def _resolve_data_dir() -> str:
    cand = os.environ.get("DFW_DATA_DIR", "/data")
    try:
        os.makedirs(os.path.join(cand, "vault"), exist_ok=True)
        os.makedirs(os.path.join(cand, "pages"), exist_ok=True)
        return cand
    except OSError:
        fallback = "/tmp/dfw_data"
        os.makedirs(os.path.join(fallback, "vault"), exist_ok=True)
        os.makedirs(os.path.join(fallback, "pages"), exist_ok=True)
        return fallback


DATA_DIR = _resolve_data_dir()
VAULT_DIR = os.path.join(DATA_DIR, "vault")
PAGES_DIR = os.path.join(DATA_DIR, "pages")
DB_PATH = os.path.join(DATA_DIR, "dfw_magazine.db")

_MAX_CHUNK_BYTES = 5 * 1024 * 1024
_SESSION_TTL_SEC = 30 * 24 * 3600
_DOWNLOAD_TICKET_TTL_SEC = 120
_READ_TOKEN_TTL_SEC = 90
_SETUP_TOKEN_TTL_SEC = 24 * 3600
_PREVIEW_PAGES = 3

_RENDER_LOCKS_GUARD = threading.Lock()
_RENDER_LOCKS: Dict[str, threading.Lock] = {}
_QUALITY_CFG: Dict[str, tuple] = {
    "thumb": (240, 72),
    "view": (1100, 82),
    "hd": (1900, 85),
}

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, List[float]] = {}

_BLOCKED_PREFIXES = ("/server", "/data", "/.git", "/.env", "/dockerfile", "/requirements.txt", "/.dockerignore")
_BLOCKED_EXTS = (".py", ".pyc", ".db", ".sqlite", ".sqlite3", ".pdf", ".env")

_CORS_ALLOW_ORIGINS = {
    "https://www.doralfwmagazine.com",
    "https://doralfwmagazine.com",
}

DFW_EDITIONS: List[Dict[str, Any]] = [
    {
        "slug": "ed15-luiseth",
        "edition_number": 15,
        "variant": "Cover A",
        "title_en": "Edition 15 · Luiseth Materán",
        "title_es": "Edición 15 · Luiseth Materán",
        "subtitle_en": "Official Couture Collectors Issue",
        "subtitle_es": "Edición Oficial de Colección Alta Costura",
        "cover_url": "/revistas/covers/ed15-luiseth.webp",
        "pages": 87,
        "size_mb": 33.10,
        "available": True,
    },
    {
        "slug": "ed15-andres",
        "edition_number": 15,
        "variant": "Cover B",
        "title_en": "Edition 15 · Andrés Briseño",
        "title_es": "Edición 15 · Andrés Briseño",
        "subtitle_en": "Runway & Editorial Special",
        "subtitle_es": "Especial de Pasarela y Editorial",
        "cover_url": "/revistas/covers/ed15-andres.webp",
        "pages": 87,
        "size_mb": 33.13,
        "available": True,
    },
    {
        "slug": "ed14-sthefany",
        "edition_number": 14,
        "variant": "Cover A",
        "title_en": "Edition 14 · Sthefany Gutiérrez",
        "title_es": "Edición 14 · Sthefany Gutiérrez",
        "subtitle_en": "International Luxury Cover",
        "subtitle_es": "Portada Internacional de Lujo",
        "cover_url": "/revistas/covers/ed14-sthefany.webp",
        "pages": 105,
        "size_mb": 29.32,
        "available": True,
    },
    {
        "slug": "ed14-sergio",
        "edition_number": 14,
        "variant": "Cover B",
        "title_en": "Edition 14 · Sergio Azuaga",
        "title_es": "Edición 14 · Sergio Azuaga",
        "subtitle_en": "Avant-Garde Designer Edition",
        "subtitle_es": "Edición de Diseño Vanguardista",
        "cover_url": "/revistas/covers/ed14-sergio.webp",
        "pages": 105,
        "size_mb": 29.28,
        "available": True,
    },
    {
        "slug": "ed13",
        "edition_number": 13,
        "variant": "Main",
        "title_en": "Edition 13 · Global Runway",
        "title_es": "Edición 13 · Pasarela Global",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed13.webp",
        "pages": 69,
        "size_mb": 23.48,
        "available": True,
    },
    {
        "slug": "ed12",
        "edition_number": 12,
        "variant": "Main",
        "title_en": "Edition 12 · Official Issue",
        "title_es": "Edición 12 · Edición Oficial",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed12.webp",
        "pages": 79,
        "size_mb": 26.15,
        "available": True,
    },
    {
        "slug": "ed11",
        "edition_number": 11,
        "variant": "Main",
        "title_en": "Edition 11 · Official Issue",
        "title_es": "Edición 11 · Edición Oficial",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed11.webp",
        "pages": 67,
        "size_mb": 27.48,
        "available": True,
    },
    {
        "slug": "ed10",
        "edition_number": 10,
        "variant": "Main",
        "title_en": "Edition 10 · Anniversary Issue",
        "title_es": "Edición 10 · Edición Aniversario",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed10.webp",
        "pages": 69,
        "size_mb": 29.86,
        "available": True,
    },
    {
        "slug": "ed09",
        "edition_number": 9,
        "variant": "Main",
        "title_en": "Edition 09 · Haute Couture",
        "title_es": "Edición 09 · Alta Costura",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed09.webp",
        "pages": 79,
        "size_mb": 43.46,
        "available": True,
    },
    {
        "slug": "ed08",
        "edition_number": 8,
        "variant": "Main",
        "title_en": "Edition 08 · Fashion Icons",
        "title_es": "Edición 08 · Íconos de Moda",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed08.webp",
        "pages": 71,
        "size_mb": 34.96,
        "available": True,
    },
    {
        "slug": "ed07",
        "edition_number": 7,
        "variant": "Main",
        "title_en": "Edition 07 · Collector Archive",
        "title_es": "Edición 07 · Archivo de Colección",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed07.webp",
        "pages": 73,
        "size_mb": 49.42,
        "available": True,
    },
    {
        "slug": "ed06",
        "edition_number": 6,
        "variant": "Main",
        "title_en": "Edition 06 · Official Archive",
        "title_es": "Edición 06 · Archivo Oficial",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed06.webp",
        "pages": 37,
        "size_mb": 21.68,
        "available": True,
    },
    {
        "slug": "ed05",
        "edition_number": 5,
        "variant": "Main",
        "title_en": "Edition 05 · Heritage Issue",
        "title_es": "Edición 05 · Edición Legado",
        "subtitle_en": "Full Digital Issue",
        "subtitle_es": "Edición Digital Completa",
        "cover_url": "/revistas/covers/ed05.webp",
        "pages": 35,
        "size_mb": 27.03,
        "available": True,
    },
    {
        "slug": "ed04",
        "edition_number": 4,
        "variant": "Archive",
        "title_en": "Edition 04 · Founders Archive",
        "title_es": "Edición 04 · Archivo Fundacional",
        "subtitle_en": "Print Archive · Digital Coming Soon",
        "subtitle_es": "Archivo Impreso · Digital Próximamente",
        "cover_url": "/revistas/edition%2004Artboard%201.png",
        "pages": 0,
        "size_mb": 0,
        "available": False,
    },
    {
        "slug": "ed03",
        "edition_number": 3,
        "variant": "Archive",
        "title_en": "Edition 03 · Founders Archive",
        "title_es": "Edición 03 · Archivo Fundacional",
        "subtitle_en": "Print Archive · Digital Coming Soon",
        "subtitle_es": "Archivo Impreso · Digital Próximamente",
        "cover_url": "/revistas/edition%2003Artboard%201.png",
        "pages": 0,
        "size_mb": 0,
        "available": False,
    },
    {
        "slug": "ed02",
        "edition_number": 2,
        "variant": "Archive",
        "title_en": "Edition 02 · Founders Archive",
        "title_es": "Edición 02 · Archivo Fundacional",
        "subtitle_en": "Print Archive · Digital Coming Soon",
        "subtitle_es": "Archivo Impreso · Digital Próximamente",
        "cover_url": "/revistas/edition%2002Artboard%201.png",
        "pages": 0,
        "size_mb": 0,
        "available": False,
    },
    {
        "slug": "ed01",
        "edition_number": 1,
        "variant": "Archive",
        "title_en": "Edition 01 · Inaugural Archive",
        "title_es": "Edición 01 · Archivo Inaugural",
        "subtitle_en": "Print Archive · Digital Coming Soon",
        "subtitle_es": "Archivo Impreso · Digital Próximamente",
        "cover_url": "/revistas/edition%2001Artboard%201.png",
        "pages": 0,
        "size_mb": 0,
        "available": False,
    },
]
_EDITION_BY_SLUG: Dict[str, Dict[str, Any]] = {item["slug"]: item for item in DFW_EDITIONS}
_DOWNLOADABLE_SLUGS = {item["slug"] for item in DFW_EDITIONS if item["available"]}


def _demo_free_slug() -> str:
    if "DFW_DEMO_FREE_SLUG" in os.environ:
        return (os.environ.get("DFW_DEMO_FREE_SLUG") or "").strip()
    with _db_conn() as conn:
        row = conn.execute("SELECT value FROM dfw_settings WHERE key = 'DFW_DEMO_FREE_SLUG'").fetchone()
        if row is not None:
            return str(row["value"] or "").strip()
    return "ed15-luiseth"


def _render_lock(key: str) -> threading.Lock:
    with _RENDER_LOCKS_GUARD:
        lk = _RENDER_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _RENDER_LOCKS[key] = lk
        return lk


def _edition_meta(slug: str) -> Dict[str, Any]:
    pdf_path = _pdf_path(slug)
    if not os.path.isfile(pdf_path):
        raise HTTPException(status_code=404, detail="Edition not available in vault")
    slug_dir = os.path.join(PAGES_DIR, slug)
    os.makedirs(slug_dir, exist_ok=True)
    meta_path = os.path.join(slug_dir, "meta.json")
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            if int(cached.get("page_count") or 0) > 0:
                return cached
        except Exception:
            pass
    with _render_lock(f"meta:{slug}"):
        if os.path.isfile(meta_path):
            try:
                with open(meta_path, "r", encoding="utf-8") as fh:
                    cached = json.load(fh)
                if int(cached.get("page_count") or 0) > 0:
                    return cached
            except Exception:
                pass
        doc = fitz.open(pdf_path)
        try:
            p0 = doc.load_page(0)
            aspect = round(float(p0.rect.width) / max(float(p0.rect.height), 1.0), 4)
            meta = {"page_count": len(doc), "aspect_ratio": aspect}
        finally:
            doc.close()
        tmp_path = f"{meta_path}.tmp.{threading.get_ident()}"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(meta, fh)
        os.replace(tmp_path, meta_path)
        return meta


def _ensure_rendered_page(slug: str, page_num: int, quality: str) -> str:
    if quality not in _QUALITY_CFG:
        raise HTTPException(status_code=400, detail="Invalid page quality")
    meta = _edition_meta(slug)
    page_count = int(meta["page_count"])
    if page_num < 1 or page_num > page_count:
        raise HTTPException(status_code=404, detail="Page out of range")
    q_dir = os.path.join(PAGES_DIR, slug, quality)
    os.makedirs(q_dir, exist_ok=True)
    out_path = os.path.join(q_dir, f"p{page_num:04d}.webp")
    if os.path.isfile(out_path) and os.path.getsize(out_path) > 128:
        return out_path

    target_w, webp_q = _QUALITY_CFG[quality]
    pdf_path = _pdf_path(slug)
    with _render_lock(f"{slug}:{quality}:{page_num}"):
        if os.path.isfile(out_path) and os.path.getsize(out_path) > 128:
            return out_path
        doc = fitz.open(pdf_path)
        try:
            page = doc.load_page(page_num - 1)
            zoom = float(target_w) / max(float(page.rect.width), 1.0)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        finally:
            doc.close()
        tmp_path = f"{out_path}.tmp.{threading.get_ident()}.webp"
        img.save(tmp_path, "WEBP", quality=webp_q, method=4)
        os.replace(tmp_path, out_path)
        return out_path


def _db_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db() -> None:
    os.makedirs(VAULT_DIR, exist_ok=True)
    with _db_conn() as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dfw_subscribers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                full_name TEXT DEFAULT '',
                password_hash TEXT DEFAULT '',
                stripe_customer_id TEXT DEFAULT '',
                stripe_subscription_id TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'inactive',
                current_period_end INTEGER DEFAULT 0,
                setup_token TEXT DEFAULT '',
                setup_token_exp INTEGER DEFAULT 0,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dfw_download_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subscriber_id INTEGER NOT NULL,
                edition_slug TEXT NOT NULL,
                ip TEXT DEFAULT '',
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dfw_settings (
                key TEXT PRIMARY KEY,
                value TEXT DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dfw_print_waitlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT DEFAULT '',
                city TEXT DEFAULT '',
                is_vip INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at INTEGER NOT NULL
            )
            """
        )
        conn.commit()


_init_db()

app = FastAPI(title="Doral Fashion Week Magazine", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def security_guard(request: Request, call_next):
    raw_path = urllib.parse.unquote(request.url.path or "/").lower()
    if not raw_path.startswith("/api/dfw-magazine/"):
        if any(raw_path == p or raw_path.startswith(p + "/") for p in _BLOCKED_PREFIXES) or raw_path.endswith(_BLOCKED_EXTS):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    if (request.url.path or "").startswith("/api/"):
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    return resp


def _normalize_email(val: str) -> str:
    return (val or "").strip().lower()


def _client_ip(request: Request) -> str:
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    if xff:
        return xff.split(",")[0].strip()
    xri = (request.headers.get("x-real-ip") or "").strip()
    if xri:
        return xri
    return (request.client.host if request.client else "") or "unknown"


def _rate_limited(ip: str, bucket: str, max_hits: int = 10, window_sec: int = 600) -> bool:
    now = time.time()
    cutoff = now - window_sec
    key = f"{bucket}:{ip}"
    with _RATE_LOCK:
        if len(_RATE_BUCKETS) > 5000:
            for k in [k for k, v in _RATE_BUCKETS.items() if not v or v[-1] < cutoff]:
                _RATE_BUCKETS.pop(k, None)
        hits = [t for t in _RATE_BUCKETS.get(key, []) if t >= cutoff]
        if len(hits) >= max_hits:
            _RATE_BUCKETS[key] = hits
            return True
        hits.append(now)
        _RATE_BUCKETS[key] = hits
        return False


def _cfg(name: str, default: str = "") -> str:
    val = (os.environ.get(name) or "").strip()
    if val:
        return val
    with _db_conn() as conn:
        row = conn.execute("SELECT value FROM dfw_settings WHERE key = ?", (name,)).fetchone()
        if row and row["value"]:
            return str(row["value"]).strip()
    return default


def _set_cfg(name: str, value: str) -> None:
    with _db_conn() as conn:
        conn.execute(
            "INSERT INTO dfw_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (name, value),
        )
        conn.commit()


def _cors_headers(request: Optional[Request] = None) -> Dict[str, str]:
    origin = (request.headers.get("origin") or "").strip() if request is not None else ""
    allowed = "https://www.doralfwmagazine.com"
    if origin in _CORS_ALLOW_ORIGINS or origin.startswith("http://localhost:") or origin.startswith("http://127.0.0.1:"):
        allowed = origin
    return {
        "Access-Control-Allow-Origin": allowed,
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Admin-Key",
        "Access-Control-Max-Age": "600",
        "Vary": "Origin",
    }


def _json(data: Any, status_code: int = 200, request: Optional[Request] = None) -> JSONResponse:
    return JSONResponse(data, status_code=status_code, headers=_cors_headers(request))


def _signing_key() -> bytes:
    secret = _cfg("DFW_JWT_SECRET") or _cfg("DFW_VAULT_ADMIN_KEY") or _cfg("DFW_SMTP_PASSWORD") or "dfw-standalone-signing"
    return hmac.new(secret.encode("utf-8"), b"dfw-magazine-session-v1", hashlib.sha256).digest()


def _require_admin(request: Request) -> None:
    provided = (request.headers.get("X-Admin-Key") or "").strip()
    expected = _cfg("DFW_VAULT_ADMIN_KEY")
    if not provided or not expected or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=403, detail="Unauthorized admin key")


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(txt: str) -> bytes:
    pad = "=" * ((4 - len(txt) % 4) % 4)
    return base64.urlsafe_b64decode((txt + pad).encode("ascii"))


def _sign_token(payload: Dict[str, Any]) -> str:
    body = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = _b64url_encode(hmac.new(_signing_key(), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def _verify_token(token: str, expected_purpose: str) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    try:
        body, sig = token.split(".", 1)
        expected_sig = _b64url_encode(hmac.new(_signing_key(), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected_sig):
            return None
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        if payload.get("purpose") != expected_purpose:
            return None
        if int(payload.get("exp") or 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def _hash_pw(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256$200000${_b64url_encode(salt)}${_b64url_encode(dk)}"


def _verify_pw(password: str, stored: str) -> bool:
    if not password or not stored or "$" not in stored:
        return False
    try:
        scheme, iters_s, salt_b64, dk_b64 = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        salt = _b64url_decode(salt_b64)
        expected = _b64url_decode(dk_b64)
        got = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iters_s))
        return hmac.compare_digest(got, expected)
    except Exception:
        return False


def _is_sub_active(sub: Optional[sqlite3.Row]) -> bool:
    if not sub or sub["status"] != "active":
        return False
    end_ts = int(sub["current_period_end"] or 0)
    return end_ts <= 0 or end_ts > int(time.time())


def _serialize_sub(sub: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": sub["id"],
        "email": sub["email"],
        "full_name": sub["full_name"] or "",
        "status": sub["status"],
        "active": _is_sub_active(sub),
        "current_period_end": int(sub["current_period_end"] or 0),
        "needs_password": not bool(sub["password_hash"]),
    }


def _issue_session_token(sub: sqlite3.Row) -> str:
    return _sign_token(
        {
            "purpose": "session",
            "sub_id": sub["id"],
            "email": sub["email"],
            "exp": int(time.time()) + _SESSION_TTL_SEC,
        }
    )


def _auth_subscriber(request: Request) -> Optional[sqlite3.Row]:
    auth = (request.headers.get("Authorization") or "").strip()
    if not auth.lower().startswith("bearer "):
        return None
    tok = auth.split(" ", 1)[1].strip()
    payload = _verify_token(tok, "session")
    if not payload:
        return None
    with _db_conn() as conn:
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE id = ?", (int(payload.get("sub_id") or 0),)).fetchone()
    if not sub or sub["email"] != payload.get("email"):
        return None
    return sub


def _pdf_path(slug: str) -> str:
    if slug not in _DOWNLOADABLE_SLUGS:
        raise HTTPException(status_code=404, detail="Edition not found")
    return os.path.join(VAULT_DIR, f"{slug}.pdf")


def _stripe_request(method: str, endpoint: str, params: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    sk = _cfg("DFW_STRIPE_SECRET_KEY")
    if not sk:
        raise HTTPException(status_code=503, detail="Stripe secret key not configured yet")
    url = f"https://api.stripe.com{endpoint}"
    data = urllib.parse.urlencode(params).encode("utf-8") if params is not None else None
    req = urllib.request.Request(url, data=data, method=method.upper())
    req.add_header("Authorization", f"Bearer {sk}")
    if data is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        try:
            err_json = json.loads(body)
            msg = (err_json.get("error") or {}).get("message") or body[:220]
        except Exception:
            msg = body[:220]
        raise HTTPException(status_code=502, detail=f"Stripe error: {msg}")


def _send_dfw_email(to_email: str, subject: str, plain_text: str, html_content: str) -> None:
    dfw_host = _cfg("DFW_SMTP_HOST", "smtpout.secureserver.net")
    dfw_port = int(_cfg("DFW_SMTP_PORT", "465") or "465")
    dfw_user = _cfg("DFW_SMTP_USER", "info@doralfwmagazine.com")
    dfw_sender = _cfg("DFW_SMTP_SENDER", dfw_user or "info@doralfwmagazine.com")
    dfw_pass = _cfg("DFW_SMTP_PASSWORD", "")
    if not (dfw_host and dfw_user and dfw_pass and to_email):
        return
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = formataddr(("Doral Fashion Week Magazine", dfw_sender))
        msg["To"] = to_email
        msg["Reply-To"] = formataddr(("Doral Fashion Week Magazine", dfw_sender))
        msg["Date"] = formatdate(localtime=True)
        dom = dfw_sender.split("@", 1)[1] if "@" in dfw_sender else "doralfwmagazine.com"
        msg["Message-ID"] = make_msgid(domain=dom)
        msg.attach(MIMEText(plain_text, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))
        if dfw_port == 465:
            srv = smtplib.SMTP_SSL(dfw_host, dfw_port, timeout=15)
        else:
            srv = smtplib.SMTP(dfw_host, dfw_port, timeout=15)
            srv.ehlo()
            srv.starttls()
            srv.ehlo()
        srv.login(dfw_user, dfw_pass)
        srv.sendmail(dfw_sender, [to_email], msg.as_string())
        try:
            srv.quit()
        except Exception:
            pass
    except Exception as exc:
        print(f"⚠️ [DFW-MAG SMTP] Error enviando correo a {to_email}: {exc}", flush=True)


def _send_welcome_email(email: str, full_name: str, setup_token: str) -> None:
    name = (full_name or "").strip() or "Member"
    setup_url = f"https://www.doralfwmagazine.com/login/?setup={urllib.parse.quote(setup_token)}&email={urllib.parse.quote(email)}"
    subject = "Your Annual Digital Pass is Active | Doral Fashion Week Magazine"
    plain = (
        f"Hi {name},\n\n"
        "Thank you for subscribing to Doral Fashion Week Magazine ($55 USD/year).\n"
        "Create your member password and download all editions (Editions 5–15) here:\n"
        f"{setup_url}\n\n"
        "— Doral Fashion Week Magazine"
    )
    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#0a0a0c;color:#f5f0e8;padding:24px;">
      <div style="max-width:580px;margin:0 auto;border:1px solid #d4af37;border-radius:14px;padding:28px;background:#121115;">
        <p style="font-size:11px;letter-spacing:3px;text-transform:uppercase;color:#d4af37;margin:0 0 10px;">DORAL FASHION WEEK MAGAZINE</p>
        <h2 style="margin:0 0 14px;color:#ffffff;">Welcome, {name}</h2>
        <p style="line-height:1.6;color:#d6d0c4;">
          Your <strong>Annual Digital Pass ($55 USD/year)</strong> is now active. Activate your password below to sign in and download every digital magazine edition directly to your computer.
        </p>
        <p style="margin:26px 0;text-align:center;">
          <a href="{setup_url}" style="display:inline-block;background:#d4af37;color:#0a0a0c;text-decoration:none;font-weight:bold;padding:14px 28px;border-radius:999px;">
            Activate Password &amp; Open Vault →
          </a>
        </p>
        <p style="font-size:12px;color:#8e8679;">
          Si el botón no abre, copia este enlace: {setup_url}
        </p>
      </div>
    </body></html>
    """
    _send_dfw_email(email, subject, plain, html)


def _sync_ghl_async(email: str, full_name: str, tags: List[str]) -> None:
    token = _cfg("GHL_IDOLJOSE_PRIVATE_TOKEN")
    loc_id = _cfg("GHL_IDOLJOSE_LOCATION_ID", "g24YqnAmmiDMXcQeY18r")
    if not (token and loc_id and email):
        return

    def _run():
        parts = (full_name or email.split("@")[0]).split(" ", 1)
        payload = {
            "locationId": loc_id,
            "firstName": parts[0] or "Suscriptor",
            "lastName": parts[1] if len(parts) > 1 else "",
            "email": email,
            "source": "doralfwmagazine.com · Stripe $55/año",
            "tags": tags,
        }
        req = urllib.request.Request(
            "https://services.leadconnectorhq.com/contacts/upsert",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
        )
        req.add_header("Authorization", f"Bearer {token}")
        req.add_header("Version", "2021-07-28")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=15):
                pass
        except Exception as exc:
            print(f"⚠️ [DFW-MAG GHL] Error sincronizando contacto {email}: {exc}", flush=True)

    threading.Thread(target=_run, daemon=True).start()


def _activate_subscriber_record(
    email: str,
    full_name: str = "",
    customer_id: str = "",
    subscription_id: str = "",
    period_end: int = 0,
    send_email: bool = False,
    plan_tag: str = "digital_55",
) -> sqlite3.Row:
    clean_em = _normalize_email(email)
    now = int(time.time())
    if not period_end:
        period_end = now + 366 * 24 * 3600

    with _db_conn() as conn:
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (clean_em,)).fetchone()
        is_new_activation = sub is None or sub["status"] != "active"
        if not sub:
            setup_tok = _b64url_encode(os.urandom(24))
            conn.execute(
                """
                INSERT INTO dfw_subscribers
                    (email, full_name, password_hash, stripe_customer_id, stripe_subscription_id,
                     status, current_period_end, setup_token, setup_token_exp, created_at, updated_at)
                VALUES (?, ?, '', ?, ?, 'active', ?, ?, ?, ?, ?)
                """,
                (
                    clean_em,
                    full_name.strip(),
                    customer_id,
                    subscription_id,
                    int(period_end),
                    setup_tok,
                    now + _SETUP_TOKEN_TTL_SEC,
                    now,
                    now,
                ),
            )
        else:
            new_name = (sub["full_name"] or "").strip() or full_name.strip()
            new_cust = customer_id or (sub["stripe_customer_id"] or "")
            new_sub = subscription_id or (sub["stripe_subscription_id"] or "")
            setup_tok = sub["setup_token"] or ""
            setup_exp = int(sub["setup_token_exp"] or 0)
            if not (sub["password_hash"] or ""):
                setup_tok = _b64url_encode(os.urandom(24))
                setup_exp = now + _SETUP_TOKEN_TTL_SEC
            conn.execute(
                """
                UPDATE dfw_subscribers
                SET full_name = ?, stripe_customer_id = ?, stripe_subscription_id = ?,
                    status = 'active', current_period_end = ?, setup_token = ?, setup_token_exp = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_name, new_cust, new_sub, int(period_end), setup_tok, setup_exp, now, sub["id"]),
            )
        conn.commit()
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (clean_em,)).fetchone()

    if is_new_activation and sub:
        tier_tag = "dfw-magazine-membresia-vip-99" if plan_tag == "vip_99" else "dfw-magazine-suscriptor-anual-55"
        _sync_ghl_async(
            clean_em,
            sub["full_name"] or "",
            ["sitio-doralfwmagazine", tier_tag, "pago-stripe-confirmado"],
        )
        if send_email and sub["setup_token"]:
            _send_welcome_email(clean_em, sub["full_name"] or "", sub["setup_token"])
    return sub


@app.options("/api/dfw-magazine/{rest:path}")
async def dfw_magazine_options(request: Request, rest: str = ""):
    return _json({"ok": True}, status_code=200, request=request)


@app.get("/api/dfw-magazine/catalog")
async def dfw_magazine_catalog(request: Request):
    demo_slug = _demo_free_slug()
    items = []
    for item in DFW_EDITIONS:
        copy = dict(item)
        copy["is_demo_free"] = bool(demo_slug and item["slug"] == demo_slug)
        copy["preview_pages"] = _PREVIEW_PAGES if item["available"] else 0
        if item["available"]:
            fpath = os.path.join(VAULT_DIR, f"{item['slug']}.pdf")
            copy["uploaded"] = os.path.isfile(fpath) and os.path.getsize(fpath) > 1024
            if copy["uploaded"]:
                copy["size_mb"] = round(os.path.getsize(fpath) / (1024 * 1024), 2)
        else:
            copy["uploaded"] = False
        items.append(copy)
    uploaded_count = sum(1 for x in items if x["uploaded"])
    return _json(
        {
            "ok": True,
            "plan": {"price_usd": 55, "interval": "year", "currency": "usd"},
            "demo_free_slug": demo_slug,
            "total_downloadable": len(_DOWNLOADABLE_SLUGS),
            "uploaded_count": uploaded_count,
            "editions": items,
        },
        request=request,
    )


@app.post("/api/dfw-magazine/admin/upload-chunk")
async def dfw_admin_upload_chunk(
    request: Request,
    slug: str = Query(...),
    chunk_index: int = Query(..., ge=0),
    total_chunks: int = Query(..., ge=1),
    sha256: Optional[str] = Query(None),
):
    _require_admin(request)
    final_path = _pdf_path(slug)
    if chunk_index >= total_chunks:
        raise HTTPException(status_code=400, detail="chunk_index out of range")
    body = await request.body()
    if len(body) > _MAX_CHUNK_BYTES:
        raise HTTPException(status_code=413, detail="Chunk exceeds 5MB limit")
    part_path = f"{final_path}.part"
    mode = "wb" if chunk_index == 0 else "ab"
    with open(part_path, mode) as fh:
        fh.write(body)
    if chunk_index == total_chunks - 1:
        h = hashlib.sha256()
        total_size = 0
        with open(part_path, "rb") as fh:
            first_bytes = fh.read(5)
            if first_bytes != b"%PDF-":
                try:
                    os.remove(part_path)
                except OSError:
                    pass
                raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF")
            h.update(first_bytes)
            total_size += len(first_bytes)
            while True:
                buf = fh.read(1024 * 1024)
                if not buf:
                    break
                h.update(buf)
                total_size += len(buf)
        digest = h.hexdigest()
        if sha256 and not hmac.compare_digest(digest.lower(), sha256.strip().lower()):
            try:
                os.remove(part_path)
            except OSError:
                pass
            raise HTTPException(status_code=400, detail="SHA-256 checksum mismatch")
        os.replace(part_path, final_path)
        return _json({"ok": True, "completed": True, "slug": slug, "bytes": total_size, "sha256": digest}, request=request)
    return _json({"ok": True, "completed": False, "slug": slug, "chunk_index": chunk_index}, request=request)


@app.post("/api/dfw-magazine/admin/subscribers")
async def dfw_admin_subscribers(request: Request):
    _require_admin(request)
    data = await request.json()
    action = str(data.get("action") or "upsert").strip().lower()
    email = _normalize_email(str(data.get("email") or ""))
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email required")
    now = int(time.time())
    with _db_conn() as conn:
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (email,)).fetchone()
        if action == "delete":
            if sub:
                conn.execute("DELETE FROM dfw_download_logs WHERE subscriber_id = ?", (sub["id"],))
                conn.execute("DELETE FROM dfw_subscribers WHERE id = ?", (sub["id"],))
                conn.commit()
            return _json({"ok": True, "deleted": email}, request=request)
        full_name = str(data.get("full_name") or "").strip()
        status_val = str(data.get("status") or "active").strip().lower()
        days = int(data.get("days") or 366)
        password = str(data.get("password") or "")
        period_end = now + days * 24 * 3600 if status_val == "active" else 0
        pw_hash = _hash_pw(password) if password else (sub["password_hash"] if sub else "")
        if not sub:
            conn.execute(
                """
                INSERT INTO dfw_subscribers
                    (email, full_name, password_hash, status, current_period_end, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (email, full_name, pw_hash, status_val, period_end, now, now),
            )
        else:
            conn.execute(
                """
                UPDATE dfw_subscribers
                SET full_name = ?, password_hash = ?, status = ?, current_period_end = ?, updated_at = ?
                WHERE id = ?
                """,
                (full_name or sub["full_name"] or "", pw_hash, status_val, period_end, now, sub["id"]),
            )
        conn.commit()
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (email,)).fetchone()
    return _json({"ok": True, "subscriber": _serialize_sub(sub)}, request=request)


@app.post("/api/dfw-magazine/admin/config")
async def dfw_admin_set_config(request: Request):
    _require_admin(request)
    data = await request.json()
    allowed_keys = {
        "DFW_STRIPE_SECRET_KEY",
        "DFW_STRIPE_WEBHOOK_SECRET",
        "DFW_STRIPE_PRICE_ID",
        "DFW_STRIPE_PAYMENT_LINK",
        "DFW_STRIPE_VIP_PRICE_ID",
        "DFW_STRIPE_VIP_PAYMENT_LINK",
        "DFW_SMTP_PASSWORD",
        "GHL_IDOLJOSE_PRIVATE_TOKEN",
        "GHL_IDOLJOSE_LOCATION_ID",
        "DFW_DEMO_FREE_SLUG",
    }
    updated = []
    for k in allowed_keys:
        if k in data and isinstance(data[k], str):
            val = data[k].strip()
            if k == "DFW_DEMO_FREE_SLUG" or val:
                _set_cfg(k, val)
                updated.append(k)
    return _json({"ok": True, "updated": updated}, request=request)


@app.get("/api/dfw-magazine/admin/config-status")
async def dfw_admin_config_status(request: Request):
    _require_admin(request)
    return _json(
        {
            "ok": True,
            "has_secret_key": bool(_cfg("DFW_STRIPE_SECRET_KEY")),
            "has_webhook_secret": bool(_cfg("DFW_STRIPE_WEBHOOK_SECRET")),
            "has_price_id": bool(_cfg("DFW_STRIPE_PRICE_ID")),
            "has_payment_link": bool(_cfg("DFW_STRIPE_PAYMENT_LINK")),
            "has_vip_price_id": bool(_cfg("DFW_STRIPE_VIP_PRICE_ID")),
            "has_vip_payment_link": bool(_cfg("DFW_STRIPE_VIP_PAYMENT_LINK")),
            "has_smtp_password": bool(_cfg("DFW_SMTP_PASSWORD")),
            "has_ghl_token": bool(_cfg("GHL_IDOLJOSE_PRIVATE_TOKEN")),
            "price_id": _cfg("DFW_STRIPE_PRICE_ID"),
            "payment_link": _cfg("DFW_STRIPE_PAYMENT_LINK"),
            "vip_price_id": _cfg("DFW_STRIPE_VIP_PRICE_ID"),
            "vip_payment_link": _cfg("DFW_STRIPE_VIP_PAYMENT_LINK"),
            "demo_free_slug": _demo_free_slug(),
        },
        request=request,
    )


@app.post("/api/dfw-magazine/auth/register")
async def dfw_auth_register(request: Request):
    data = await request.json()
    email = _normalize_email(str(data.get("email") or ""))
    full_name = str(data.get("full_name") or "").strip()
    password = str(data.get("password") or "")
    if not email or "@" not in email:
        return _json({"ok": False, "error": "Ingresa un correo electrónico válido."}, status_code=400, request=request)
    if len(password) < 6:
        return _json({"ok": False, "error": "La contraseña debe tener al menos 6 caracteres."}, status_code=400, request=request)
    ip = _client_ip(request)
    if _rate_limited(ip, "dfw-reg", max_hits=15, window_sec=600):
        return _json({"ok": False, "error": "Demasiados intentos. Intenta en unos minutos."}, status_code=429, request=request)

    now = int(time.time())
    pw_hash = _hash_pw(password)
    with _db_conn() as conn:
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (email,)).fetchone()
        if sub:
            if sub["password_hash"]:
                return _json({"ok": False, "error": "Este correo ya tiene una cuenta. Inicia sesión."}, status_code=409, request=request)
            conn.execute(
                "UPDATE dfw_subscribers SET password_hash = ?, full_name = ?, updated_at = ? WHERE id = ?",
                (pw_hash, full_name or sub["full_name"] or "", now, sub["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO dfw_subscribers (email, full_name, password_hash, status, current_period_end, created_at, updated_at) VALUES (?, ?, ?, 'inactive', 0, ?, ?)",
                (email, full_name, pw_hash, now, now),
            )
        conn.commit()
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (email,)).fetchone()
    return _json({"ok": True, "token": _issue_session_token(sub), "subscriber": _serialize_sub(sub)}, request=request)


@app.post("/api/dfw-magazine/auth/login")
async def dfw_auth_login(request: Request):
    data = await request.json()
    email = _normalize_email(str(data.get("email") or ""))
    password = str(data.get("password") or "")
    ip = _client_ip(request)
    if _rate_limited(ip, f"dfw-login:{email}", max_hits=10, window_sec=600):
        return _json({"ok": False, "error": "Demasiados intentos fallidos. Espera unos minutos."}, status_code=429, request=request)
    with _db_conn() as conn:
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (email,)).fetchone()
    if not sub or not sub["password_hash"] or not _verify_pw(password, sub["password_hash"]):
        return _json({"ok": False, "error": "Correo o contraseña incorrectos."}, status_code=401, request=request)
    return _json({"ok": True, "token": _issue_session_token(sub), "subscriber": _serialize_sub(sub)}, request=request)


@app.post("/api/dfw-magazine/auth/setup-password")
async def dfw_auth_setup_password(request: Request):
    data = await request.json()
    email = _normalize_email(str(data.get("email") or ""))
    setup_token = str(data.get("setup_token") or "").strip()
    session_id = str(data.get("session_id") or "").strip()
    password = str(data.get("password") or "")
    full_name = str(data.get("full_name") or "").strip()
    if len(password) < 6:
        return _json({"ok": False, "error": "La contraseña debe tener al menos 6 caracteres."}, status_code=400, request=request)

    sub = None
    with _db_conn() as conn:
        if setup_token:
            cand = conn.execute("SELECT * FROM dfw_subscribers WHERE setup_token = ?", (setup_token,)).fetchone()
            if cand and int(cand["setup_token_exp"] or 0) < int(time.time()):
                return _json({"ok": False, "error": "El enlace de activación expiró. Usa 'Olvidé mi contraseña'."}, status_code=400, request=request)
            if cand and (not email or cand["email"] == email):
                sub = cand

    if not sub and session_id and _cfg("DFW_STRIPE_SECRET_KEY"):
        sess = _stripe_request("GET", f"/v1/checkout/sessions/{urllib.parse.quote(session_id)}?expand[]=subscription")
        if sess.get("payment_status") in {"paid", "no_payment_required"}:
            cust_email = ((sess.get("customer_details") or {}).get("email") or sess.get("customer_email") or "").strip()
            cust_name = ((sess.get("customer_details") or {}).get("name") or "").strip()
            sub_obj = sess.get("subscription") if isinstance(sess.get("subscription"), dict) else {}
            sub_id = sub_obj.get("id") or (sess.get("subscription") if isinstance(sess.get("subscription"), str) else "")
            period_end = int(sub_obj.get("current_period_end") or 0)
            if cust_email:
                sub = _activate_subscriber_record(
                    email=cust_email,
                    full_name=cust_name or full_name,
                    customer_id=str(sess.get("customer") or ""),
                    subscription_id=str(sub_id or ""),
                    period_end=period_end,
                    send_email=False,
                )

    if not sub:
        return _json({"ok": False, "error": "Token o sesión de suscripción inválido."}, status_code=400, request=request)

    now = int(time.time())
    pw_hash = _hash_pw(password)
    with _db_conn() as conn:
        conn.execute(
            "UPDATE dfw_subscribers SET password_hash = ?, full_name = ?, setup_token = '', setup_token_exp = 0, updated_at = ? WHERE id = ?",
            (pw_hash, full_name or sub["full_name"] or "", now, sub["id"]),
        )
        conn.commit()
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE id = ?", (sub["id"],)).fetchone()
    return _json({"ok": True, "token": _issue_session_token(sub), "subscriber": _serialize_sub(sub)}, request=request)


@app.post("/api/dfw-magazine/auth/forgot-password")
async def dfw_auth_forgot_password(request: Request, background_tasks: BackgroundTasks):
    data = await request.json()
    email = _normalize_email(str(data.get("email") or ""))
    ip = _client_ip(request)
    if _rate_limited(ip, "dfw-forgot", max_hits=8, window_sec=600):
        return _json({"ok": False, "error": "Demasiadas solicitudes. Espera unos minutos."}, status_code=429, request=request)
    with _db_conn() as conn:
        sub = conn.execute("SELECT * FROM dfw_subscribers WHERE email = ?", (email,)).fetchone() if email else None
        if sub:
            tok = _b64url_encode(os.urandom(24))
            now = int(time.time())
            conn.execute(
                "UPDATE dfw_subscribers SET setup_token = ?, setup_token_exp = ?, updated_at = ? WHERE id = ?",
                (tok, now + 2 * 3600, now, sub["id"]),
            )
            conn.commit()
            reset_url = f"https://www.doralfwmagazine.com/login/?setup={urllib.parse.quote(tok)}&email={urllib.parse.quote(sub['email'])}"
            background_tasks.add_task(
                _send_dfw_email,
                sub["email"],
                "Reset Password | Doral Fashion Week Magazine",
                f"Reset your password here: {reset_url}",
                f'<p>Crea o restablece tu contraseña para acceder a la biblioteca digital:</p><p><a href="{reset_url}">{reset_url}</a></p>',
            )
    return _json({"ok": True, "message": "Si el correo existe en nuestra base, recibirás un enlace para crear tu contraseña."}, request=request)


@app.get("/api/dfw-magazine/me")
async def dfw_auth_me(request: Request):
    sub = _auth_subscriber(request)
    if not sub:
        return _json({"ok": False, "authenticated": False}, status_code=401, request=request)
    return _json({"ok": True, "authenticated": True, "subscriber": _serialize_sub(sub)}, request=request)


@app.post("/api/dfw-magazine/download-ticket/{slug}")
async def dfw_download_ticket(slug: str, request: Request):
    return _json(
        {
            "ok": False,
            "error": "Descarga de PDF deshabilitada. Las ediciones están disponibles únicamente en el lector editorial interactivo.",
        },
        status_code=403,
        request=request,
    )


@app.get("/api/dfw-magazine/download/{slug}")
async def dfw_download_pdf(slug: str, request: Request, ticket: Optional[str] = Query(None)):
    return _json(
        {
            "ok": False,
            "error": "Descarga de PDF deshabilitada. Las ediciones están disponibles únicamente en el lector editorial interactivo.",
        },
        status_code=403,
        request=request,
    )


@app.get("/api/dfw-magazine/reader/{slug}/meta")
async def dfw_reader_meta(slug: str, request: Request):
    edition = _EDITION_BY_SLUG.get(slug)
    if not edition or slug not in _DOWNLOADABLE_SLUGS:
        return _json({"ok": False, "error": "Edición no encontrada."}, status_code=404, request=request)
    meta = _edition_meta(slug)
    page_count = int(meta["page_count"])

    sub = _auth_subscriber(request)
    is_subscribed = _is_sub_active(sub)
    demo_slug = _demo_free_slug()
    is_demo_free = bool(demo_slug and slug == demo_slug)
    unlocked_pages = page_count if (is_subscribed or is_demo_free) else min(_PREVIEW_PAGES, page_count)

    read_token = _sign_token(
        {
            "purpose": "read",
            "slug": slug,
            "max_page": unlocked_pages,
            "sub_id": int(sub["id"]) if is_subscribed else 0,
            "exp": int(time.time()) + _READ_TOKEN_TTL_SEC,
        }
    )
    ed_copy = dict(edition)
    ed_copy["is_demo_free"] = is_demo_free
    ed_copy["preview_pages"] = _PREVIEW_PAGES
    return _json(
        {
            "ok": True,
            "slug": slug,
            "edition": ed_copy,
            "page_count": page_count,
            "aspect_ratio": meta["aspect_ratio"],
            "is_subscribed": is_subscribed,
            "is_demo_free": is_demo_free,
            "preview_pages": _PREVIEW_PAGES,
            "unlocked_pages": unlocked_pages,
            "read_token": read_token,
            "expires_in": _READ_TOKEN_TTL_SEC,
        },
        request=request,
    )


@app.get("/api/dfw-magazine/reader/{slug}/page/{page_num}")
async def dfw_reader_page(
    slug: str,
    page_num: int,
    request: Request,
    q: str = Query("view"),
    rt: str = Query(""),
):
    if slug not in _DOWNLOADABLE_SLUGS:
        return _json({"ok": False, "error": "Edition not found"}, status_code=404, request=request)
    if q not in _QUALITY_CFG:
        return _json({"ok": False, "error": "Invalid quality"}, status_code=400, request=request)
    payload = _verify_token(rt, "read")
    if not payload or payload.get("slug") != slug:
        return _json({"ok": False, "error": "Read token expired or invalid"}, status_code=401, request=request)
    meta = _edition_meta(slug)
    if page_num < 1 or page_num > int(meta["page_count"]):
        return _json({"ok": False, "error": "Page out of range"}, status_code=404, request=request)
    if page_num > int(payload.get("max_page") or 0):
        return _json(
            {"ok": False, "error": "Subscription required to read beyond preview pages."},
            status_code=403,
            request=request,
        )
    sub_id = int(payload.get("sub_id") or 0)
    if sub_id > 0:
        with _db_conn() as conn:
            sub = conn.execute("SELECT * FROM dfw_subscribers WHERE id = ?", (sub_id,)).fetchone()
        if not _is_sub_active(sub):
            return _json({"ok": False, "error": "Subscription inactive"}, status_code=403, request=request)

    out_path = _ensure_rendered_page(slug, page_num, q)
    headers = {
        "Cache-Control": "private, max-age=300",
        "Content-Disposition": "inline",
        "X-Robots-Tag": "noindex, nofollow",
        "X-Content-Type-Options": "nosniff",
        **_cors_headers(request),
    }
    return FileResponse(path=out_path, media_type="image/webp", headers=headers)


@app.post("/api/dfw-magazine/checkout")
async def dfw_create_checkout(request: Request):
    try:
        data = await request.json()
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    sub = _auth_subscriber(request)
    email = _normalize_email(str(data.get("email") or (sub["email"] if sub else "") or ""))
    plan = str(data.get("plan") or "digital").strip().lower()
    is_vip = plan == "vip"

    sk = _cfg("DFW_STRIPE_SECRET_KEY")
    has_valid_sk = sk.startswith(("sk_", "rk_"))
    price_id = _cfg("DFW_STRIPE_VIP_PRICE_ID") if is_vip else _cfg("DFW_STRIPE_PRICE_ID")
    payment_link = _cfg("DFW_STRIPE_VIP_PAYMENT_LINK") if is_vip else _cfg("DFW_STRIPE_PAYMENT_LINK")
    plan_meta = "vip_99" if is_vip else "digital_55"

    if has_valid_sk and price_id:
        params: Dict[str, str] = {
            "mode": "subscription",
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": "1",
            "allow_promotion_codes": "true",
            "success_url": "https://www.doralfwmagazine.com/login/?subscribed=1&session_id={CHECKOUT_SESSION_ID}",
            "cancel_url": "https://www.doralfwmagazine.com/?checkout=canceled",
            "metadata[source]": "doralfwmagazine",
            "metadata[plan]": plan_meta,
            "subscription_data[metadata][source]": "doralfwmagazine",
            "subscription_data[metadata][plan]": plan_meta,
        }
        if sub and sub["stripe_customer_id"]:
            params["customer"] = sub["stripe_customer_id"]
        elif email and "@" in email:
            params["customer_email"] = email
        sess = _stripe_request("POST", "/v1/checkout/sessions", params)
        return _json({"ok": True, "url": sess.get("url"), "session_id": sess.get("id"), "plan": plan_meta}, request=request)

    if payment_link:
        url = payment_link
        if email and "@" in email:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}prefilled_email={urllib.parse.quote(email)}"
        return _json({"ok": True, "url": url, "mode": "payment_link", "plan": plan_meta}, request=request)

    return _json(
        {"ok": False, "error": "El enlace de Stripe aún está completando configuración."},
        status_code=503,
        request=request,
    )


@app.post("/api/dfw-magazine/verify-session")
async def dfw_verify_session(request: Request):
    data = await request.json()
    session_id = str(data.get("session_id") or "").strip()
    if not session_id.startswith("cs_"):
        return _json({"ok": False, "error": "Identificador de sesión Stripe inválido."}, status_code=400, request=request)
    if not _cfg("DFW_STRIPE_SECRET_KEY"):
        return _json({"ok": False, "error": "Verificación automática pendiente de llave Stripe en servidor."}, status_code=503, request=request)

    sess = _stripe_request("GET", f"/v1/checkout/sessions/{urllib.parse.quote(session_id)}?expand[]=subscription")
    if sess.get("payment_status") not in {"paid", "no_payment_required"}:
        return _json({"ok": False, "paid": False, "status": sess.get("payment_status")}, status_code=402, request=request)

    cust_email = ((sess.get("customer_details") or {}).get("email") or sess.get("customer_email") or "").strip()
    cust_name = ((sess.get("customer_details") or {}).get("name") or "").strip()
    sub_obj = sess.get("subscription") if isinstance(sess.get("subscription"), dict) else {}
    sub_id = sub_obj.get("id") or (sess.get("subscription") if isinstance(sess.get("subscription"), str) else "")
    period_end = int(sub_obj.get("current_period_end") or 0)
    if not cust_email:
        return _json({"ok": False, "error": "No se encontró correo en la sesión de pago."}, status_code=400, request=request)

    meta_plan = str(((sess.get("metadata") or {}).get("plan")) or "").strip()
    amt = int(sess.get("amount_total") or 0)
    plan_tag = "vip_99" if (meta_plan == "vip_99" or amt >= 9900) else "digital_55"

    sub = _activate_subscriber_record(
        email=cust_email,
        full_name=cust_name,
        customer_id=str(sess.get("customer") or ""),
        subscription_id=str(sub_id or ""),
        period_end=period_end,
        send_email=True,
        plan_tag=plan_tag,
    )
    resp: Dict[str, Any] = {"ok": True, "paid": True, "subscriber": _serialize_sub(sub)}
    if sub["password_hash"]:
        resp["token"] = _issue_session_token(sub)
    else:
        resp["setup_token"] = sub["setup_token"]
    return _json(resp, request=request)


@app.post("/api/dfw-magazine/billing-portal")
async def dfw_billing_portal(request: Request):
    sub = _auth_subscriber(request)
    if not sub:
        return _json({"ok": False, "error": "Inicia sesión primero."}, status_code=401, request=request)
    if not sub["stripe_customer_id"]:
        return _json({"ok": False, "error": "Cuenta sin suscripción Stripe vinculada aún."}, status_code=400, request=request)
    portal = _stripe_request(
        "POST",
        "/v1/billing_portal/sessions",
        {"customer": sub["stripe_customer_id"], "return_url": "https://www.doralfwmagazine.com/library/"},
    )
    return _json({"ok": True, "url": portal.get("url")}, request=request)


def _verify_stripe_sig(payload: bytes, sig_header: str, secret: str) -> bool:
    if not (payload and sig_header and secret):
        return False
    parts: Dict[str, List[str]] = {}
    for item in sig_header.split(","):
        if "=" in item:
            k, v = item.strip().split("=", 1)
            parts.setdefault(k, []).append(v)
    ts_list = parts.get("t") or []
    v1_list = parts.get("v1") or []
    if not ts_list or not v1_list:
        return False
    try:
        ts = int(ts_list[0])
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > 300:
        return False
    signed = f"{ts}.".encode("ascii") + payload
    expected = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, cand) for cand in v1_list)


@app.post("/api/dfw-magazine/stripe-webhook")
async def dfw_stripe_webhook(request: Request):
    raw = await request.body()
    whsec = _cfg("DFW_STRIPE_WEBHOOK_SECRET")
    sig_header = (request.headers.get("Stripe-Signature") or "").strip()
    if not whsec:
        raise HTTPException(status_code=503, detail="Webhook secret not configured")
    if not _verify_stripe_sig(raw, sig_header, whsec):
        raise HTTPException(status_code=400, detail="Invalid Stripe signature")

    event = json.loads(raw.decode("utf-8"))
    etype = event.get("type") or ""
    obj = (event.get("data") or {}).get("object") or {}

    if etype == "checkout.session.completed":
        if obj.get("payment_status") in {"paid", "no_payment_required"}:
            cust_email = ((obj.get("customer_details") or {}).get("email") or obj.get("customer_email") or "").strip()
            cust_name = ((obj.get("customer_details") or {}).get("name") or "").strip()
            meta_plan = str(((obj.get("metadata") or {}).get("plan")) or "").strip()
            amt = int(obj.get("amount_total") or 0)
            plan_tag = "vip_99" if (meta_plan == "vip_99" or amt >= 9900) else "digital_55"
            if cust_email:
                _activate_subscriber_record(
                    email=cust_email,
                    full_name=cust_name,
                    customer_id=str(obj.get("customer") or ""),
                    subscription_id=str(obj.get("subscription") or ""),
                    period_end=int(time.time()) + 366 * 24 * 3600,
                    send_email=True,
                    plan_tag=plan_tag,
                )
    elif etype == "invoice.paid":
        sub_id = str(obj.get("subscription") or "")
        cust_id = str(obj.get("customer") or "")
        cust_email = str(obj.get("customer_email") or "").strip()
        period_end = 0
        lines = ((obj.get("lines") or {}).get("data") or [])
        if lines and isinstance(lines[0], dict):
            period_end = int(((lines[0].get("period") or {}).get("end")) or 0)
        with _db_conn() as conn:
            sub = None
            if sub_id:
                sub = conn.execute("SELECT * FROM dfw_subscribers WHERE stripe_subscription_id = ?", (sub_id,)).fetchone()
            if not sub and cust_id:
                sub = conn.execute("SELECT * FROM dfw_subscribers WHERE stripe_customer_id = ?", (cust_id,)).fetchone()
            if sub:
                conn.execute(
                    "UPDATE dfw_subscribers SET status = 'active', current_period_end = ?, updated_at = ? WHERE id = ?",
                    (period_end or sub["current_period_end"], int(time.time()), sub["id"]),
                )
                conn.commit()
            elif cust_email:
                _activate_subscriber_record(
                    email=cust_email,
                    customer_id=cust_id,
                    subscription_id=sub_id,
                    period_end=period_end,
                    send_email=True,
                )
    elif etype in {"customer.subscription.updated", "customer.subscription.deleted", "invoice.payment_failed"}:
        sub_id = str(obj.get("subscription") or obj.get("id") or "")
        cust_id = str(obj.get("customer") or "")
        with _db_conn() as conn:
            sub = None
            if sub_id:
                sub = conn.execute("SELECT * FROM dfw_subscribers WHERE stripe_subscription_id = ?", (sub_id,)).fetchone()
            if not sub and cust_id:
                sub = conn.execute("SELECT * FROM dfw_subscribers WHERE stripe_customer_id = ?", (cust_id,)).fetchone()
            if sub:
                if etype == "customer.subscription.deleted":
                    new_st = "canceled"
                elif etype == "invoice.payment_failed":
                    new_st = "past_due"
                else:
                    st = str(obj.get("status") or "").lower()
                    new_st = "active" if st in {"active", "trialing"} else (st or "inactive")
                new_end = int(obj.get("current_period_end") or sub["current_period_end"] or 0)
                conn.execute(
                    "UPDATE dfw_subscribers SET status = ?, current_period_end = ?, updated_at = ? WHERE id = ?",
                    (new_st, new_end, int(time.time()), sub["id"]),
                )
                conn.commit()

    return {"received": True, "type": etype}


_MAGAZINE_REDIRECT_MAP: Dict[str, str] = {
    "5": "ed05",
    "6": "ed06",
    "7": "ed07",
    "8": "ed08",
    "9": "ed09",
    "10": "ed10",
    "11": "ed11",
    "12": "ed12",
    "13": "ed13",
    "14": "ed14-sthefany",
    "15": "ed15-luiseth",
}


@app.post("/api/dfw-magazine/contact")
async def dfw_contact_submit(request: Request, background_tasks: BackgroundTasks):
    try:
        data = await request.json()
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    ip = _client_ip(request)
    if _rate_limited(ip, "dfw-contact", max_hits=10, window_sec=600):
        return _json({"ok": False, "error": "Demasiados mensajes. Intenta en unos minutos."}, status_code=429, request=request)

    full_name = str(data.get("full_name") or "").strip()[:120]
    email = _normalize_email(str(data.get("email") or ""))
    phone = str(data.get("phone") or "").strip()[:40]
    topic = str(data.get("topic") or "general").strip().lower()[:40]
    message = str(data.get("message") or "").strip()[:2000]

    if not full_name or not email or "@" not in email or not message:
        return _json({"ok": False, "error": "Completa nombre, correo válido y mensaje."}, status_code=400, request=request)

    clean_topic = "".join(c if c.isalnum() or c in "-_" else "-" for c in topic) or "general"
    _sync_ghl_async(
        email,
        full_name,
        ["sitio-doralfwmagazine", "form-dfw-magazine-contacto", f"tema-{clean_topic}"],
    )

    desk_email = _cfg("DFW_SMTP_USER", "info@doralfwmagazine.com") or "info@doralfwmagazine.com"
    subj = f"[DFW Magazine Contact] {full_name} ({clean_topic})"
    plain = f"Name: {full_name}\nEmail: {email}\nPhone: {phone or 'N/A'}\nTopic: {clean_topic}\n\nMessage:\n{message}"
    html = (
        f"<h3>Nuevo mensaje desde doralfwmagazine.com/contact</h3>"
        f"<p><strong>Nombre:</strong> {full_name}<br>"
        f"<strong>Email:</strong> {email}<br>"
        f"<strong>Teléfono:</strong> {phone or 'N/A'}<br>"
        f"<strong>Tema:</strong> {clean_topic}</p>"
        f"<p><strong>Mensaje:</strong><br>{message.replace(chr(10), '<br>')}</p>"
    )
    background_tasks.add_task(_send_dfw_email, desk_email, subj, plain, html)
    return _json({"ok": True}, request=request)


@app.api_route("/magazine", methods=["GET", "HEAD"])
@app.api_route("/magazine/", methods=["GET", "HEAD"])
async def redirect_magazine_root():
    return RedirectResponse(url="/#editions", status_code=302)


@app.api_route("/magazine/{num}", methods=["GET", "HEAD"])
@app.api_route("/magazine/{num}/", methods=["GET", "HEAD"])
async def redirect_magazine_issue(num: str):
    slug = _MAGAZINE_REDIRECT_MAP.get((num or "").strip())
    if slug:
        return RedirectResponse(url=f"/reader/?ed={slug}", status_code=302)
    return RedirectResponse(url="/#editions", status_code=302)


@app.post("/api/dfw-magazine/print-waitlist")
async def dfw_print_waitlist_submit(request: Request, background_tasks: BackgroundTasks):
    try:
        data = await request.json()
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    ip = _client_ip(request)
    if _rate_limited(ip, "dfw-print-waitlist", max_hits=10, window_sec=600):
        return _json({"ok": False, "error": "Demasiados envíos. Intenta en unos minutos."}, status_code=429, request=request)

    full_name = str(data.get("full_name") or "").strip()[:120]
    email = _normalize_email(str(data.get("email") or ""))
    phone = str(data.get("phone") or "").strip()[:40]
    city = str(data.get("city") or "").strip()[:100]
    is_vip = 1 if data.get("is_vip") else 0
    notes = str(data.get("notes") or "").strip()[:1000]

    if not full_name or not email or "@" not in email:
        return _json({"ok": False, "error": "Ingresa tu nombre completo y un correo válido."}, status_code=400, request=request)

    now = int(time.time())
    with _db_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO dfw_print_waitlist (full_name, email, phone, city, is_vip, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (full_name, email, phone, city, is_vip, notes, now),
        )
        row_id = int(cur.lastrowid or 0)
        conn.commit()

    tags = ["sitio-doralfwmagazine", "form-dfw-revista-impresa-waitlist", "interes-revista-fisica-mensual"]
    if is_vip:
        tags.append("vip-30-off-interes")
    _sync_ghl_async(email, full_name, tags)

    desk_email = _cfg("DFW_SMTP_USER", "info@doralfwmagazine.com") or "info@doralfwmagazine.com"
    subj = f"[DFW Print Waitlist] {full_name} ({'VIP 30% OFF' if is_vip else '$55/mes'})"
    plain = (
        f"Interesado en Revista Impresa Mensual ($55/mes + envío):\n"
        f"Nombre: {full_name}\nEmail: {email}\nTeléfono: {phone or 'N/A'}\n"
        f"Ciudad/Estado: {city or 'N/A'}\nVIP 30% OFF: {'Sí' if is_vip else 'No'}\nNotas: {notes or 'N/A'}\n"
    )
    html = (
        f"<h3>Nuevo registro en Lista de Espera — Revista Impresa Mensual</h3>"
        f"<p><strong>Nombre:</strong> {full_name}<br>"
        f"<strong>Email:</strong> {email}<br>"
        f"<strong>Teléfono / WhatsApp:</strong> {phone or 'N/A'}<br>"
        f"<strong>Ciudad / Estado:</strong> {city or 'N/A'}<br>"
        f"<strong>Aplica 30% OFF VIP:</strong> {'Sí' if is_vip else 'No'}<br>"
        f"<strong>Notas:</strong> {notes or 'N/A'}</p>"
    )
    background_tasks.add_task(_send_dfw_email, desk_email, subj, plain, html)
    return _json({"ok": True, "id": row_id}, request=request)


@app.api_route("/cookies", methods=["GET", "HEAD"])
@app.api_route("/cookies/", methods=["GET", "HEAD"])
async def redirect_cookies_privacy():
    return RedirectResponse(url="/privacy/", status_code=302)


@app.api_route("/purchase/physical", methods=["GET", "HEAD"])
@app.api_route("/purchase/physical/", methods=["GET", "HEAD"])
async def redirect_purchase_physical():
    return RedirectResponse(url="/#print-magazine", status_code=302)


@app.api_route("/{full_path:path}", methods=["GET", "HEAD"])
async def serve_static(full_path: str):
    rel = urllib.parse.unquote(full_path or "").lstrip("/")
    if not rel:
        target = APP_DIR / "index.html"
    else:
        cand = (APP_DIR / rel).resolve()
        if APP_DIR.resolve() not in cand.parents and cand != APP_DIR.resolve():
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        if cand.is_dir():
            target = cand / "index.html"
        elif cand.is_file():
            target = cand
        elif (APP_DIR / f"{rel}.html").is_file():
            target = (APP_DIR / f"{rel}.html").resolve()
        else:
            return Response(status_code=404)

    if not target.is_file():
        return Response(status_code=404)

    low_name = target.name.lower()
    if low_name.endswith(_BLOCKED_EXTS):
        return Response(status_code=404)

    mime, _ = mimetypes.guess_type(str(target))
    if not mime:
        if low_name.endswith(".webp"):
            mime = "image/webp"
        elif low_name.endswith(".woff2"):
            mime = "font/woff2"
        elif low_name.endswith(".otf"):
            mime = "font/otf"
        else:
            mime = "application/octet-stream"
    return FileResponse(path=str(target), media_type=mime)
