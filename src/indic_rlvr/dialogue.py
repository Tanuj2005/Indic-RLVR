"""Conversational reasoning on one person's private subgraph."""

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import networkx as nx

from .language import Question


@dataclass
class Memory:
    human_id: str
    agent_id: str
    language: str
    target: str = ""
    cursor: str = ""
    # An interruption can describe a waypoint without replacing the main destination.
    subgoal: str = ""
    side_cursor: str = ""
    side_pending: str = ""
    saved_pending: str = ""
    last: str = ""
    history: list[tuple[str, str]] = field(default_factory=list)
    disclosed: set[tuple[str, ...]] = field(default_factory=set)
    state: str = "active"
    pending: str = ""
    held: Question | None = None
    asked: set[tuple[str, str]] = field(default_factory=set)
    recalled: set[tuple[str, ...]] = field(default_factory=set)
    confidence: float | None = None
    source: str = ""
    last_pace: float = 1
    retry: Question | None = None


@dataclass(frozen=True)
class Reply:
    text: str
    language: str
    status: str = "ok"
    audio: bytes | None = None
    transcript: str = ""
    source: str = "local"
    spoken: str = ""


def normalize(text):
    text = unicodedata.normalize("NFC", text).casefold()
    return re.sub(r"[\s.,?!।॥:]+", " ", text).strip()


def clean_transcript(text):
    """Narrow high-precision repair. Keep the original string on Reply.transcript."""
    return re.sub(r"(?<=\s)(?:खाघर|काघर|का\s+घऱ)(?=\s+(?:कहाँ|कहां|किधर))", "का घर", text)


