"""A small simulator consuming the library. One step travels one road."""

import random
import threading
import time
from uuid import uuid4

import networkx as nx

from . import Destination, Human, PedestrianManager, PopulationConfig, Position, WorldGraph
from .personality import CAST, Recollection, make_persona
from .signs import HINDI_SIGNS

# width, height, humans, recipient, difficulty
MAPS = {
    "Mohalla": (4, 3, 6, "Rajesh Sharma", "Easy"),
    "Bazaar": (5, 5, 14, "Mehta Electronics", "Medium"),
    "Old City": (8, 5, 22, "Gupta Family", "Hard"),
    "Township": (10, 6, 30, "Ananya Rao", "Expert"),
}
# Public name variants say nothing about the recipient's private address.
HINDI_ALIASES = {
    "Mohalla": ["राजेश", "राजेश जी", "राजेश शर्मा", "राजेश शर्मा जी", "शर्मा जी", "शर्माजी"],
    "Bazaar": ["मेहता", "मेहता इलेक्ट्रॉनिक्स", "मेहता इलेक्ट्रोनिक्स"],
    "Old City": ["गुप्ता", "गुप्ता परिवार", "गुप्ता फैमिली", "गुप्ता जी"],
    "Township": ["अनन्या", "अनन्या राव", "अनन्या राओ"],
}

SIGNS = [
    "Bus Stop",
    "Peepal Park",
    "Chai Point",
    "Post Office",
    "Auto Stand",
    "Nandi Temple",
    "Gupta Stationery",
    "Chowk",
    "Jain Bakery",
    "Lotus Pond",
    "Dairy",
    "House 42",
    "Azad Gate",
    "Textile Mill",
    "Noor Sweets",
    "Gandhi Park",
    "Clock Tower",
    "Moti Bazaar",
    "Old Well",
    "Rao Clinic",
    "Library",
    "Red Fort Gate",
    "Fruit Market",
    "Jasmine Park",
    "Kite Shop",
    "Town Hall",
    "Sunrise School",
    "Shiv Mandir",
    "Khan Cycles",
    "Water Tank",
    "Rani Gate",
    "Green Park",
    "Hanuman Temple",
    "Book Market",
    "Banyan Tree",
    "City Bank",
    "Metro Gate",
    "Sagar Cafe",
    "Mosque",
    "Flower Market",
    "Rose Garden",
    "Police Post",
    "Lake View",
    "North Gate",
    "Radio Tower",
    "Mango Grove",
    "West Court",
    "Cricket Ground",
    "Sector 7",
    "Lime Square",
    "Palm Avenue",
    "Lotus Lake",
    "Old Depot",
    "City Hospital",
    "Orchid Plaza",
    "Ravi Motors",
    "Tea Garden",
    "Marble Gate",
    "City Museum",
    "Hill Park",
]


