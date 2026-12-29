"""Sample a person's knowledge once. Moving a person never redraws their facts."""

import math
import random
from typing import Literal

import networkx as nx
from pydantic import Field, model_validator

from .personality import CAST, Length, Persona, Recollection, make_persona, sample_memory
from .world import Id, Position, Probability, Record, check_position, distances

Language = Literal[
    "en-IN",
    "hi-IN",
    "bn-IN",
    "ta-IN",
    "te-IN",
    "kn-IN",
    "ml-IN",
    "mr-IN",
    "gu-IN",
    "pa-IN",
    "od-IN",
]
Role = Literal["resident", "shopkeeper", "pedestrian", "visitor", "driver"]
VOICES = [speaker for cast in CAST.values() for speaker, _ in cast]

# baseline, mean local strength, radius in metres, address probability at home, decay scale
ROLES = {
    "shopkeeper": (0.10, 0.88, 300, 0.95, 300),
    "resident": (0.10, 0.80, 400, 0.90, 400),
    "driver": (0.35, 0.45, 1000, 0.40, 500),
    "pedestrian": (0.10, 0.50, 250, 0.30, 200),
    "visitor": (0.03, 0.20, 150, 0.10, 100),
}


class Human(Record):
    id: Id
    position: Position
    anchor: Position | None = None
    role: Role = "resident"
    language: Language = "en-IN"
    secondary: list[Language] = []
    speaker: Id | None = None
    persona: Persona | None = None
    memories: dict[Id, Recollection] = {}  # keyed by destination
    road_memories: dict[Id, dict[Id, Recollection]] = {}  # from -> to -> memory
    pace: float = Field(default=1, ge=0.5, le=2)
    helpfulness: Probability = 1
    disclosure: Probability = 0
    verbosity: int = Field(default=1, ge=1, le=10)
    patience: int = Field(default=6, ge=1, le=100)
    density: Probability = 0.8
    radius: float = Field(default=300, gt=0)
    known: list[Id] = []
    roads: list[tuple[Id, Id]] = []  # directed, explicitly list reverse if known
    addresses: list[Id] = []  # destination IDs whose exact locations are known
    hints: dict[Id, Id] = {}  # destination ID -> a known landmark for a referral

    @model_validator(mode="after")
    def set_anchor(self):
        if not self.speaker:
            self.speaker = CAST[self.language][0][0]
        if self.anchor is None:
            self.anchor = self.position.model_copy()
        return self

    def validate_against(self, world, graph):
        check_position(graph, self.position)
        check_position(graph, self.anchor)
        if not set(self.known).issubset(graph):
            raise ValueError("Unknown landmark in knowledge")
        if set(self.memories) - set(self.addresses) - set(self.hints):
            raise ValueError("A memory cannot grant new address knowledge")
        roads = set(self.roads)
        if any((a, b) not in roads for a, links in self.road_memories.items() for b in links):
            raise ValueError("Memory for unknown road")
        for a, b in self.roads:
            if a not in self.known or b not in self.known or not graph.has_edge(a, b):
                raise ValueError(f"Unknown or closed road in knowledge: {a} -> {b}")
        for key in self.addresses:
            if (
                key not in world.destinations
                or world.destinations[key].location not in self.known
            ):
                raise ValueError(f"Address without known location: {key}")
        for key, node in self.hints.items():
            if key not in world.destinations or node not in self.known:
                raise ValueError("Referral must reference a destination and a known landmark")


