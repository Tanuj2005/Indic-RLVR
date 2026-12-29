"""The house, the street, a side question and a return to the main route."""

import json

import pytest

from indic_rlvr import Destination, Question, Replay
from indic_rlvr.dialogue import explicit_request
from indic_rlvr.game import Game
from indic_rlvr.grounding import private_view

HOUSE = "घर कहाँ पे है?"
SHARMA = "शर्मा खाघर कहाँ पे है, आपको पता है क्या?"
PARK = "पीपल पार्क कहाँ पर है?"
FIRST = "पहले पीपल पार्क तक जाइए। वहाँ से आगे का रास्ता भी बताऊँ?"
SIDE = "बस स्टॉप से पीपल पार्क तक सड़क जाती है।"
NEXT = "पीपल पार्क से चाय पॉइंट जाइए, वहाँ पूछ लीजिए।"


def setup(provider=None):
    g = Game("Mohalla", 42, "hi-IN", provider)
    key = next(iter(g.nearby()))

    def ask(text):
        return g.talk(key, text, str(len(g.turns)), live=bool(provider))

    return g, key, ask


@pytest.mark.parametrize("next_text", ["हाँ", "उसके बाद क्या?", "और आगे?", "what next?"])
def test_trip_survives_side_question(next_text):
    g, key, ask = setup()
    assert "किसका घर" in ask(HOUSE).text
    first = ask(SHARMA)
    assert first.transcript == SHARMA and "पीपल पार्क" in first.spoken
    assert "चाय पॉइंट" not in first.spoken and "पूछ" not in first.spoken
    assert "बस स्टॉप" in ask(PARK).spoken
    m = g.manager.sessions[g.sessions["g0"]]
    assert m.target == "order" and m.cursor == m.subgoal and m.pending == "more"
    assert g.manager.get_metrics()["distinct_facts"] == 1
    answer = ask(next_text).spoken
    assert "चाय पॉइंट" in answer and "पूछ" in answer
    assert "मकान नंबर" not in answer and g.manager.get_metrics()["distinct_facts"] == 3


def test_ambiguous_surname():
    g, _, _ = setup()
    g.manager.world.destinations["other"] = Destination(
        name="Amit Sharma", location=g.at, aliases=["अमित शर्मा"]
    )
    assert explicit_request(g.manager.world, SHARMA).intent == "clarify"


def test_two_step_side_route():
    g, key, ask = setup()
    ask(SHARMA)
    assert "पीपल पार्क" in ask("चाय पॉइंट कहाँ पर है?").spoken
    assert "चाय पॉइंट" in ask("आगे").spoken
    assert g.manager.sessions[g.sessions["g0"]].target == "order"
    assert "पूछ" in ask("उसके बाद क्या?").spoken


def test_doesnt_forget_after_unknown():
    g, _, ask = setup()
    ask(SHARMA)
    ask("अजनबी नगर कहाँ है?")
    assert "चाय पॉइंट" in ask("आगे").spoken


def test_context_is_local_only():
    g, key, ask = setup()
    ask(SHARMA)
    person = g.nearby()[key]
    context = private_view(g.manager.world, person, g.manager.sessions[g.sessions["g0"]], {})
    assert {landmark["name"] for landmark in context["landmarks"]} == {
        "Peepal Park",
        "Bus Stop",
        "Chai Point",
    }
    assert context["knowledge"][0]["relation"] == "ask"
    assert "House 17" not in json.dumps(context)


class Agent:
    def __init__(self, lines, checks=()):
        self.lines = iter(lines)
        self.checks = iter(checks)
        self.scenes = []
        self.reviews = []

    def respond(self, raw):
        self.scenes.append(json.loads(raw))
        return Question(intent="locate", target="Rajesh Sharma"), next(self.lines)

    def review(self, raw):
        self.reviews.append(json.loads(raw))
        return next(self.checks, (True, ""))

    def speak(self, text, *args):
        return text.encode()


def test_corrective_retry_and_replay():
    wrong = "शायद Peepal Park के पास किसी से पूछने से पता चल जाए। क्या मैं अगला कदम बताऊँ?"
    agent = Agent([wrong, FIRST, "Peepal Park जाना।", SIDE, NEXT])
    tape = Replay(agent)
    g, key, ask = setup(tape)
    replies = [ask(q) for q in (SHARMA, PARK, "हाँ")]
    assert [r.text for r in replies] == [FIRST, SIDE, NEXT]
    assert all(r.source == "model" for r in replies)
    assert len(agent.reviews) == 3 and g.manager.get_metrics()["turns"] == 3
    assert "not tell them to ask" in agent.scenes[1]["correction"]["reason"]
    assert "connects" in agent.scenes[3]["correction"]["reason"]
    assert agent.scenes[2]["planned"]["explaining"]
    assert "House 17" not in str(agent.scenes)
    tape.provider = None
    _, _, ask_again = setup(tape)
    assert [ask_again(q) for q in (SHARMA, PARK, "हाँ")] == replies


def test_freeform_and_review_feedback(monkeypatch, capsys):
    monkeypatch.setenv("INDIC_RLVR_DEBUG", "2")
    reason = "Keep the uncertainty and offer to explain the next step."
    a = Agent(["पीपल पार्क जाना।", FIRST], [(False, reason), (True, "")])
    g, _, ask = setup(a)
    reply = ask("ज़रा राजेश जी का पता बताने में मदद करेंगे?")
    assert reply.source == "model" and reply.text == FIRST
    assert "planned" not in a.scenes[0]
    assert a.scenes[1]["correction"]["reason"] == reason
    assert a.scenes[1]["planned"]["stops"] == ["Peepal Park"]
    logs = capsys.readouterr().err
    assert reason in logs and FIRST in logs and "पीपल पार्क जाना" in logs
    assert g.manager.get_metrics()["distinct_facts"] == 1


def test_protected_log_and_fallback(monkeypatch, capsys):
    monkeypatch.setenv("INDIC_RLVR_DEBUG", "1")
    reason = "sensitive string"
    a = Agent([FIRST, FIRST], [(False, reason), (False, reason)])
    g, key, ask = setup(a)
    assert ask(SHARMA).source == "local"
    logs = capsys.readouterr().err
    assert (
        "factual review" in logs
        and reason not in logs
        and FIRST not in logs
        and SHARMA not in logs
    )
    assert g.manager.get_metrics()["live_local"] == 1


@pytest.mark.parametrize(
    "bad",
    [
        "चाय पॉइंट चले जाओ।",
        "House 17 पर जाना।",
        "पीपल पार्क पर बाएँ मुड़ना।",
        "Go 100 meters to Peepal Park.",
    ],
)
def test_wrong_landmark_or_direction(bad):
    a = Agent([bad, FIRST])
    _, _, ask = setup(a)
    assert ask(SHARMA).text == FIRST
    assert len(a.reviews) == 1 and a.scenes[1]["correction"]["rejected_line"] == bad