def make_world(name, seed):
    width, height, _, recipient, _ = MAPS[name]
    rng = random.Random(seed)
    grid = nx.grid_2d_graph(width, height)
    # Keep the street plan fixed across population changes.
    if name == "Township":
        for y in range(height):
            if y not in (1, 4):
                grid.remove_edge((4, y), (5, y))
    if name == "Old City":
        for edge in list(grid.edges):
            if random.Random(str(edge)).random() < 0.38:
                grid.remove_edge(*edge)
                if not nx.is_connected(grid):
                    grid.add_edge(*edge)
    start = (1, 1)
    for a, b in grid.edges:
        grid[a][b]["distance"] = 80
    # Several plausible doors. The seed selects one of the distant addresses.
    lengths = nx.single_source_shortest_path_length(grid, start)
    candidates = sorted(grid, key=lengths.get, reverse=True)[: max(2, width // 2)]
    goal = rng.choice(candidates)
    labels = SIGNS[: len(grid)]
    if name == "Bazaar":
        labels = [s.replace("House 42", "Spice Market") for s in labels]
    labels[0], labels[width + 1] = labels[width + 1], labels[0]
    for x, y in grid:
        sign = labels[y * width + x]
        kind = (
            "shop"
            if any(
                s in sign
                for s in [
                    "Chai",
                    "Bakery",
                    "Store",
                    "Shop",
                    "Market",
                    "Stationery",
                    "Dairy",
                    "Sweets",
                ]
            )
            else "landmark"
        )
        if (x, y) in candidates:
            sign = ("Unit " if name == "Bazaar" else "House ") + str(
                17 + candidates.index((x, y)) * 8
            )
            kind = "door"
        grid.nodes[x, y].update(
            x=x,
            y=y,
            name=sign,
            kind=kind,
            aliases=[HINDI_SIGNS[sign]] if sign in HINDI_SIGNS else [],
        )
    # Avoid duplicate street signs, even when a default label was reassigned.
    seen = set()
    for _, data in grid.nodes(data=True):
        if data["name"] in seen:
            data["name"] += " Annex"
        seen.add(data["name"])
    ids = {node: f"n{i}" for i, node in enumerate(grid)}
    network = nx.relabel_nodes(grid, ids)
    order = Destination(
        name=recipient, location=ids[goal], aliases=[recipient.split()[0], *HINDI_ALIASES[name]]
    )
    return WorldGraph.from_networkx(network, {"order": order}), ids[start]


def episode(name, seed, language, provider=None):
    world, start = make_world(name, seed)
    manager = PedestrianManager(
        world, seed=seed, provider=provider, pronunciations={"hi-IN": HINDI_SIGNS}
    )
    goal = world.destinations["order"].location
    path = nx.shortest_path(manager.graph, start, goal, weight="weight")
    # Reserve a chain of reliable local guides. Each knows at most two roads.
    # All other people are independently sampled and may offer shorter alternatives.
    segments = [path[i : i + 3] for i in range(0, len(path) - 1, 2)]
    count = MAPS[name][2] - len(segments)
    manager.generate_population(
        PopulationConfig(count=count, languages={language: 1}, delivery_checks=True)
    )
    rng = random.Random(seed)
    for i, segment in enumerate(segments):
        first, last = segment[0], segment[-1]
        role = "shopkeeper" if world.index[first].kind == "shop" else "resident"
        guide = Human(
            id=f"g{i}",
            role=role,
            position=Position(at=first),
            language=language,
            speaker=rng.choice(CAST[language])[0],
            pace=round(rng.uniform(0.9, 1.1), 2),
            patience=16,
            known=segment,
            roads=list(zip(segment, segment[1:])),
            addresses=["order"] if last == goal else [],
            hints={} if last == goal else {"order": last},
        )
        guide.persona = make_persona(guide, seed)
        guide.persona.initiative = 1
        guide.memories["order"] = Recollection(
            confidence=0.97 if last == goal else 0.79,
            source="firsthand" if last == goal else "memory",
            days_since=1 if last == goal else 21,
        )
        manager.add_human(guide)
    return manager, start


class Game:
    def __init__(self, name, seed, language, provider=None):
        self.name, self.seed, self.language = name, seed, language
        self.manager, self.at = episode(name, seed, language, provider)
        self.graph = self.manager.graph
        self.places = self.manager.world.index
        self.order = self.manager.world.destinations["order"]
        self.trail = [self.at]
        self.seen = set()
        self.sessions = {}
        self.lock = threading.Lock()
        self.updated = time.monotonic()
        self.done = False
        self.won = False
        self.turns = []
        self.handles = {
            uuid4().hex: person.id for person in reversed(list(self.manager.people.values()))
        }

    def nearby(self):
        return {
            key: self.manager.people[pid]
            for key, pid in self.handles.items()
            if self.manager.people[pid].position.at == self.at
        }

    def pending(self, pid):
        memory = self.manager.sessions.get(self.sessions.get(pid))
        return memory.pending if memory and memory.state == "active" else ""

    def snapshot(self):
        self.seen.update([self.at, *self.graph[self.at]])
        visible = set(self.graph) if self.done else self.seen
        data = dict(
            location=self.at,
            recipient=self.order.name,
            seed=self.seed,
            places=[
                self.places[n].model_dump(include={"id", "name", "x", "y", "kind"})
                for n in sorted(visible)
            ],
            roads=[
                (a, b)
                for a, b in self.graph.edges
                if a < b
                and a in visible
                and b in visible
                and (self.done or a in self.trail or b in self.trail)
            ],
            exits=list(self.graph[self.at]),
            trail=self.trail,
            people=[
                dict(id=key, role=p.role, name=p.persona.name, pending=self.pending(p.id))
                for key, p in self.nearby().items()
            ],
            done=self.done,
            won=self.won,
            metrics=self.manager.get_metrics(),
        )
        if self.done:
            best = nx.shortest_path(
                self.graph, self.trail[0], self.order.location, weight="weight"
            )
            data.update(
                goal=self.order.location,
                best=best,
                spl=round(
                    int(self.won) * (len(best) - 1) / max(len(best) - 1, len(self.trail) - 1), 3
                ),
                knowledge=[
                    dict(
                        role=p.role,
                        persona=p.persona.model_dump(),
                        memories={k: v.model_dump() for k, v in p.memories.items()},
                        at=p.position.at,
                        known=p.known,
                        roads=p.roads,
                        address="order" in p.addresses,
                        hint=p.hints.get("order"),
                    )
                    for p in self.manager.people.values()
                ],
                log=self.turns,
            )
        return data

    def move(self, node):
        if node not in self.graph[self.at]:
            raise ValueError("Choose an adjacent road")
        for pid in [p.id for p in self.nearby().values()]:
            sid = self.sessions.get(pid)
            if sid and self.manager.sessions[sid].state == "active":
                self.manager.suspend(sid)
        self.at = node
        self.trail.append(node)
        if len(self.trail) > 500:
            self.done = True

    def talk(self, handle, message, request_id, live=False):
        if handle not in self.nearby():
            raise ValueError("Move closer to this person")
        human = self.nearby()[handle]
        sid = self.sessions.get(human.id)
        if sid and self.manager.sessions[sid].state == "suspended":
            try:
                self.manager.resume(sid)
            except ValueError:
                sid = None
        if not sid or self.manager.sessions[sid].state == "ended":
            sid = self.manager.start_conversation(human.id)
            self.sessions[human.id] = sid
        if isinstance(message, bytes):
            reply = self.manager.interact(sid, message, request_id=request_id)
        else:
            reply = self.manager.interact_text(sid, message, live=live, request_id=request_id)
        self.turns.append(
            dict(at=self.at, role=human.role, name=human.persona.name, answer=reply.text)
        )
        return reply
