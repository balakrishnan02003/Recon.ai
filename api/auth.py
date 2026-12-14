"""Google sign-in, the shared password, and the daily limit per person.

Google sign-in is on when GOOGLE_CLIENT_ID is set. Otherwise APP_PASSWORD is
used if set, and with neither the app is open (running on your own computer).
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
import urllib.parse
import urllib.request
from datetime import date

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

GOOGLE_PAGE = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
COOKIE, STATE = "recon_user", "recon_state"
WEEK = 7 * 24 * 3600
PUBLIC = {"/health", "/favicon.svg", "/privacy", "/login", "/auth/start", "/auth/callback", "/logout"}

router = APIRouter()
used = {}  # (email, day) -> questions asked; resets when the server restarts


def client_id():
    return os.environ.get("GOOGLE_CLIENT_ID")


if client_id() and not os.environ.get("GOOGLE_CLIENT_SECRET"):
    raise RuntimeError("GOOGLE_CLIENT_ID is set but GOOGLE_CLIENT_SECRET is missing.")


def signature(body):
    key = hashlib.sha256(b"recon-cookie:" + os.environ["GOOGLE_CLIENT_SECRET"].encode()).digest()
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()


def sign(email, now=None):
    body = base64.urlsafe_b64encode(json.dumps([email, (now or time.time()) + WEEK]).encode()).decode()
    return f"{body}.{signature(body)}"


def read(cookie):
    """The email in a cookie we signed and that has not expired, else ''."""
    body, _, mac = (cookie or "").partition(".")
    if not body or not hmac.compare_digest(mac.encode(), signature(body).encode()):
        return ""
    email, expires = json.loads(base64.urlsafe_b64decode(body))
    return email if expires > time.time() else ""


def site(request):
    host = os.environ.get("RENDER_EXTERNAL_HOSTNAME")  # Render serves https behind a proxy
    return f"https://{host}" if host else str(request.base_url).rstrip("/")


def cookie(response, request, name, value, seconds):
    response.set_cookie(name, value, max_age=seconds, httponly=True, samesite="lax",
                        secure=site(request).startswith("https"))


def password_ok(request):
    password = os.environ.get("APP_PASSWORD")
    if not password:
        return True
    try:
        scheme, encoded = request.headers.get("authorization", "").split(" ", 1)
        given = base64.b64decode(encoded).decode().split(":", 1)[1]
    except (ValueError, IndexError):
        return False
    return scheme.lower() == "basic" and secrets.compare_digest(given.encode(), password.encode())


async def guard(request, call_next):
    request.state.user = ""
    path = request.url.path
    if client_id():
        if path not in PUBLIC:
            request.state.user = read(request.cookies.get(COOKIE))
            if not request.state.user:
                if path.startswith("/api/"):
                    return JSONResponse({"detail": "Sign in again."}, 401)
                return RedirectResponse("/login", 303)
    elif path != "/health" and not password_ok(request):
        return Response("Password required.", 401, {"WWW-Authenticate": 'Basic realm="Recon.ai"'})
    return await call_next(request)


def count_question(user):
    """Protects the Mistral credit. Only applies to signed-in users."""
    if not user:
        return
    today = date.today()
    for key in [k for k in used if k[1] != today]:
        del used[key]
    limit = int(os.environ.get("DAILY_LIMIT", "50"))
    if used.get((user, today), 0) >= limit:
        raise HTTPException(429, f"You have used today's {limit} questions. Try again tomorrow.")
    used[(user, today)] = used.get((user, today), 0) + 1


LOGIN = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign in - Recon.ai</title>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<style>
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #0a2b25;
         color: #1c2b27; font: 15px/1.55 "Segoe UI", system-ui, sans-serif; }
  main { background: #fffdf8; border-top: 4px solid #e08a1e; border-radius: 12px; padding: 32px; max-width: 340px; margin: 16px; }
  h1 { margin: 0 0 4px; font: 400 30px Georgia, serif; color: #0f3d34; }
  a { display: block; margin: 20px 0 14px; padding: 11px; border-radius: 8px; background: #0f3d34;
      color: #fff; font-weight: 600; text-align: center; text-decoration: none; }
  small { color: #7a746a; }
  a.plain { display: inline; padding: 0; background: none; color: #0f3d34; font-weight: 400; text-decoration: underline; }
</style></head><body><main>
  <h1>Recon.ai</h1><p>Your GST desk.</p>
  <a href="/auth/start">Sign in with Google</a>
  <small>Only your email address is read. It is used to apply your daily limit and keep your confirmed rates.</small>
  <p><small>Recon.ai answers GST questions, reconciles purchase records with GSTR-2B and searches GST law. <a class="plain" href="/privacy">Privacy policy</a></small></p>
</main></body></html>"""


