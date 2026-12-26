"""Conversational reasoning on one person's private subgraph."""

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import networkx as nx

from .language import PHRASES, Question


@dataclass
class Memory:
    human_id: str
    agent_id: str
    language: str
    target: str = ""
    cursor: str = ""
    last: str = ""
    history: list[tuple[str, str]] = field(default_factory=list)
    disclosed: set[tuple[str, ...]] = field(default_factory=set)
    state: str = "active"


@dataclass(frozen=True)
class Reply:
    text: str
    language: str
    status: str = "ok"
    audio: bytes | None = None
    transcript: str = ""


def normalize(text):
    text = unicodedata.normalize("NFC", text).casefold()
    return re.sub(r"[\s.,?!।॥:]+", " ", text).strip()


def explicit_request(world, transcript):
    """Recover simple location requests without relying on model transliteration.

    Only match a whole name or a whole name inside a known question pattern.
    Never use the delivery location or give a person new knowledge.
    """
    text = normalize(transcript)
    if text in {
        "आगे",
        "फिर",
        "फिर क्या",
        "उसके बाद",
        "उसके बाद क्या",
        "फिर कहाँ",
        "आगे कहाँ जाना है",
        "उसके बाद कहाँ जाना है",
        "आगे क्या",
        "आगे बताइए",
        "आगे बताओ",
        "what next",
        "next",
    }:
        return Question(intent="next")
    if text in {"दोहराएँ", "दोहराओ", "फिर से बताइए", "repeat"}:
        return Question(intent="repeat")
    # Strip common conversational wrappers, then match the entire remaining
    # name against public aliases. A mention inside a different question is
    # insufficient to select a person.
    candidate = re.sub(
        r"^(?:where is |where does |मुझे |बताइए |भैया |क्या आपको पता है |आपको पता है )",
        "",
        text,
    )
    candidate = re.sub(r" (?:आपको )?पता है(?: क्या)?$", "", candidate)
    candidate = re.sub(
        r"(?: lives?|(?: का घर| का पता| की दुकान)? (?:कहाँ|कहां|किधर)"
        r"(?: पे| पर)?(?: रहत[ेीा])?(?: है| हैं)?| का पता (?:बताओ|बताइए))$",
        "",
        candidate,
    )
    matches = [
        order
        for order in world.destinations.values()
        if candidate in {normalize(n) for n in [order.name, *order.aliases]}
    ]
    if len(matches) > 1:
        return Question(intent="clarify")
    if matches:
        return Question(intent="locate", target=matches[0].name)
    return None


def resolve(world, human, query, *, landmark_only=False):
    """Match only names this human recognizes, never guess between tied names."""
    names = {}
    places = world.index
    for key in human.known:
        place = places[key]
        names[key] = [place.name, *place.aliases, *place.names.values()]
    if not landmark_only:
        for key in [*human.addresses, *human.hints]:
            order = world.destinations[key]
            names[key] = [order.name, *order.aliases]
    if query in names:
        return query
    text = normalize(query)
    scores = {}
    for key, labels in names.items():
        for label in labels:
            label = normalize(label)
            if not label:
                continue
            if f" {label} " in f" {text} ":
                score = 1 + len(label)
            elif len(text) >= 5:
                score = SequenceMatcher(None, text, label).ratio()
            else:
                continue
            if score >= 0.88:
                scores[key] = max(scores.get(key, 0), score)
    best = max(scores.values(), default=0)
    matches = [key for key, score in scores.items() if best - score < 0.04]
    if len(matches) > 1:
        return None
    return matches[0] if matches else ""


def known_route(graph, human, origin, goal):
    """No fallback to a global route, even if the known path is longer."""
    local = graph.edge_subgraph(human.roads)
    if origin == goal and goal in human.known:
        return [goal]
    try:
        return nx.shortest_path(local, origin, goal, weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []


def answer(world, graph, human, memory, question, budget):
    phrases = PHRASES[memory.language]
    intent = question.intent
    if intent == "repeat":
        return memory.last or phrases["clarify"]
    if intent in ("end", "greet", "clarify", "unknown", "language"):
        return phrases[intent]
    target = resolve(world, human, question.target) if question.target else memory.target
    if target is None:
        memory.target = memory.cursor = ""
        return phrases["clarify"]
    if not target and not question.target:
        return phrases["clarify"]
    if not target:
        memory.target = memory.cursor = ""
        return phrases["unknown"]
    if target != memory.target:
        memory.cursor = ""
    memory.target = target
    exact = target in human.addresses
    referral = target in human.hints and not exact
    if exact:
        goal = world.destinations[target].location
    else:
        goal = human.hints.get(target, target)

    via = resolve(world, human, question.via, landmark_only=True) if question.via else ""
    if question.via and not via:
        return phrases["clarify"]
    if intent == "confirm":
        if not via or not exact:
            return phrases["unknown"]
        memory.disclosed.add(("confirm", target, via, str(via == goal)))
        return phrases["yes" if via == goal else "no"]

    def label(key):
        return world.index[key].label(memory.language)

    def endpoint():
        if referral:
            memory.disclosed.add(("ask", target, goal))
            return phrases["ask"].format(label(goal))
        if exact:
            memory.disclosed.add(("address", target, goal))
            return phrases["address"].format(label(goal))
        return (
            phrases["here"]
            if goal == human.position.at and not human.position.progress
            else phrases["unknown"]
        )

    if intent == "refer":
        return endpoint()
    origin = via or (memory.cursor if intent == "next" else "")
    if not origin and human.position.progress == 1:
        origin = human.position.towards
    on_road = not origin and human.position.towards and human.position.progress
    if on_road:
        origin = human.position.towards
        if (human.position.at, origin) not in human.roads:
            return endpoint() if referral or exact else phrases["unknown"]
    origin = origin or human.position.at
    route = known_route(graph, human, origin, goal)
    if not route:
        return endpoint() if referral or exact else phrases["unknown"]
    if on_road:
        route.insert(0, human.position.at)
    if len(route) == 1:
        return endpoint()
    steps = route[1 : budget + 1]
    for a, b in zip(route, steps):
        memory.disclosed.add(("road", a, b))
    memory.cursor = steps[-1]
    message = phrases["go"].format(", ".join(label(key) for key in steps))
    if memory.cursor == goal and (referral or exact):
        message += " " + endpoint()
    return message
