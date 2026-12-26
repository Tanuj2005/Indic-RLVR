import asyncio
from pathlib import Path

import networkx as nx
import pytest

from indic_rlvr import (
    LANGUAGES,
    Human,
    PedestrianManager,
    PopulationConfig,
    Position,
    Question,
    WorldGraph,
)
from indic_rlvr.language import PHRASES
from indic_rlvr.world import distances


@pytest.fixture
def sim():
    world = WorldGraph.from_json(Path(__file__).parents[1] / "examples/street.json")
    m = PedestrianManager(world, seed=42)
    m.add_human(
        Human(
            id="A",
            position=Position(at="bus"),
            known=["bus", "park", "shop"],
            roads=[("bus", "park"), ("park", "shop")],
            hints={"order": "shop"},
            secondary=[lang for lang in LANGUAGES if lang != "en-IN"],
        )
    )
    return m


@pytest.mark.parametrize("lang", LANGUAGES)
def test_grounded_multiturn(sim, lang):
    sid = sim.start_conversation("A", language=lang)
    first = sim.ask(sid, Question(intent="locate", target="order"))
    second = sim.ask(sid, Question(intent="next"))
    assert sim.world.index["park"].label(lang) in first.text
    assert sim.world.index["shop"].label(lang) in second.text
    assert sim.world.index["door"].label(lang) not in second.text
    assert sim.ask(sid, Question(intent="repeat")).text == second.text
    assert sim.get_metrics()["distinct_facts"] == 3


def test_memory_isolation_and_retries(sim):
    a, b = sim.start_conversation("A", "x"), sim.start_conversation("A", "y")
    r = sim.interact_text(a, "Sharma Ji", request_id="1")
    assert r == sim.interact_text(a, "Sharma Ji", request_id="1")
    assert sim.get_metrics()["turns"] == 1
    assert sim.interact_text(b, "next").text == PHRASES["en-IN"]["clarify"]
    assert "Gupta" in asyncio.run(sim.ainteract_text(a, "next")).text
    sim.reset()
    assert not sim.sessions and not sim.get_metrics()["turns"]


def test_unknown_and_no_shortcuts(sim):
    sim.people["A"].roads = []
    sid = sim.start_conversation("A")
    assert sim.interact_text(sid, "Sharma Ji").text == "Ask at Gupta Stationery."
    assert sim.interact_text(sid, "House 42").text == "I don't know that."
    assert sim.interact_text(sid, "Gupta Store").text == "I don't know that."


def test_half_road(sim):
    pos = Position(at="bus", towards="park", progress=0.25)
    assert distances(sim.graph, pos)["park"] == 60
    sim.update_position("A", pos)
    assert sim.people["A"].anchor.at == "bus"
    sid = sim.start_conversation("A")
    assert "Peepal Park" in sim.interact_text(sid, "Sharma Ji").text
    with pytest.raises(ValueError):
        sim.update_position("A", Position(at="bus", towards="door", progress=0.5))


def test_known_address_and_confirm(sim):
    sim.add_human(
        Human(
            id="B",
            position=Position(at="shop"),
            known=["shop", "door"],
            roads=[("shop", "door")],
            addresses=["order"],
        )
    )
    sid = sim.start_conversation("B")
    assert "House 42" in sim.interact_text(sid, "Sharma Ji").text
    assert sim.interact_text(sid, "Is it at House 42?").text == "Yes."
    assert sim.interact_text(sid, "Is it at Gupta Store?").text == "No."


def test_expiry_and_patience(sim):
    sim.people["A"].patience = 1
    sid = sim.start_conversation("A")
    sim.suspend(sid)
    sim.session_timeout = -1
    with pytest.raises(ValueError):
        sim.resume(sid)
    assert sim.interact_text(sim.start_conversation("A"), "hi").status == "ended"
    assert sim.interact_text(sim.start_conversation("A"), "hi").status == "refused"


def test_reproducible(sim, tmp_path):
    cfg = PopulationConfig(count=50)
    sim.generate_population(cfg)
    before = sim.people
    sim.reset(42, regenerate=True)
    assert before == sim.people
    path = tmp_path / "people.json"
    sim.export_population(path)
    sim.reset(1, regenerate=True)
    assert before != sim.people
    sim.load_population(path)
    assert before == sim.people
    for person in before.values():
        if person.role == "shopkeeper":
            assert person.position.at == "shop"


def test_direction_and_closed_roads():
    graph = nx.DiGraph()
    graph.add_edge(1, 2, weight=30)
    graph.add_edge(2, 3, open=False)
    world = WorldGraph.from_networkx(graph)
    assert list(world.network().edges) == [("1", "2")]
    with pytest.raises(ValueError):
        PedestrianManager(world).add_human(
            Human(id="A", position=Position(at="1"), known=["1", "2"], roads=[("2", "1")])
        )


def test_reject_bad_config():
    with pytest.raises(ValueError):
        PopulationConfig(languages={"as-IN": 1})
    with pytest.raises(ValueError):
        PopulationConfig(roles={"visitor": 0})


def test_local_address_effect(sim):
    # A fixed seed and large separation give a clear difference.
    sim.world.roads[-1].distance = 50
    sim.world.roads[0].distance = 1600
    m = PedestrianManager(sim.world, seed=47)
    m.generate_population(
        PopulationConfig(count=250, roles={"resident": 1}, locations={"bus": 0.5, "shop": 0.5})
    )

    def fraction(node):
        group = [h for h in m.people.values() if h.position.at == node]
        return sum("order" in h.addresses for h in group) / len(group)

    assert fraction("shop") > fraction("bus") + 0.5


def test_ambiguous_names(sim):
    sim.world.index["park"].aliases.append("Central")
    sim.world.index["shop"].aliases.append("Central")
    sid = sim.start_conversation("A")
    assert sim.interact_text(sid, "Central").text == PHRASES["en-IN"]["clarify"]
    assert "Peepal" in sim.interact_text(sid, "Gupta Store").text


def test_invalid_language_and_repeat(sim):
    sid = sim.start_conversation("A")
    with pytest.raises(ValueError):
        sim.interact_text(sid, "Sharma Ji", language="xx")
    sim.interact_text(sid, "Sharma Ji")
    assert (
        sim.interact_text(sid, "repeat", language="hi-IN").text == PHRASES["hi-IN"]["clarify"]
    )
