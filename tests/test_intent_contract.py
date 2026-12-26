"""Regressions for copied input and conversational Hindi in Old City."""

import base64
import json

import httpx
import pytest

from indic_rlvr import Question, Sarvam
from indic_rlvr.dialogue import explicit_request
from indic_rlvr.game import Game
from indic_rlvr.sarvam import IntentParseError, parse_intent

HINDI = "गुप्ता फैमिली कहाँ पे रहती है पता है क्या?"
ECHO = {"recent": [], "vocabulary": ["Gupta Family"], "question": HINDI}
VALID = {"intent": "locate", "target": "Gupta Family", "via": ""}


def envelope(content):
    return {
        "choices": [
            {
                "index": 0,
                "message": {
                    "content": json.dumps(content, ensure_ascii=False),
                    "refusal": None,
                    "role": "assistant",
                },
                "finish_reason": "stop",
                "logprobs": None,
            }
        ]
    }


def test_copied_fields_are_rejected():
    with pytest.raises(IntentParseError, match="echoed input fields"):
        parse_intent(envelope(ECHO))


def test_strict_schema_and_corrective_retry():
    requests = []

    def api(req):
        data = json.loads(req.content)
        requests.append(data)
        fmt = data["response_format"]
        assert fmt["type"] == "json_schema"
        assert fmt["json_schema"]["strict"] is True
        schema = fmt["json_schema"]["schema"]
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"]) == set(VALID)
        assert "locate" in schema["properties"]["intent"]["enum"]
        assert HINDI in data["messages"][-1]["content"]
        assert not data["messages"][-1]["content"].strip().startswith("{")
        return httpx.Response(200, json=envelope(ECHO if len(requests) == 1 else VALID))

    provider = Sarvam("fake", transport=httpx.MockTransport(api))
    try:
        parsed = provider.understand(HINDI, [], ["Gupta Family"])
        assert parsed == Question(**VALID)
        assert len(requests) == 2 and requests[0] != requests[1]
    finally:
        provider.close()


def test_echo_fallback_voice(monkeypatch, capsys):
    monkeypatch.setenv("INDIC_RLVR_DEBUG", "1")
    paths = []

    def api(req):
        paths.append(req.url.path)
        if req.url.path == "/speech-to-text":
            return httpx.Response(200, json={"transcript": HINDI})
        if req.url.path == "/v2/chat/completions":
            return httpx.Response(200, json=envelope(ECHO))
        assert req.url.path == "/text-to-speech"
        assert json.loads(req.content)["language_code"] == "hi-IN"
        return httpx.Response(
            200, json={"audios": [base64.b64encode(b"RIFF0000WAVE").decode()]}
        )

    provider = Sarvam("test-credential", transport=httpx.MockTransport(api))
    try:
        game = Game("Old City", 42, "hi-IN", provider)
        key = next(iter(game.nearby()))
        person = game.nearby()[key]
        first = game.places[person.known[1]].name
        reply = game.talk(key, b"mock recording", "one")
        assert reply.transcript == HINDI and first in reply.text
        assert game.places[game.order.location].name not in reply.text
        assert reply.audio and game.manager.get_metrics()["turns"] == 1
        assert paths == [
            "/speech-to-text",
            "/v2/chat/completions",
            "/v2/chat/completions",
            "/text-to-speech",
        ]
        log = capsys.readouterr().err
        assert "echoed input fields" in log and "selected=locate source=local" in log
        assert all(s not in log for s in (HINDI, "test-credential", "Gupta Family"))
    finally:
        provider.close()


@pytest.mark.parametrize(
    "text",
    [HINDI, "गुप्ता परिवार कहां रहता है?", "गुप्ता फैमिली कहाँ पर रहती है?", "गुप्ता जी कहाँ रहते हैं?"],
)
def test_name_variants(text):
    game = Game("Old City", 42, "hi-IN")
    assert explicit_request(game.manager.world, text) == Question(**VALID)


def test_unrelated_mention_is_not_a_request():
    game = Game("Old City", 42, "hi-IN")
    assert explicit_request(game.manager.world, "गुप्ता फैमिली की गाड़ी का रंग क्या है?") is None


def test_unknown_address_remains_unknown(capsys, monkeypatch):
    monkeypatch.delenv("INDIC_RLVR_DEBUG", raising=False)
    game = Game("Old City", 42, "hi-IN")
    key = next(iter(game.nearby()))
    game.nearby()[key].hints.clear()
    assert "नहीं पता" in game.talk(key, HINDI, "one").text
    assert capsys.readouterr().err == ""
