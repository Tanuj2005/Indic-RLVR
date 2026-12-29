"""One combined dialogue call, a fact review, and at most one corrective retry."""

import json
import os
import random
import re
import sys

from .dialogue import clean_transcript, explicit_request, normalize, plan_turn
from .grounding import approved, check_claims, location, private_view
from .language import Question, offline_question
from .sarvam import IntentParseError, ProviderError, debug_intent
from .speech import command, local_line


def trace(**values):
    """Explicitly opt in with DEBUG=2. Never pass authentication headers or audio here."""
    if os.getenv("INDIC_RLVR_DEBUG") == "2":
        line = json.dumps(values, ensure_ascii=False)
        key = os.getenv("SARVAM_API_KEY", "").strip()
        if key:
            line = line.replace(key, "[redacted]")
        print("[Indic-RLVR] " + line, file=sys.stderr, flush=True)


def local_request(world, human, text):
    # Restrict overrides to known question forms. A mention alone in a longer
    # utterance, such as "I already passed the park", shouldn't change the route.
    simple = explicit_request(world, text) or command(text)
    if simple:
        return simple
    clean = normalize(text)
    if clean in ("hello", "hi", "नमस्ते", "thanks", "bye", "goodbye", "धन्यवाद"):
        return offline_question(clean)
    candidate = re.sub(r"^(?:where is |how do i (?:reach|get to) )", "", clean)
    candidate = re.sub(
        r" (?:कहाँ|कहां|किधर)(?: पे| पर)?(?: है| हैं)?$| (?:कैसे जाऊँ|कैसे जाएँ|कैसे पहुंचूं|कैसे पहुँचूँ)$",
        "",
        candidate,
    )
    if candidate:
        places = world.index
        ids = [
            k
            for k in human.known
            if candidate
            in {
                normalize(v)
                for v in [places[k].name, *places[k].aliases, *places[k].names.values()]
            }
        ]
        if len(ids) == 1:
            return Question(intent="locate", target=places[ids[0]].label(human.language))
        if len(ids) > 1:
            return Question(intent="clarify")
    return None


def talk(sim, human, memory, message, live, budget, rng_key, can_ask):
    provider = sim.provider if live else None
    writer = provider if sim.natural_speech else None
    structured = isinstance(message, Question)
    text = "" if structured else clean_transcript(message)
    question = message if structured else local_request(sim.world, human, text)
    lang = memory.language
    pronunciation = sim.pronunciations.get(lang, {})
    trace(
        transcript=message if not structured else question.model_dump(),
        normalized=text,
        primary=location(sim.world, memory.target, lang),
        subgoal=location(sim.world, memory.subgoal, lang),
        at=location(sim.world, human.position.at, lang),
    )

    def stage(q):
        # This memory belongs to a single staged turn. Rewrites never resample
        # knowledge, advance the route a second time or spend extra patience.
        plan = plan_turn(
            sim.world,
            sim.graph,
            human,
            memory,
            q,
            budget,
            random.Random(repr(rng_key)),
            can_ask,
        )
        plan.house_question = (
            q.intent == "locate"
            and not q.target
            and plan.action == "clarify"
            and any(w in text.lower() for w in ("घर", "मकान", "house"))
        )
        return plan

    if not writer or not getattr(writer, "supports_turn", hasattr(writer, "respond")):
        if not question:
            if provider:
                public = [d.name for d in sim.world.destinations.values()]
                question = provider.understand(text, memory.history, public)
            else:
                question = offline_question(text)
        plan = stage(question)
        if writer and hasattr(writer, "compose"):
            from .legacy import realize

            line = realize(plan, human, memory, sim.world, writer, text)
            return question, plan, line, "custom"
        return question, plan, local_line(plan, human, memory), "local"

    scene = private_view(sim.world, human, memory, pronunciation)
    scene.update(
        utterance=text,
        road_budget=budget,
        public_recipients=[d.name for d in sim.world.destinations.values()],
    )
    plan = stage(question) if question else None
    if plan and plan.action == "repeat":
        return question, plan, memory.last, "repeat"
    selected = "local" if question else "model"
    feedback = None
    for attempt in (1, 2):
        if plan:
            scene["interpreted_question"] = question.model_dump()
            scene["planned"] = approved(plan, human, memory, sim.world, pronunciation)
        if feedback:
            scene["correction"] = feedback
        try:
            proposed, line = writer.respond(json.dumps(scene, ensure_ascii=False))
            if not plan:
                question = proposed
                plan = stage(question)
            if plan.action == "repeat":
                return question, plan, memory.last, "repeat"
            facts = approved(plan, human, memory, sim.world, pronunciation)
            trace(attempt=attempt, draft=line, approved_facts=facts)
            category, reason = check_claims(line, plan, sim.world, lang, pronunciation)
            if not category:
                check = {"approved_facts": facts, "candidate": line, "question": text}
                passed, detail = writer.review(json.dumps(check, ensure_ascii=False))
                if passed is True:
                    debug_intent(f"selected={question.intent} source={selected}")
                    return question, plan, line.strip(), "model"
                category = "factual review"
                reason = (
                    detail or "Answer only with the approved facts. Preserve the endpoint type."
                )
            feedback = {"rejected_line": line, "reason": reason}
            debug_intent(f"attempt={attempt} rejected={category}")
            trace(rejected=reason)
        except IntentParseError as error:
            debug_intent(f"attempt={attempt} rejected={error}")
            feedback = {
                "reason": "Return the requested JSON fields exactly. Do not echo input fields."
            }
        except ProviderError as exc:
            trace(provider_failure=str(exc))
            if not plan:
                raise
            debug_intent("speech rejected=provider error")
            break
    if not plan:
        raise IntentParseError("Sarvam returned an invalid intent. No turn was spent.")
    debug_intent(f"selected={question.intent} source={selected}")
    return question, plan, local_line(plan, human, memory), "local"