def explicit_request(world, transcript):
    """Recover simple location requests without relying on model transliteration.

    Only match a whole name or a whole name inside a known question pattern.
    Never use the delivery location or give a person new knowledge.
    """
    text = normalize(clean_transcript(transcript))
    if re.fullmatch(r"(?:घर|मकान) (?:कहाँ|कहां|किधर)(?: पे| पर)?(?: है)?", text):
        return Question(intent="locate")
    if text in {
        "आगे",
        "और आगे",
        "उसके आगे",
        "उसके बाद क्या करना है",
        "वहाँ से आगे",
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
    if not matches and candidate != text and candidate:
        # Accept a surname only if it identifies exactly one public recipient.
        matches = [
            order
            for order in world.destinations.values()
            if any(
                len(normalize(n).split()) > 1 and normalize(n).split()[-1] == candidate
                for n in [order.name, *order.aliases]
            )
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


@dataclass
class Plan:
    """All and only the facts authorized for this turn."""

    action: str
    stops: list[str] = field(default_factory=list)
    endpoint: str = ""
    followup: bool = False
    confidence: float = 1
    source: str = ""
    continuing: bool = False
    origin: str = ""
    explaining: bool = False
    house_question: bool = False


def plan_turn(world, graph, human, memory, question, budget, rng, can_ask):
    """Keep a primary destination and a temporary route to a landmark."""
    args = (world, graph, human, memory, question, budget, rng, can_ask)
    explicit = resolve(world, human, question.target) if question.target else None
    asking_place = question.intent in ("locate", "route") and explicit in human.known
    continuing = question.intent in ("next", "affirm", "retry")
    detour = memory.target in world.destinations and (
        asking_place or (memory.side_cursor and continuing and not question.target)
    )
    if not detour:
        # An unrecognised place should not erase a previously established trip.
        if (
            memory.target in world.destinations
            and question.intent in ("locate", "route")
            and question.target
            and not explicit
        ):
            return Plan("clarify" if explicit is None else "unknown")
        old = memory.target
        plan = _advance(*args)
        if memory.target != old or question.intent in ("next", "affirm", "decline"):
            memory.subgoal = memory.side_cursor = memory.side_pending = memory.saved_pending = (
                ""
            )
        if asking_place:
            plan.explaining = bool(plan.origin)
        return plan

    primary, cursor, held = memory.target, memory.cursor, memory.held
    if not memory.side_cursor:
        memory.saved_pending = memory.pending
    if asking_place:
        memory.subgoal = explicit
        memory.side_cursor = memory.side_pending = ""
    memory.target, memory.cursor = memory.subgoal, memory.side_cursor
    memory.pending, memory.held = memory.side_pending, None
    plan = _advance(*args)
    plan.explaining = bool(plan.origin)
    memory.side_cursor = memory.cursor
    memory.side_pending = memory.pending
    memory.target, memory.cursor, memory.held = primary, cursor, held
    if memory.side_cursor == memory.subgoal or plan.action in (
        "here",
        "unknown",
        "arrive",
        "clarify",
    ):
        memory.side_cursor = memory.side_pending = ""
        memory.pending = memory.saved_pending
        memory.saved_pending = ""
    return plan


def _advance(world, graph, human, memory, question, budget, rng, can_ask):
    """Changes are staged in the manager's private copy of memory."""
    intent = question.intent
    if intent == "repeat":
        return Plan("repeat" if memory.last else "clarify")
    if intent == "certainty":
        if memory.confidence is None:
            return Plan("unknown")
        return Plan("certainty", confidence=memory.confidence, source=memory.source)
    if intent in (
        "identity",
        "age",
        "activity",
        "tenure",
        "social",
        "end",
        "greet",
        "language",
    ):
        return Plan(intent)
    if memory.pending == "delivery":
        held = memory.held
        memory.held = None
        memory.pending = ""
        if intent in ("affirm", "decline", "next", "route") and not question.target and held:
            question = held
            intent = question.intent
    if intent in ("affirm", "decline"):
        if memory.pending != "more" or intent == "decline":
            memory.pending = ""
            return Plan("ack")
        question = Question(intent="next")
    if intent == "retry":
        if not memory.retry:
            return Plan("repeat" if memory.last else "clarify")
        question = memory.retry
    intent = question.intent
    memory.pending = ""
    memory.retry = None
    if intent in ("clarify", "unknown"):
        return Plan(intent)
    target = resolve(world, human, question.target) if question.target else memory.target
    if not target:
        memory.target = memory.cursor = ""
        memory.confidence = None
        return Plan("clarify" if target is None or not question.target else "unknown")
    if target != memory.target:
        memory.cursor = ""
        memory.confidence = None
    memory.target = target
    exact = target in human.addresses
    referral = target in human.hints and not exact
    if (
        intent == "locate"
        and (exact or referral)
        and can_ask
        and human.persona.delivery_check
        and ("delivery", target) not in memory.asked
    ):
        memory.asked.add(("delivery", target))
        memory.pending = "delivery"
        memory.held = question
        return Plan("delivery")
    goal = world.destinations[target].location if exact else human.hints.get(target, target)
    via = resolve(world, human, question.via, landmark_only=True) if question.via else ""
    if question.via and not via:
        return Plan("clarify")
    if intent == "confirm" and (not via or not exact):
        return Plan("unknown")

    # A failed recall discloses nothing. A successful one sticks for this conversation.
    facts = []

    def remember(key, fact):
        if fact is None:
            return True
        if key not in memory.recalled:
            if fact.confidence < 0.25 or rng.random() >= fact.recall_probability:
                memory.retry = question
                memory.confidence = None
                return False
            memory.recalled.add(key)
        facts.append(fact)
        return True

    def finish(plan):
        if facts:
            weakest = min(facts, key=lambda f: f.confidence)
            plan.confidence, plan.source = weakest.confidence, weakest.source
        memory.confidence, memory.source = plan.confidence, plan.source
        return plan

    if (referral or exact) and not remember(
        ("destination", target), human.memories.get(target)
    ):
        return Plan("forgot", confidence=0.2)
    if intent == "confirm":
        memory.disclosed.add(("confirm", target, via, str(via == goal)))
        return finish(Plan("yes" if via == goal else "no"))

    def label(key):
        return world.index[key].label(memory.language)

    def endpoint(stops=None):
        if exact or referral:
            kind = "address" if exact else "ask"
            memory.disclosed.add((kind, target, goal))
            return finish(
                Plan(
                    "route", stops or [label(goal)], endpoint=kind, continuing=intent == "next"
                )
            )
        if goal == human.position.at and not human.position.progress:
            return Plan("here")
        if memory.cursor == goal:
            return Plan("arrive", [label(goal)])
        return Plan("unknown")

    if intent == "refer":
        return endpoint()
    origin = via or (memory.cursor if intent == "next" else "")
    if not origin and human.position.progress == 1:
        origin = human.position.towards
    on_road = not origin and human.position.towards and human.position.progress
    if on_road:
        origin = human.position.towards
        if (human.position.at, origin) not in human.roads:
            return endpoint() if referral or exact else Plan("unknown")
    origin = origin or human.position.at
    route = known_route(graph, human, origin, goal)
    if not route:
        return endpoint() if referral or exact else Plan("unknown")
    if on_road:
        route.insert(0, human.position.at)
    if len(route) == 1:
        if intent == "next" and referral and memory.cursor == goal:
            return finish(Plan("limit", [label(goal)]))
        return endpoint()
    steps = route[1 : budget + 1]
    edges = list(zip(route, steps))
    for a, b in edges:
        if not remember(("road", a, b), human.road_memories.get(a, {}).get(b)):
            return Plan("forgot", confidence=0.2)
    memory.disclosed.update(("road", a, b) for a, b in edges)
    memory.cursor = steps[-1]
    stops = [label(key) for key in steps]
    start = label(origin) if origin in human.known and not on_road else ""
    if memory.cursor == goal and (referral or exact):
        plan = endpoint(stops)
        plan.origin = start
        return plan
    plan = Plan("route", stops, continuing=intent == "next", origin=start)
    marker = (target, memory.cursor)
    if (
        memory.cursor != goal
        and can_ask
        and marker not in memory.asked
        and rng.random() < human.persona.initiative
    ):
        memory.pending = "more"
        memory.asked.add(marker)
        plan.followup = True
    return finish(plan)