PRIVACY = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Privacy policy - Recon.ai</title>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<style>
  body { max-width: 640px; margin: 0 auto; padding: 32px 20px; background: #f5f1e8; color: #1c2b27;
         font: 15px/1.6 "Segoe UI", system-ui, sans-serif; }
  h1, h2 { font-family: Georgia, serif; font-weight: 400; color: #0f3d34; }
</style></head><body>
  <h1>Privacy policy</h1>
  <p>Recon.ai is a student prototype. Please do not enter real client information.</p>
  <h2>What is read and kept</h2>
  <ul>
    <li>From Google sign-in: your email address only. It is held in a cookie for 7 days and used for your daily question limit.</li>
    <li>Web rates you confirm are saved with your email until the server restarts.</li>
    <li>Chats are kept in the server's memory and are lost when it restarts.</li>
    <li>Uploaded files are used for that reconciliation only and are not saved.</li>
  </ul>
  <h2>Who else receives data</h2>
  <ul>
    <li>Render hosts the site and records requests in its logs.</li>
    <li>Your questions are sent to a language model service (Groq or Mistral).</li>
    <li>For web lookups, the name of the item is sent to a search engine.</li>
  </ul>
  <p>Your email address is not sold or shared for advertising. To ask for your data to be removed, open an issue at
  <a href="https://github.com/balakrishnan02003/Recon.ai">github.com/balakrishnan02003/Recon.ai</a>.</p>
  <p><a href="/login">Back to sign in</a></p>
</body></html>"""


@router.get("/privacy")
def privacy():
    return HTMLResponse(PRIVACY)


@router.get("/login")
def login():
    return HTMLResponse(LOGIN)


@router.get("/auth/start")
def start(request: Request):
    if not client_id():
        return RedirectResponse("/", 303)
    state = secrets.token_urlsafe(24)
    query = urllib.parse.urlencode({
        "client_id": client_id(), "redirect_uri": site(request) + "/auth/callback",
        "response_type": "code", "scope": "openid email", "state": state})
    response = RedirectResponse(f"{GOOGLE_PAGE}?{query}", 303)
    cookie(response, request, STATE, state, 600)
    return response


def exchange(code, redirect_uri):
    """Trade the code for the signed-in person's details, straight from Google over HTTPS."""
    body = urllib.parse.urlencode({
        "code": code, "client_id": client_id(), "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "redirect_uri": redirect_uri, "grant_type": "authorization_code"}).encode()
    with urllib.request.urlopen(urllib.request.Request(GOOGLE_TOKEN, body), timeout=20) as response:
        token = json.load(response)["id_token"]
    middle = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(middle + "=" * (-len(middle) % 4)))


@router.get("/auth/callback")
def callback(request: Request, code: str = "", state: str = ""):
    expected = request.cookies.get(STATE, "")
    if not (client_id() and code and expected and secrets.compare_digest(state.encode(), expected.encode())):
        return RedirectResponse("/login", 303)
    try:
        person = exchange(code, site(request) + "/auth/callback")
    except Exception:
        logging.exception("Google sign-in failed")
        raise HTTPException(503, "Google sign-in failed. See the server log for the reason.")
    if not (person.get("aud") == client_id()
            and person.get("iss") in ("https://accounts.google.com", "accounts.google.com")
            and person.get("exp", 0) > time.time() and person.get("email_verified")):
        raise HTTPException(403, "Google could not confirm this account.")
    response = RedirectResponse("/", 303)
    cookie(response, request, COOKIE, sign(person["email"].lower()), WEEK)
    response.delete_cookie(STATE)
    return response


@router.get("/logout")
def logout():
    response = RedirectResponse("/login", 303)
    response.delete_cookie(COOKIE)
    return response
