"""Web API for the chat page. Start it with:  python app.py"""
import base64
import binascii
import logging
import os
import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from gst import law, recon
from gst.chat import Chat
from gst.rules import RATES
from gst.web import saved_rates

PAGE = Path(__file__).resolve().parent.parent / "web" / "index.html"
MAX_SESSIONS = 200

app = FastAPI(title="Recon.ai")
hosts = ["localhost", "127.0.0.1", "testserver"]
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):  # set by Render
    hosts.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)


@app.middleware("http")
async def require_password(request, call_next):
    """When APP_PASSWORD is set, the browser asks for it. Any user name works."""
    password = os.environ.get("APP_PASSWORD")
    if password and request.url.path != "/health":
        try:
            scheme, encoded = request.headers.get("authorization", "").split(" ", 1)
            given = base64.b64decode(encoded).decode().split(":", 1)[1]
        except (ValueError, IndexError):
            scheme, given = "", ""
        if scheme.lower() != "basic" or not secrets.compare_digest(given.encode(), password.encode()):
            return Response("Password required.", 401, {"WWW-Authenticate": 'Basic realm="Recon.ai"'})
    return await call_next(request)


@app.get("/health")
def health():
    return {"ok": True}

sessions = OrderedDict()  # session id -> Chat, kept in memory only


class Message(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/rates")
def rates():
    confirmed = [{"label": row["item"], "rate": row["rate"], "from": row["confirmed_on"],
                  "source": "Web result confirmed by you", "checked_on": row["confirmed_on"],
                  "checked_against": "web pages"} for row in saved_rates()]
    return RATES + confirmed


@app.post("/api/chat")
def chat(body: Message):
    conversation = sessions.setdefault(body.session_id, Chat())
    sessions.move_to_end(body.session_id)
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    try:
        return {"answer": conversation.reply(body.message.strip())}
    except Exception:
        logging.exception("chat failed")
        raise HTTPException(503, "Could not reach Mistral. See the server log for the reason.")


class Upload(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    data: str = Field(max_length=11_500_000)  # base64, about 8 MB of file


class Files(BaseModel):
    register_file: Upload = Field(alias="register")
    statement: Upload


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@app.get("/tools.js")
def tools():
    return FileResponse(PAGE.with_name("tools.js"), media_type="text/javascript")


@app.post("/api/reconcile")
def reconcile(body: Files):
    warnings = []
    try:
        records = [recon.load(f.name, base64.b64decode(f.data, validate=True), warnings)
                   for f in (body.register_file, body.statement)]
    except binascii.Error:
        raise HTTPException(400, "The upload was damaged. Try again.")
    except recon.FileError as error:
        raise HTTPException(400, str(error))
    return recon.reconcile(*records) | {"warnings": warnings}


def run_law(task):
    try:
        return task()
    except FileNotFoundError:
        raise HTTPException(404, "No law documents found. Put PDFs in knowledge_base/law and restart.")
    except Exception:
        logging.exception("law search failed")
        raise HTTPException(503, "Could not answer. See the server window for the reason.")


@app.post("/api/law")
def search_law(body: Question):
    return run_law(lambda: {"passages": law.find(body.question.strip())})


@app.post("/api/law/summary")
def summarise_law(body: Question):
    return run_law(lambda: {"answer": law.summarise(body.question.strip())})


@app.get("/law/{name}")
def law_file(name: str):
    files = {path.name: path for path in law.FOLDER.glob("*.pdf")}  # only files in that folder
    if name not in files:
        raise HTTPException(404, "No such document.")
    return FileResponse(files[name], media_type="application/pdf")
