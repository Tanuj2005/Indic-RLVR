"""Stable, seedable identity. No biography API call or knowledge of the map needed."""

import random
from typing import Literal

from pydantic import Field, model_validator

from .world import Id, Probability, Record

# Pairs of (voice, fictional first name). Bulbul v4 Flash, SDK 0.1.54a1.
# Speaker IDs use "or" for Odia. Both speech APIs accept "od-IN".
CAST = {
    "en-IN": [
        ("dev_en_conversational", "Kabir"),
        ("roopa_en_conversational", "Meera"),
        ("deven_en_conversation", "Aman"),
        ("simran_en_conversation", "Neha"),
    ],
    "hi-IN": [
        ("aditya_hi_conversational", "Aman"),
        ("kavya_hi_conversational", "Nisha"),
        ("roopa_hi_conversational", "Meera"),
        ("amit_hi_conversational", "Ravi"),
        ("ritu_hi_conversation", "Rekha"),
        ("kabir_hi_conversational", "Imran"),
    ],
    "bn-IN": [("arnab_bn_conversation", "Suman"), ("roopa_bn_conversational", "Mita")],
    "ta-IN": [("arun_ta_customer", "Karthik"), ("nila_ta_customer", "Priya")],
    "te-IN": [("charan_te_companion", "Kiran"), ("pooja_te_conversation", "Divya")],
    "kn-IN": [("chetan_kn_conversation", "Kiran"), ("chaitra_kn_conversation", "Deepa")],
    "ml-IN": [("midhun_ml_companion", "Arun"), ("anagha_ml_companion", "Anu")],
    "mr-IN": [("nilesh_mr_conversation", "Prasad"), ("ishita_mr_conversational", "Asha")],
    "gu-IN": [("bhavik_gu_conversation", "Jay"), ("pooja_gu_conversational", "Hetal")],
    "pa-IN": [("anand_pa_conversation", "Gurpreet"), ("harpreet_pa_narration", "Simran")],
    "od-IN": [("niranjan_or_companion", "Manoj"), ("rashmita_or_companion", "Mita")],
}

ACTIVITIES = {
    "resident": ["taking a walk", "waiting for a friend", "running errands"],
    "shopkeeper": ["checking stock", "arranging goods", "taking a break"],
    "driver": ["waiting for a passenger", "taking a break"],
    "visitor": ["visiting a friend", "looking around"],
    "pedestrian": ["on a walk", "on the way to work"],
}
Tone = Literal["warm", "reserved", "direct", "easygoing"]
Length = Literal["brief", "balanced", "chatty"]


class Persona(Record):
    name: Id
    age: int = Field(default=35, ge=18, le=100)
    years_local: int = Field(default=0, ge=0)
    activity: Id = "taking a break"
    tone: Tone = "warm"
    formality: Literal["casual", "polite"] = "polite"
    mood: Literal["relaxed", "cheerful", "tired", "busy"] = "relaxed"
    talkativeness: Length = "balanced"
    code_mix: bool = False
    initiative: Probability = 0.5
    delivery_check: bool = False

    @model_validator(mode="after")
    def check_years(self):
        if self.years_local > self.age:
            raise ValueError("Local experience cannot exceed age")
        return self


class Recollection(Record):
    confidence: Probability = 1
    recall_probability: Probability = 1
    source: Literal["firsthand", "neighbour", "memory"] = "firsthand"
    days_since: int = Field(default=0, ge=0)


def make_persona(person, seed, config=None):
    """Separate random stream so changing the style doesn't change the world."""
    rng = random.Random(f"identity:{seed}:{person.id}")
    names = dict(CAST[person.language])
    name = names.get(person.speaker, rng.choice(list(names.values())))
    # Avoid giving everyone with the same synthetic voice the same name.
    groups = (
        (
            "Kabir Aman Ravi Imran Karthik Arun Prasad Jay Manoj".split(),
            "Rohan Dev Vijay Mohan Rahul Arjun Sanjay Sameer Naveen Suresh Vivek Arif".split(),
        ),
        (
            "Meera Neha Nisha Rekha Mita Priya Divya Deepa Anu Asha Hetal".split(),
            "Riya Aditi Pooja Anjali Seema Jyoti Kavita Simran Kiran Geeta Sana Isha".split(),
        ),
    )
    for first_names, extras in groups:
        if name in first_names:
            name = random.Random(f"name:{seed}:{person.id}").choice([name, *extras])
            break
    age = rng.randint(21, 67)
    local = person.role in ("shopkeeper", "resident")
    style = Persona(
        name=name,
        age=age,
        years_local=rng.randint(1, age - 16) if local else 0,
        activity=rng.choice(ACTIVITIES[person.role]),
        tone=rng.choice(["warm", "reserved", "direct", "easygoing"]),
        formality=rng.choice(["casual", "polite"]),
        mood=rng.choice(["relaxed", "cheerful", "tired", "busy"]),
        talkativeness=rng.choice(["brief", "balanced", "chatty"]),
        code_mix=person.language == "hi-IN" and rng.random() < 0.25,
        initiative=rng.uniform(0.25, 0.8),
        delivery_check=bool(
            config and config.delivery_checks and local and rng.random() < 0.35
        ),
    )
    if config:
        if config.talkativeness:
            style.talkativeness = config.talkativeness
        if config.initiative is not None:
            style.initiative = config.initiative
    return style


def sample_memory(person, seed):
    """Sample confidence once per known fact. Store even the source and age."""
    rng = random.Random(f"knowledge:{seed}:{person.id}")

    def fact(source):
        days = rng.randint(0, 180)
        base = {"firsthand": 0.97, "memory": 0.82, "neighbour": 0.69}[source]
        confidence = min(1, base + rng.uniform(-0.12, 0.1) - days / 1100)
        return Recollection(
            source=source,
            days_since=days,
            confidence=round(confidence, 2),
            recall_probability=round(0.76 + 0.23 * confidence, 2),
        )

    for key in person.addresses:
        person.memories[key] = fact(
            "firsthand" if person.role in ("resident", "shopkeeper") else "memory"
        )
    for key in person.hints:
        person.memories[key] = fact("neighbour")
    person.road_memories = {}
    for a, b in person.roads:
        person.road_memories.setdefault(a, {})[b] = fact(
            "firsthand" if a == person.anchor.at else "memory"
        )


def voice(person, language):
    if language == person.language:
        return person.speaker
    return CAST[language][0][0]


def speaking_pace(person, confidence, turn):
    # Small natural changes across turns. A repetition keeps its original pace.
    jitter = random.Random(f"{person.id}:{turn}").uniform(-0.025, 0.025)
    mood = {"busy": 0.045, "tired": -0.045}.get(person.persona.mood, 0)
    pace = person.pace + mood + jitter - (0.065 if confidence < 0.8 else 0)
    return round(max(0.5, min(2, pace)), 2)
