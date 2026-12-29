"""Run with uv run --extra demo indic-rlvr. One server process keeps games in memory."""

import base64
import io
import os
import threading
import time
import wave
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import LANGUAGES, ProviderError, Sarvam
from .game import MAPS, Game
from .population import Language
from .world import Record

load_dotenv(Path.cwd() / ".env")
games = {}
guard = threading.Lock()
live_used = 0
limit = int(os.getenv("LIVE_TURN_LIMIT", "60"))
api_key = os.getenv("SARVAM_API_KEY", "").strip()


@asynccontextmanager
async def lifespan(app):
    app.state.provider = Sarvam(api_key) if api_key else None
    yield
    if app.state.provider:
        app.state.provider.close()


app = FastAPI(title="Indic-RLVR", lifespan=lifespan, docs_url=None, redoc_url=None)


class Start(Record):
    map: str = "Mohalla"
    seed: int = Field(default=42, ge=0, le=999999)
    language: Language = "en-IN"


class Action(Record):
    action: Literal["move", "ask", "deliver", "finish"]
    target: str = Field(default="", max_length=80)
    text: str = Field(default="", max_length=500)
    audio: str = Field(default="", max_length=900000)
    live: bool = False
    request_id: str = Field(default_factory=lambda: uuid4().hex, max_length=80, min_length=1)


def decode_audio(encoded):
    try:
        data = base64.b64decode(encoded, validate=True)
        with wave.open(io.BytesIO(data), "rb") as wav:
            if (
                wav.getnchannels() != 1
                or wav.getsampwidth() != 2
                or wav.getframerate() != 16000
                or not 1000 <= wav.getnframes() <= 320000
            ):
                raise ValueError
            if len(wav.readframes(wav.getnframes())) != 2 * wav.getnframes():
                raise ValueError
        return data
    except (wave.Error, ValueError, EOFError) as exc:
        raise ValueError("Use 16 kHz mono PCM16 WAV up to 20 seconds.") from exc


@app.get("/api/options")
def options():
    return dict(
        languages=LANGUAGES,
        maps={k: v[-1] for k, v in MAPS.items()},
        live=bool(app.state.provider and live_used < limit),
    )


@app.post("/api/start")
def start(req: Start):
    if req.map not in MAPS:
        raise HTTPException(400, "Unknown map")
    game = Game(req.map, req.seed, req.language, app.state.provider)
    game.manager.natural_speech = os.getenv("NATURAL_SPEECH", "1") != "0"
    key = uuid4().hex
    with guard:
        for old in list(games):
            if time.monotonic() - games[old].updated > 1800 and not games[old].lock.locked():
                del games[old]
        if len(games) >= 100:
            raise HTTPException(429, "Demo full. Try again later.")
        games[key] = game
    return dict(game=key, **game.snapshot())


@app.post("/api/play/{key}")
def play(key: str, req: Action):
    global live_used
    game = games.get(key)
    if not game or time.monotonic() - game.updated > 1800:
        raise HTTPException(404, "Session expired. Start a new delivery.")
    with game.lock:
        game.updated = time.monotonic()
        if req.request_id == getattr(game, "last_request", None):
            return game.last_response
        if game.done:
            raise HTTPException(409, "This delivery is over.")
        extra = {}
        try:
            if req.action == "move":
                game.move(req.target)
            elif req.action == "deliver":
                game.won = game.at == game.order.location
                game.done = game.won
                if not game.won:
                    extra["notice"] = "Wrong address. Try asking another local."
            elif req.action == "finish":
                game.done = True
            else:
                if len(game.turns) >= 100:
                    raise ValueError(
                        "Conversation limit reached. Finish or restart this delivery."
                    )
                if req.target not in game.nearby():
                    raise ValueError("Move closer to this person")
                if not req.audio and not req.text:
                    raise ValueError("Send a question or audio")
                message = decode_audio(req.audio) if req.audio else req.text
                if req.live or req.audio:
                    if not app.state.provider:
                        raise ValueError("Voice mode needs SARVAM_API_KEY in .env")
                    with guard:
                        if live_used >= limit:
                            raise ValueError("Live turn limit reached. Use offline questions.")
                        live_used += 1
                reply = game.talk(req.target, message, req.request_id, req.live)
                extra.update(
                    answer=reply.text,
                    spoken=reply.spoken,
                    source=reply.source,
                    transcript=reply.transcript,
                    status=reply.status,
                    audio=base64.b64encode(reply.audio).decode() if reply.audio else "",
                )
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        except ProviderError as error:
            raise HTTPException(502, str(error)) from error
        game.last_response = {**game.snapshot(), **extra}
        game.last_request = req.request_id
        return game.last_response


app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))


def main():
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)


if __name__ == "__main__":
    main()
