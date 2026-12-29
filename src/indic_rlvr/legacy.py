"""Compatibility for third-party providers using the 0.2 compose/verify protocol."""

import json
import re

from .dialogue import normalize
from .sarvam import ProviderError, debug_intent
from .speech import local_line

SLOT = re.compile(r"\[P[0-9]+\]")


def contract(plan, person, memory):
    p = person.persona
    # Keep place names outside the generator. Each placeholder must appear once.
    profile = dict(
        role=person.role,
        tone=p.tone,
        formality=p.formality,
        mood=p.mood,
        length=p.talkativeness,
        code_mix=p.code_mix,
    )
    personal = {
        "identity": p.name,
        "age": p.age,
        "tenure": p.years_local,
        "activity": p.activity,
    }
    if plan.action in personal:
        profile[plan.action] = personal[plan.action]
    strength = (
        "sure"
        if plan.confidence >= 0.85
        else "tentative"
        if plan.confidence >= 0.55
        else "very uncertain"
    )
    return dict(
        language=memory.language,
        profile=profile,
        action=plan.action,
        places=[f"[P{i}]" for i in range(len(plan.stops))],
        endpoint=plan.endpoint,
        continue_from_previous=plan.continuing,
        ask_if_more=plan.followup,
        confidence=strength,
        source=plan.source,
    )


def allowed(line, rules, world):
    """Reject broken slots, made-up numbers and literal map names before review."""
    if not isinstance(line, str) or not 1 <= len(line.strip()) <= 450:
        return False
    if SLOT.findall(line) != rules["places"]:
        return False
    rest = SLOT.sub(" ", line)
    if re.search(r"[\[\]{}<>\n\r*_#]|https?://", rest):
        return False
    numbers = re.findall(r"\d+", rest)
    if numbers and (
        rules["action"] not in ("age", "tenure")
        or [int(n) for n in numbers] != [rules["profile"][rules["action"]]]
    ):
        return False
    if rules["action"] == "identity" and normalize(
        rules["profile"]["identity"]
    ) not in normalize(line):
        return False
    if (rules["ask_if_more"] or rules["action"] == "delivery") and "?" not in line:
        return False
    words = " " + normalize(rest) + " "
    for landmark in world.landmarks:
        for name in (landmark.name, *landmark.aliases, *landmark.names.values()):
            if normalize(name) and " " + normalize(name) + " " in words:
                return False
    return True


def realize(plan, person, memory, world, provider, transcript):
    fallback = local_line(plan, person, memory)
    if not provider or plan.action == "repeat" or not hasattr(provider, "compose"):
        return fallback
    rules = contract(plan, person, memory)
    encoded = json.dumps(rules, ensure_ascii=False)
    try:
        for attempt in range(2):
            line = provider.compose(encoded, transcript, tuple(memory.history[-3:]), attempt)
            if not allowed(line, rules, world):
                debug_intent("speech rejected=invalid form or unapproved detail")
                continue
            if not provider.verify(encoded, line):
                debug_intent("speech rejected=semantic review")
                continue
            debug_intent("speech source=model")
            return SLOT.sub(lambda m: plan.stops[int(m[0][2:-1])], line.strip())
    except ProviderError:
        debug_intent("speech rejected=provider error")
    debug_intent("speech source=local")
    return fallback
