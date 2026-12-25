"""Opt-in HTTP calls. No key needed for cached responses or the offline example."""

import base64
import hashlib
import json
import os
from pathlib import Path

import httpx


class Sarvam:
    def __init__(self, cache="output/cache", *, offline=False, client=None):
        self.cache = Path(cache)
        self.offline = offline
        self.client = client or httpx

    def _post(self, path, params, audio=None):
        fingerprint = json.dumps([path, params], sort_keys=True).encode() + (
            audio or b""
        )
        file = self.cache / (hashlib.sha256(fingerprint).hexdigest() + ".json")
        if file.exists():
            return json.loads(file.read_text(encoding="utf8"))
        if self.offline:
            raise FileNotFoundError(f"No cached response for {path}")
        key = os.getenv("SARVAM_API_KEY")
        if not key:
            raise RuntimeError(
                "Set SARVAM_API_KEY in .env and use uv run --env-file .env"
            )
        body = (
            {"json": params}
            if audio is None
            else {"data": params, "files": {"file": ("speech.wav", audio, "audio/wav")}}
        )
        response = self.client.post(
            "https://api.sarvam.ai" + path,
            headers={"api-subscription-key": key},
            timeout=60,
            **body,
        )
        response.raise_for_status()
        result = response.json()
        self.cache.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(result), encoding="utf8")
        return result

    def speak(self, text, code):
        data = self._post(
            "/text-to-speech",
            dict(
                model="bulbul:v4-flash",
                speaker="simran_en_customer",
                text=text,
                language_code=code,
                output_audio_codec="wav",
            ),
        )
        return base64.b64decode(data["audios"][0], validate=True)

    def transcribe(self, wav, mode="transcribe"):
        data = self._post("/speech-to-text", dict(model="saaras:v4", mode=mode), wav)
        return data["transcript"]

    def chat(self, instruction, text):
        data = self._post(
            "/v2/chat/completions",
            dict(
                model="sarvam-105b",
                reasoning_effort="none",
                max_tokens=128,
                messages=[
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": text},
                ],
            ),
        )
        return data["choices"][0]["message"]["content"].strip()

    def paraphrase(self, text, language):
        return self.chat(
            f"Rewrite this request naturally in {language}. Keep all details and omissions. Return only the request.",
            text,
        )
