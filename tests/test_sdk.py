import base64
import json

import gymnasium as gym
import httpx
import pytest
from gymnasium.utils.env_checker import check_env

from examples.agent import matches
from examples.demo import run
from examples.locker import build
from examples.shop import PACKS, Shop, make
from indic_rlvr import Goal, Item, World, decode
from indic_rlvr.sarvam import Sarvam


def test_gym_contract():
    check_env(Shop(), skip_render_check=True)
    env = make(ambiguity=1, horizon=2)
    obs, info = env.reset(seed=1)
    assert not info and env.observation_space.contains(obs)
    assert decode(obs["reply"]) == ""
    obs, cost, end, limit, info = env.step(env.ask)
    assert cost < 0 and not end and not limit
    assert "Gold" in decode(obs["reply"]) and "ambiguous" not in info
    assert env.step(env.ask)[3]
    with pytest.raises(gym.error.ResetNeeded):
        env.step(0)


def test_bengali_word_boundary():
    assert matches("চাল কাউন্টারে নিয়ে এসো।", PACKS["bn"]) == [4, 5]


@pytest.mark.parametrize("lang", PACKS)
def test_policy_pair(lang):
    wrong = run(lang, "guess", 1, 1)
    right = run(lang, "clarify", 1, 1)
    assert not wrong["success"] and right["success"]
    assert wrong["frames"][0] == right["frames"][0]
    assert right["questions"] == 1 and right["frames"][-1]["score"] == 0.84
    for seed in range(12):
        easy = run(lang, "clarify", seed, 0)
        assert easy["success"] and easy["questions"] == 0


def test_verifier():
    world = World(
        (Item("a", "key", "red", "tray"), Item("b", "key", "blue", "door")), "door"
    )
    assert not Goal("a", "door").satisfied(world)
    assert Goal("b", "door").satisfied(world)


def test_another_adapter():
    env = build()
    env.reset(seed=1)
    assert env.step(0)[1] == 1
    env.reset(seed=1)
    assert env.step(1)[1] == -1


def test_voice_and_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    paths = []

    def handler(request):
        assert request.headers["api-subscription-key"] == "test-key"
        path = request.url.path
        paths.append(path)
        if path == "/text-to-speech":
            payload = json.loads(request.content)
            assert (
                payload["model"] == "bulbul:v4-flash"
                and payload["language_code"] == "hi-IN"
            )
            result = {"audios": [base64.b64encode(payload["text"].encode()).decode()]}
        elif path == "/speech-to-text":
            assert b"saaras:v4" in request.content and b'name="file"' in request.content
            result = {"transcript": "Gold" if b"Gold" in request.content else "milk"}
        else:
            assert path == "/v2/chat/completions"
            text = json.loads(request.content)["messages"][-1]["content"]
            result = {
                "choices": [{"message": {"content": "1" if "Gold" in text else "0,1"}}]
            }
        return httpx.Response(200, json=result)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        api = Sarvam(tmp_path, client=client)
        a = run("hinglish", "clarify", 1, 1, api, True)
    monkeypatch.delenv("SARVAM_API_KEY")
    b = run("hinglish", "clarify", 1, 1, Sarvam(tmp_path, offline=True), True)
    assert a == b and a["success"] and len(paths) == 7
    with pytest.raises(FileNotFoundError):
        Sarvam(tmp_path, offline=True).speak("new", "hi-IN")
