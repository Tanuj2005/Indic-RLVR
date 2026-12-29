import base64
import io
import json
import wave

import httpx
import pytest

from indic_rlvr import ProviderError, Sarvam
from indic_rlvr.game import Game
from indic_rlvr.server import decode_audio


def sample():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", ""))
        f.writeframes(bytes(32000))
    return buf.getvalue()


def test_audio():
    wav = sample()
    assert decode_audio(base64.b64encode(wav)) == wav
    with pytest.raises(ValueError):
        decode_audio("abcd")


def test_rest_contract_and_rollback():
    calls = []
    wav = sample()

    def handler(req):
        path = req.url.path
        assert req.headers["api-subscription-key"] == "dummy"
        calls.append(path)
        if path == "/speech-to-text":
            assert b"saaras:v4" in req.content and b"hi-IN" in req.content
            return httpx.Response(200, json={"transcript": "राजेश शर्मा कहाँ हैं?"})
        body = json.loads(req.content)
        if path == "/v2/chat/completions":
            assert body["model"] == "sarvam-105b" and "House 17" not in str(body)
            step = body["response_format"]["json_schema"]["name"]
            answer = {
                "pedestrian_turn": {
                    "intent": "locate",
                    "target": "Rajesh Sharma",
                    "via": "",
                    "line": "मेरे खयाल से पीपल पार्क जाइए। आगे भी बताऊँ?",
                },
                "fact_review": {"approved": True, "reason": ""},
            }[step]
            return httpx.Response(
                200, json={"choices": [{"message": {"content": json.dumps(answer)}}]}
            )
        assert path == "/text-to-speech" and body["model"] == "bulbul:v4-flash"
        assert (
            body["language_code"] == "hi-IN"
            and "पीपल पार्क" in body["text"]
            and "मेरे खयाल से" in body["text"]
        )
        if calls.count("/text-to-speech") == 1:
            return httpx.Response(401)
        return httpx.Response(200, json={"audios": [base64.b64encode(wav).decode()]})

    provider = Sarvam("dummy", transport=httpx.MockTransport(handler))
    game = Game("Mohalla", 42, "hi-IN", provider)
    human = next(iter(game.nearby()))
    with pytest.raises(ProviderError):
        game.talk(human, wav, "first")
    m = game.manager
    assert m.get_metrics()["turns"] == 0
    assert not next(iter(m.sessions.values())).history
    reply = game.talk(human, wav, "first")
    assert reply.audio == wav
    assert len(calls) == 8
    assert game.talk(human, wav, "first") == reply and len(calls) == 8
    provider.close()


def test_replay():
    from indic_rlvr import Question, Replay

    class Voice:
        def listen(self, wav, language):
            return "Rajesh Sharma"

        def understand(self, text, history, vocabulary):
            return Question(intent="locate", target=text)

        def speak(self, text, language, speaker, pace):
            return sample()

    tape = Replay(Voice())
    g = Game("Mohalla", 42, "en-IN", tape)
    reply = g.talk(next(iter(g.nearby())), sample(), "x")
    tape.provider = None
    g = Game("Mohalla", 42, "en-IN", tape)
    assert g.talk(next(iter(g.nearby())), sample(), "y") == reply
    tape.clear()
    with pytest.raises(ProviderError):
        tape.listen(sample(), "en-IN")
