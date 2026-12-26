"""Ground truth belongs to the simulator. Distances are in metres by convention."""

from pathlib import Path
from typing import Annotated

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field, model_validator

Id = Annotated[str, Field(min_length=1, max_length=120)]
Probability = Annotated[float, Field(ge=0, le=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class Landmark(Record):
    id: Id
    name: Id
    kind: str = "landmark"
    x: float | None = None
    y: float | None = None
    aliases: list[str] = []
    names: dict[str, str] = {}  # optional localized sign names
    salience: Probability = 0.25
    description: str = ""
    metadata: dict = {}

    def label(self, language: str) -> str:
        return self.names.get(language, self.name)


class Road(Record):
    start: Id
    end: Id
    distance: float = Field(default=1, gt=0)
    both_ways: bool = True
    open: bool = True
    name: str = ""
    metadata: dict = {}


class Destination(Record):
    name: Id  # the public request, e.g. "Ananya Rao"
    location: Id  # private address
    aliases: list[str] = []


class Position(Record):
    at: Id
    towards: Id | None = None
    progress: Probability = 0

    @model_validator(mode="after")
    def check_edge(self):
        if self.progress and not self.towards:
            raise ValueError("A road position needs a second endpoint")
        return self


class WorldGraph(Record):
    landmarks: list[Landmark] = Field(min_length=1)
    roads: list[Road]
    destinations: dict[Id, Destination] = {}

    @model_validator(mode="after")
    def validate_world(self):
        nodes = self.index
        if len(nodes) != len(self.landmarks):
            raise ValueError("Landmark IDs must be unique")
        seen = set()
        for road in self.roads:
            a, b = road.start, road.end
            if a not in nodes or b not in nodes or a == b:
                raise ValueError(f"Invalid road {a} -> {b}")
            arcs = [(a, b), (b, a)] if road.both_ways else [(a, b)]
            for arc in arcs:
                if arc in seen:
                    raise ValueError(f"Duplicate road {arc}")
                seen.add(arc)
        for key, dest in self.destinations.items():
            if key in nodes or dest.location not in nodes:
                raise ValueError(f"Invalid destination {key}. Use a separate ID for the order.")
        return self

    @property
    def index(self):
        return {place.id: place for place in self.landmarks}

    def network(self) -> nx.DiGraph:
        graph = nx.DiGraph()
        graph.add_nodes_from(self.index)
        for road in self.roads:
            if road.open:
                graph.add_edge(road.start, road.end, weight=road.distance)
                if road.both_ways:
                    graph.add_edge(road.end, road.start, weight=road.distance)
        return graph

    @classmethod
    def from_json(cls, path):
        return cls.model_validate_json(Path(path).read_text(encoding="utf-8-sig"))

    @classmethod
    def from_networkx(cls, graph, destinations=None):
        """Each graph node becomes a landmark. Name unnamed junctions in your simulator."""
        if graph.is_multigraph():
            raise ValueError("Collapse parallel roads before import")
        places = []
        for key, data in graph.nodes(data=True):
            degree = len(set(graph.to_undirected(as_view=True).neighbors(key)))
            kind = "dead end" if degree == 1 else "junction" if degree > 2 else "landmark"
            places.append(
                Landmark(
                    id=str(key),
                    name=data.get("name", str(key)),
                    kind=data.get("kind", kind),
                    x=data.get("x"),
                    y=data.get("y"),
                    aliases=data.get("aliases", []),
                    names=data.get("names", {}),
                    salience=data.get("salience", 0.25),
                )
            )
        roads = [
            Road(
                start=str(a),
                end=str(b),
                both_ways=not graph.is_directed(),
                distance=d.get("distance", d.get("weight", 1)),
                open=d.get("open", True),
            )
            for a, b, d in graph.edges(data=True)
        ]
        return cls(landmarks=places, roads=roads, destinations=destinations or {})


def check_position(graph, position):
    if position.at not in graph or (
        position.towards and not graph.has_edge(position.at, position.towards)
    ):
        raise ValueError(f"Position is outside the road network: {position}")


def distances(graph, position):
    """Shortest travel distances from a landmark or an interior point of a road."""
    check_position(graph, position)
    a, b, fraction = position.at, position.towards, position.progress
    if not b or fraction == 0:
        return nx.single_source_dijkstra_path_length(graph, a, weight="weight")
    starts = {b: (1 - fraction) * graph[a][b]["weight"]}
    if graph.has_edge(b, a):
        starts[a] = fraction * graph[b][a]["weight"]
    result = {}
    for node, offset in starts.items():
        for key, cost in nx.single_source_dijkstra_path_length(
            graph, node, weight="weight"
        ).items():
            result[key] = min(result.get(key, float("inf")), cost + offset)
    return result
