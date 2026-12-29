import json
from pathlib import Path

import pytest

from indic_rlvr import (
    LANGUAGES,
    Human,
    PedestrianManager,
    Persona,
    PopulationConfig,
    Position,
    ProviderError,
    Question,
    Recollection,
    Replay,
    WorldGraph,
)
from indic_rlvr.game import Game
from indic_rlvr.personality import CAST
from indic_rlvr.speech import pronounce


def setup_person(**updates):
    sim = PedestrianManager(
        WorldGraph.from_json(Path(__file__).parents[1] / "examples/street.json"), seed=42
    )
    defaults = dict(
        id="r",
        position=Position(at="bus"),
        patience=18,
        persona=Persona(name="Asha", years_local=12, initiative=1),
        known=["bus", "park", "shop"],
        roads=[("bus", "park"), ("park", "shop")],
        hints={"order": "shop"},
    )
    sim.add_human(Human(**{**defaults, **updates}))
    return sim, sim.start_conversation("r")


def test_profile_saved(tmp_path):
    sim, s = setup_person()
    assert "Asha" in sim.interact_text(s, "what is your name?").text
    assert "12" in sim.interact_text(s, "how long have you lived here?").text
    sim.update_position("r", Position(at="park"))
    sim.export_population(tmp_path / "example.json")
    sim.reset()
    sim.load_population(tmp_path / "example.json")
    assert sim.people["r"].persona.name == "Asha"
    assert sim.people["r"].anchor.at == "bus"


def test_questions_and_detour():
    sim, s = setup_person(
        language="hi-IN", persona=Persona(name="अमन", initiative=1, delivery_check=True)
    )

    def say(text):
        return sim.interact_text(s, text).text

    assert "पार्सल" in say("राजेश शर्मा।")
    assert not sim.sessions[s].disclosed
    assert "अमन" in say("आपका नाम क्या है?")
    assert "पीपल पार्क" in say("हाँ, पार्सल देना है।")
    assert sim.sessions[s].pending == "more"
    assert "पक्का" in say("पक्का?")
    assert "गुप्ता स्टेशनरी" in say("हाँ बताओ")
    assert not sim.sessions[s].pending
    assert sim.get_metrics()["distinct_facts"] == 3
    assert "पार्सल" not in say("राजेश शर्मा।")


def test_decline_then_explicit_next():
    sim, s = setup_person()
    sim.interact_text(s, "Sharma Ji")
    assert sim.sessions[s].pending == "more"
    assert "Gupta" not in sim.interact_text(s, "No thanks").text
    assert sim.sessions[s].cursor == "park"
    assert "Gupta" in sim.interact_text(s, "next").text


def test_recall_failure_no_advance_and_retry():
    sim, s = setup_person(road_memories={"bus": {"park": Recollection(recall_probability=0)}})
    initial = sim.interact_text(s, "Sharma Ji")
    assert "remember" in initial.text
    assert not sim.sessions[s].cursor and not sim.sessions[s].disclosed
    sim.people["r"].road_memories["bus"]["park"].recall_probability = 1
    assert "Peepal" in sim.interact_text(s, "try again").text
    sim.people["r"].road_memories["bus"]["park"].recall_probability = 0
    assert "Peepal" in sim.interact_text(s, "Sharma Ji").text


def test_uncertainty():
    sim, s = setup_person(memories={"order": Recollection(confidence=0.65, source="neighbour")})
    assert "remember" in sim.interact_text(s, "Sharma Ji").text
    assert "heard" in sim.interact_text(s, "Are you sure?").text
    assert sim.sessions[s].confidence == 0.65
    assert sim.get_metrics()["distinct_facts"] == 1


def test_last_turn_no_question():
    sim, s = setup_person(patience=1)
    reply = sim.interact_text(s, "Sharma Ji")
    assert reply.status == "ended" and "?" not in reply.text


def test_memory_cannot_grant_a_fact():
    with pytest.raises(ValueError):
        setup_person(hints={}, memories={"order": Recollection()})
    with pytest.raises(ValueError):
        setup_person(road_memories={"bus": {"shop": Recollection()}})


def test_seed_styles_independent():
    sim, _ = setup_person()
    sim.reset()
    sim.generate_population(PopulationConfig(count=16, talkativeness="brief"))
    initial = sim.people
    sim.generate_population(PopulationConfig(count=16, talkativeness="chatty"))
    for k, p in sim.people.items():
        assert p.roads == initial[k].roads and p.verbosity == initial[k].verbosity
        assert p.persona.talkativeness != initial[k].persona.talkativeness
        assert p.memories == initial[k].memories


@pytest.mark.parametrize("lang", LANGUAGES)
def test_demo_languages(lang):
    game = Game("Mohalla", 42, lang)
    handle = next(iter(game.nearby()))
    assert all(person.speaker in dict(CAST[lang]) for person in game.manager.people.values())
    assert "Peepal Park" in game.talk(handle, "Rajesh Sharma", "a").text
    assert game.snapshot()["people"][0]["pending"] == "more"
    assert "Chai Point" in game.talk(handle, "yes", "b").text
    assert "memories" not in game.snapshot()["people"][0]


class Model:
    def __init__(self, candidate, approve=True):
        self.candidate = candidate
        self.approve = approve
        self.checks = 0

    def understand(self, *args):
        return Question(intent="locate", target="Rajesh Sharma")

    def compose(self, rules, text, history, attempt):
        assert "House 42" not in rules and "Gupta" not in rules
        assert json.loads(rules)["places"] == ["[P0]"]
        return self.candidate

    def verify(self, rules, line):
        self.checks += 1
        return self.approve

    def speak(self, text, lang, speaker, pace):
        return text.encode()


@pytest.mark.parametrize(
    "candidate",
    [
        "Go to House 42 then [P0]?",
        "Go to [P1]?",
        "Only 50 m to [P0]?",
        "Go to [P0] or [P0]?",
        "Is it गुप्ता स्टेशनरी or [P0]?",
        "Go to [P0].",
        None,
    ],
)
def test_reject_unapproved(candidate):
    sim, s = setup_person()
    sim.provider = Model(candidate)
    r = sim.interact_text(s, "Sharma Ji", live=True)
    assert "Peepal Park" in r.text and "House" not in r.text
    assert sim.provider.checks == 0


def test_semantic_rejection():
    sim, s = setup_person()
    sim.provider = Model("Turn left at [P0]. More?", False)
    reply = sim.interact_text(s, "Sharma Ji", live=True)
    assert sim.provider.checks == 2 and "left" not in reply.text


def test_live_replay():
    sim, s = setup_person()
    sim.provider = Replay(Model("Try [P0] first. Shall I go on?"))
    r = sim.interact_text(s, "Sharma Ji", live=True)
    assert r.text == "Try Peepal Park first. Shall I go on?"
    sim.provider.provider = None
    sim.reset()
    assert sim.interact_text(sim.start_conversation("r"), "Sharma Ji", live=True) == r


def test_rollback_pending_answer():
    sim, s = setup_person()
    sim.interact_text(s, "Sharma Ji")

    class Broken(Model):
        def speak(self, *args):
            raise ProviderError("TTS failed")

    sim.provider = Broken(None)
    with pytest.raises(ProviderError):
        sim.interact_text(s, "yes", live=True)
    assert sim.sessions[s].pending == "more" and sim.sessions[s].cursor == "park"
    assert "Gupta" in sim.interact_text(s, "yes").text


def test_pronunciation():
    assert (
        pronounce("Park then Park Lane next to Parkside", {"Park": "P", "Park Lane": "PL"})
        == "P then PL next to Parkside"
    )
