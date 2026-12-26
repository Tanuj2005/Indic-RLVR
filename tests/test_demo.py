import networkx as nx
import pytest
from fastapi.testclient import TestClient

from indic_rlvr.game import MAPS, Game
from indic_rlvr.server import app


@pytest.mark.parametrize("name", MAPS)
@pytest.mark.parametrize("seed", [0, 42, 175])
def test_guide_chain(name, seed):
    g = Game(name, seed, "en-IN")
    assert len(g.manager.people) == MAPS[name][2]
    assert "goal" not in g.snapshot()
    path = nx.shortest_path(g.graph, g.at, g.order.location, weight="weight")
    for i in range(0, len(path) - 1, 2):
        handle = next(iter(g.nearby()))
        for j, node in enumerate(path[i + 1 : i + 3]):
            r = g.talk(handle, "next" if j else g.order.name, str(i + j))
            assert g.places[node].name in r.text
        for node in path[i + 1 : i + 3]:
            g.move(node)
    assert g.at == g.order.location


def test_web():
    with TestClient(app) as client:
        assert "Indic-RLVR" in client.get("/").text
        assert client.get("/.env").status_code == 404
        state = client.post("/api/start", json={}).json()
        url = "/api/play/" + state["game"]
        assert "knowledge" not in state
        assert client.post(url, json={"action": "move", "target": "n999"}).status_code == 400
        payload = {
            "action": "ask",
            "target": state["people"][0]["id"],
            "text": state["recipient"],
            "request_id": "r",
        }
        result = client.post(url, json=payload).json()
        assert result == client.post(url, json=payload).json()
        assert "Peepal Park" in result["answer"]
        assert (
            client.post(url, json={"action": "ask", "target": "bad", "text": "hi"}).status_code
            == 400
        )
        review = client.post(url, json={"action": "finish"}).json()
        assert "knowledge" in review and review["spl"] == 0
