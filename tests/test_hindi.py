"""Regression tests for the clarification loop in the Mohalla demo."""

import base64
import json

import httpx
import pytest

from indic_rlvr import Destination, ProviderError, Sarvam
from indic_rlvr.game import Game

PROMPTS = ("राजेश का घर कहाँ है?", "राजेश शर्मा।")


def test_hindi_name_and_followup():
    game = Game("Mohalla", 42, "hi-IN")
    local = next(iter(game.nearby()))
    for i, text in enumerate(PROMPTS):
        reply = game.talk(local, text, str(i))
        assert "Peepal Park" in reply.text
        assert "House 17" not in reply.text
    assert "Chai Point" in game.talk(local, "उसके बाद क्या?", "3").text


@pytest.mark.parametrize(
    "content",
    [
        '{"intent":"clarify"}',
        '{"intent":"locate","target":"","via":null}',
        '{"intent":"locate","target":"राजेश का घर"}',
        '{"intent":"locate","target":"Rajesh Verma"}',
        "broken output",
    ],
)
def test_live_recovers_explicit_names(content):
    queries = iter(PROMPTS)
    spoken = []

    def api(req):
        if req.url.path == "/speech-to-text":
            return httpx.Response(200, json={"transcript": next(queries)})
        body = json.loads(req.content)
        if req.url.path == "/v2/chat/completions":
            assert "House 17" not in str(body)
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})
        assert req.url.path == "/text-to-speech"
        assert body["language_code"] == "hi-IN"
        spoken.append(body["text"])
        return httpx.Response(
            200, json={"audios": [base64.b64encode(b"RIFF0000WAVE").decode()]}
        )

    provider = Sarvam("test", transport=httpx.MockTransport(api))
    try:
        game = Game("Mohalla", 42, "hi-IN", provider)
        local = next(iter(game.nearby()))
        for i, question in enumerate(PROMPTS):
            reply = game.talk(local, b"mock speech", str(i))
            assert reply.transcript == question
            assert "Peepal Park" in reply.text
            assert reply.text.replace("Peepal Park", "पीपल पार्क") == spoken[-1]
    finally:
        provider.close()


def test_ambiguous_first_name_then_full_name():
    game = Game("Mohalla", 42, "hi-IN")
    game.manager.world.destinations["second"] = Destination(
        name="Rajesh Kumar", location=game.at, aliases=["राजेश", "राजेश कुमार"]
    )
    person = next(iter(game.nearby()))
    assert "किस जगह" in game.talk(person, PROMPTS[0], "1").text
    assert "Peepal Park" in game.talk(person, PROMPTS[1], "2").text


def test_alias_does_not_grant_knowledge():
    game = Game("Mohalla", 42, "hi-IN")
    person = next(iter(game.nearby()))
    game.nearby()[person].hints.clear()
    assert "नहीं पता" in game.talk(person, PROMPTS[0], "1").text


def test_invalid_parse_is_not_charged_as_a_dialogue_turn():
    def malformed(req):
        return httpx.Response(200, json={"choices": []})

    provider = Sarvam("test", transport=httpx.MockTransport(malformed))
    try:
        game = Game("Mohalla", 42, "hi-IN", provider)
        person = next(iter(game.nearby()))
        with pytest.raises(ProviderError, match="invalid intent"):
            game.talk(person, "क्या आप मेरी मदद करेंगे?", "lost", live=True)
        assert game.manager.get_metrics()["turns"] == 0
    finally:
        provider.close()
