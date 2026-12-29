"""Serialize a pedestrian's private map and check claims against this turn's facts."""

import re
import unicodedata
from dataclasses import asdict

from .dialogue import normalize


def location(world, key, lang):
    if key in world.destinations:
        return world.destinations[key].name
    if key in world.index:
        return world.index[key].label(lang)
    return ""


def private_view(world, human, memory, pronunciation):
    """Only this human's own roads, place names and associations cross the API boundary."""
    lang = memory.language
    places = world.index

    def label(key):
        return places[key].label(lang)

    def confidence(fact):
        if fact is None:
            return 1
        return fact.confidence

    landmarks = []
    for node in human.known:
        place = places[node]
        landmarks.append(
            dict(
                name=label(node),
                spoken=pronunciation.get(label(node), label(node)),
                kind=place.kind,
                aliases=place.aliases,
                description=place.description,
            )
        )
    roads = [
        [label(a), label(b), confidence(human.road_memories.get(a, {}).get(b))]
        for a, b in human.roads
    ]
    knowledge = []
    for key in dict.fromkeys([*human.addresses, *human.hints]):
        order = world.destinations[key]
        exact = key in human.addresses
        knowledge.append(
            dict(
                recipient=order.name,
                aliases=order.aliases,
                relation="address" if exact else "ask",
                landmark=label(order.location if exact else human.hints[key]),
                confidence=confidence(human.memories.get(key)),
            )
        )
    position = human.position
    here = label(position.at) if position.at in human.known else "unfamiliar location"
    if position.towards and position.progress:
        toward = label(position.towards) if position.towards in human.known else "unknown"
        here = toward if position.progress == 1 else f"on the road from {here} toward {toward}"
    return dict(
        language=lang,
        local=human.persona.model_dump(),
        occupation=human.role,
        current_location=here,
        landmarks=landmarks,
        directed_roads_from_to_confidence=roads,
        knowledge=knowledge,
        primary_objective=location(world, memory.target, lang),
        last_route_step=location(world, memory.cursor, lang),
        current_subgoal=location(world, memory.subgoal, lang),
        pending_question=memory.pending,
        history=memory.history[-4:],
    )


def approved(plan, person, memory, world, pronunciation):
    facts = asdict(plan)
    facts["offer_more"] = facts.pop("followup")
    facts["spoken_names"] = {
        s: pronunciation[s] for s in [plan.origin, *plan.stops] if s in pronunciation
    }
    facts["language"] = memory.language
    facts["primary_objective"] = location(world, memory.target, memory.language)
    facts["subgoal"] = location(world, memory.subgoal, memory.language)
    key = {
        "identity": "name",
        "tenure": "years_local",
        "age": "age",
        "activity": "activity",
    }.get(plan.action)
    if key:
        facts["personal_detail"] = getattr(person.persona, key)
    if plan.action == "social":
        facts["mood"] = person.persona.mood
    return facts


def check_claims(line, plan, world, lang, pronunciation):
    """Catch clear conflicts. Leave idioms, script variants and paraphrases to review."""
    if not isinstance(line, str) or not line.strip() or len(line) > 650:
        return "form", "Return a single short, non-empty spoken answer."
    if re.search(r"\[P\d+\]|https?://|<[^>]+>|\{.*\}", line):
        return "form", "Write speech only. Use actual place names."
    if (
        plan.action == "route"
        and plan.endpoint != "ask"
        and re.search(
            r"\bask (?:there|someone|at|around)|पूछ(?:ने|ना|िए|िये|ो|ें| ल| के| कर)", line, re.I
        )
    ):
        return "early referral", "Do not tell them to ask anyone here. This is a route step."
    if plan.action == "route" and re.search(
        r"\b(?:turn|take a|go) (?:left|right)\b|(?:बाएँ|दाएँ|बाएं|दाएं|बायें|दायें)\s*(?:मुड़|जा|ले)",
        line,
        re.I,
    ):
        return "unsupported turn", "Use landmark connections only, without left or right."
    # Match whole names, longest first, so 'Park' cannot shadow 'Peepal Park'.
    names = {}
    for place in world.landmarks:
        for name in [
            place.name,
            *place.aliases,
            *place.names.values(),
            pronunciation.get(place.label(lang), ""),
        ]:
            if name:
                names.setdefault(normalize(name), set()).add(place.label(lang))
    allowed = set(plan.stops)
    if plan.origin:
        allowed.add(plan.origin)
    rest = " " + normalize(line) + " "
    for label in sorted(names, key=len, reverse=True):
        token = " " + label + " "
        if token in rest:
            if not names[label] & allowed:
                return (
                    "extra landmark",
                    "Remove the unapproved place '"
                    + label
                    + "'. Only mention the approved origin and stops.",
                )
            rest = rest.replace(token, " ")
    if plan.action not in ("age", "tenure", "identity"):
        numbers = {unicodedata.digit(c) for c in rest if c.isdecimal()}
        if numbers:
            return "extra number", "Remove invented numbers, distances or times."
    if plan.explaining and len(plan.stops) == 1:
        # Explicitly handle the previous circular answer even if the reviewer would pass it.
        text = normalize(line)
        for name in [plan.stops[0], pronunciation.get(plan.stops[0], "")]:
            if name and text in {
                normalize(name + " " + suffix)
                for suffix in ("जाना", "जाइए", "जाओ", "चले जाइए", "जाइये", "")
            }:
                return (
                    "circular direction",
                    "Explain how the road connects the origin to the landmark.",
                )
    return "", ""