class PopulationConfig(Record):
    count: int = Field(default=10, ge=1)
    roles: dict[Role, Probability] = {
        "resident": 0.30,
        "shopkeeper": 0.20,
        "pedestrian": 0.25,
        "visitor": 0.15,
        "driver": 0.10,
    }
    languages: dict[Language, Probability] = {"en-IN": 0.5, "hi-IN": 0.5}
    speakers: dict[Id, Probability] = {}  # empty selects language-specific defaults
    initiative: Probability | None = None
    talkativeness: Length | None = None
    uncertain_memory: bool = True
    delivery_checks: bool = False
    verbosity: dict[int, Probability] = {1: 0.55, 2: 0.35, 3: 0.10}
    patience: dict[int, Probability] = {4: 0.25, 6: 0.5, 8: 0.25}
    locations: dict[Id, Probability] = {}  # empty = uniform
    secondary_probability: Probability = 0.25
    helpfulness_beta: tuple[float, float] = (6, 1)
    disclosure_beta: tuple[float, float] = (2, 5)
    pace_mean: float = Field(default=1, ge=0.5, le=2)
    pace_std: float = Field(default=0.09, ge=0)
    # Fixed overrides make controlled experiments easy.
    density: Probability | None = None
    radius: float | None = Field(default=None, gt=0)
    helpfulness: Probability | None = None
    disclosure: Probability | None = None

    @model_validator(mode="after")
    def validate_weights(self):
        for weights in (
            self.roles,
            self.languages,
            self.speakers or {"default": 1},
            self.verbosity,
            self.patience,
        ):
            if sum(weights.values()) <= 0:
                raise ValueError("Each distribution must have some positive weight")
        if min(*self.helpfulness_beta, *self.disclosure_beta) <= 0:
            raise ValueError("Beta parameters must be positive")
        if not all(1 <= v <= 10 for v in self.verbosity) or not all(
            1 <= v <= 100 for v in self.patience
        ):
            raise ValueError("Invalid verbosity or patience")
        return self


def choose(rng, weights):
    return rng.choices(list(weights), weights=list(weights.values()), k=1)[0]


def learn(world, graph, person, rng):
    """Sample local recognitions, destination facts and roads in that order."""
    base, _, _, address_max, scale = ROLES[person.role]
    distance = distances(graph, person.anchor)
    known = {person.anchor.at}
    if person.anchor.towards:
        known.add(person.anchor.towards)
    places = world.index
    for node in sorted(distance, key=distance.get):
        local = person.density * math.exp(-distance[node] / person.radius)
        probability = min(1, base + local + 0.3 * places[node].salience)
        if rng.random() < probability:
            known.add(node)
    for key, order in world.destinations.items():
        d = distance.get(order.location, math.inf)
        if rng.random() < address_max * math.exp(-d / scale):
            known.add(order.location)
            person.addresses.append(key)
        else:
            # A local may know an area to ask in without knowing the door.
            near = [n for n in graph.predecessors(order.location) if n in known]
            if near and rng.random() < person.density:
                person.hints[key] = rng.choice(near)
    person.known = sorted(known)
    # Prioritize connected local knowledge. Keep isolated recognitions as well.
    subgraph = graph.subgraph(known)
    tree = set(nx.bfs_edges(subgraph, person.anchor.at))
    for a, b in sorted(subgraph.edges):
        if (a, b) in tree or rng.random() < 0.55 + 0.45 * person.density:
            person.roads.append((a, b))


def generate(world, graph, config, seed):
    rng = random.Random(seed)
    weights = config.locations or dict.fromkeys(graph, 1)
    if not set(weights).issubset(graph) or not sum(weights.values()):
        raise ValueError("Invalid spawn locations")
    places = world.index
    shops = {k: w for k, w in weights.items() if places[k].kind == "shop"}
    roles = dict(config.roles)
    if not sum(shops.values()):
        roles.pop("shopkeeper", None)
    if not sum(roles.values()):
        raise ValueError("Shopkeepers need a spawn location with kind='shop'")
    people = []
    for i in range(config.count):
        role = choose(rng, roles)
        node = choose(rng, shops if role == "shopkeeper" else weights)
        language = choose(rng, config.languages)
        secondary = [
            lang
            for lang, weight in config.languages.items()
            if weight and lang != language and rng.random() < config.secondary_probability
        ]
        _, mean, radius, _, _ = ROLES[role]
        person = Human(
            id=f"p{i}",
            role=role,
            position=Position(at=node),
            language=language,
            secondary=secondary,
            speaker=choose(rng, config.speakers or dict.fromkeys(dict(CAST[language]), 1)),
            pace=round(min(2, max(0.5, rng.gauss(config.pace_mean, config.pace_std))), 2),
            patience=choose(rng, config.patience),
            verbosity=choose(rng, config.verbosity),
            density=config.density
            if config.density is not None
            else rng.betavariate(mean * 10, (1 - mean) * 10),
            radius=config.radius or radius,
            helpfulness=config.helpfulness
            if config.helpfulness is not None
            else rng.betavariate(*config.helpfulness_beta),
            disclosure=config.disclosure
            if config.disclosure is not None
            else rng.betavariate(*config.disclosure_beta),
        )
        learn(world, graph, person, rng)
        person.persona = make_persona(person, seed, config)
        if config.uncertain_memory:
            sample_memory(person, seed)
        people.append(person)
    return people
