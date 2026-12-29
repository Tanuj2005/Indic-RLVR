"""One manager per simulation episode. This module has no web dependencies."""

import asyncio
import copy
import random
import threading
import time
from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from pydantic import TypeAdapter

from .conversation import talk, trace
from .dialogue import Memory, Reply
from .language import LANGUAGES, PHRASES, Question
from .personality import make_persona, speaking_pace, voice
from .population import Human, generate
from .sarvam import debug_intent
from .speech import pronounce
from .world import Position, check_position


class PedestrianManager:
    def __init__(
        self,
        world,
        *,
        seed=0,
        provider=None,
        session_timeout=120,
        natural_speech=True,
        pronunciations=None,
    ):
        self.world = world
        self.graph = world.network()
        self.provider = provider
        self.natural_speech = natural_speech
        self.pronunciations = pronunciations or {}
        self.session_timeout = session_timeout
        self._lock = threading.RLock()
        self._initial = {}
        self._config = None
        self.reset(seed)

    def reset(self, seed=None, *, regenerate=False):
        with self._lock:
            if seed is not None:
                self.seed = seed
            self.sessions = {}
            self._used = {}
            self._cache = OrderedDict()
            self._paused = {}
            self._stats = {"conversations": 0, "turns": 0, "audio_turns": 0, "latency_s": 0.0}
            self.people = copy.deepcopy(self._initial)
            if regenerate and self._config:
                self.generate_population(self._config)

    def add_human(self, human):
        with self._lock:
            if human.id in self.people:
                raise ValueError("Human ID already exists")
            human = human.model_copy(deep=True)
            human.validate_against(self.world, self.graph)
            if not human.persona:
                human.persona = make_persona(human, self.seed)
            self.people[human.id] = human.model_copy(deep=True)
            self._initial[human.id] = human.model_copy(deep=True)

    def generate_population(self, config):
        with self._lock:
            if self.sessions:
                raise ValueError("Reset before replacing a population")
            generated = generate(self.world, self.graph, config, self.seed)
            self._replace(generated)
            self._config = config.model_copy(deep=True)

    def _replace(self, people):
        if len({h.id for h in people}) != len(people):
            raise ValueError("Duplicate human ID")
        for human in people:
            if not human.persona:
                human.persona = make_persona(human, self.seed)
            human.validate_against(self.world, self.graph)
        self._initial = {h.id: h for h in people}
        self.people = copy.deepcopy(self._initial)

    def export_population(self, path):
        data = TypeAdapter(list[Human]).dump_json(list(self.people.values()), indent=2)
        Path(path).write_bytes(data)

    def load_population(self, path):
        with self._lock:
            if self.sessions:
                raise ValueError("Reset before loading a population")
            self._replace(TypeAdapter(list[Human]).validate_json(Path(path).read_bytes()))
            self._config = None

    def update_position(self, human_id, position: Position):
        with self._lock:
            check_position(self.graph, position)
            self.people[human_id].position = position.model_copy()

    def start_conversation(self, human_id, agent_id="agent", language=None):
        with self._lock:
            person = self.people[human_id]
            code = language or person.language
            if code not in LANGUAGES:
                raise ValueError("Unsupported language")
            sid = uuid4().hex
            self.sessions[sid] = Memory(human_id, agent_id, code)
            self._stats["conversations"] += 1
            return sid

    def suspend(self, sid):
        with self._lock:
            if self.sessions[sid].state != "active":
                raise ValueError("Conversation is inactive")
            self.sessions[sid].state = "suspended"
            self._paused[sid] = time.monotonic()

    def resume(self, sid):
        with self._lock:
            if self.sessions[sid].state != "suspended":
                raise ValueError("Conversation is not suspended")
            if time.monotonic() - self._paused.pop(sid) > self.session_timeout:
                self.end_conversation(sid)
                raise ValueError("Session expired")
            self.sessions[sid].state = "active"

    def end_conversation(self, sid):
        with self._lock:
            self.sessions[sid].state = "ended"
            self._paused.pop(sid, None)

    def interact_text(self, sid, text, *, language=None, request_id=None, live=False):
        if not isinstance(text, str) or not text.strip() or len(text) > 500:
            raise ValueError("Expected a question of 1 to 500 characters")
        return self._turn(sid, text, language, request_id, live)

    def ask(self, sid, question: Question, *, language=None, request_id=None):
        return self._turn(sid, question, language, request_id, False)

    def interact(self, sid, wav: bytes, *, language=None, request_id=None):
        """Voice input and output. A live provider is required."""
        return self._turn(sid, wav, language, request_id, True)

    async def ainteract(self, *args, **kwargs):
        return await asyncio.to_thread(self.interact, *args, **kwargs)

    async def ainteract_text(self, *args, **kwargs):
        return await asyncio.to_thread(self.interact_text, *args, **kwargs)

    def _turn(self, sid, message, language, request_id, live):
        # Serialize changes within one simulator. Independent managers run concurrently.
        with self._lock:
            key = (sid, request_id)
            if request_id and key in self._cache:
                return self._cache[key]
            start = time.monotonic()
            memory = copy.deepcopy(self.sessions[sid])
            if memory.state != "active":
                raise ValueError("Conversation is inactive")
            person = self.people[memory.human_id]
            code = language or memory.language
            if code not in LANGUAGES:
                raise ValueError("Unsupported language")
            if live and not self.provider:
                raise ValueError("Set a speech provider for live interactions")
            if isinstance(message, bytes):
                message = self.provider.listen(message, code)
            transcript = message if isinstance(message, str) else message.model_dump_json()
            pair = (memory.agent_id, person.id)
            count = self._used.get(pair, 0)
            willing = random.Random(repr((self.seed, pair))).random() < person.helpfulness
            status = "ok"
            pace = person.pace
            source = "local"
            if code != memory.language:
                memory.last = ""  # Never send an old-language line to a new voice locale.
            memory.language = code
            if count >= person.patience:
                memory.language = person.language
                text = PHRASES[person.language]["refuse"]
                status = "refused"
            elif code not in [person.language, *person.secondary]:
                memory.language = person.language
                text = PHRASES[person.language]["language"]
                status = "language"
            elif not willing:
                text = PHRASES[code]["refuse"]
                status = "refused"
            else:
                bonus = (
                    random.Random(repr((self.seed, pair, count))).random() < person.disclosure
                )
                question, plan, text, source = talk(
                    self,
                    person,
                    memory,
                    message,
                    live,
                    person.verbosity + int(bonus),
                    ("recall", self.seed, pair, count),
                    count + 1 < person.patience,
                )
                pace = (
                    memory.last_pace
                    if plan.action == "repeat"
                    else speaking_pace(person, plan.confidence, count)
                )
                debug_intent(f"action={plan.action} pending={memory.pending or 'none'}")
                if question.intent == "end" or count + 1 >= person.patience:
                    status = "ended"
            audio = None
            spoken = pronounce(text, self.pronunciations.get(memory.language, {}))
            debug_intent(f"speech source={source}")
            trace(final_text=text, spoken=spoken, source=source)
            if live:
                audio = self.provider.speak(
                    spoken, memory.language, voice(person, memory.language), pace
                )
            # Commit only after all remote calls succeed.
            if status in ("ended", "refused"):
                memory.state = "ended"
            memory.last_pace = pace
            memory.last = text
            memory.history = (memory.history + [(transcript, text)])[-8:]
            self.sessions[sid] = memory
            self._used[pair] = count + 1
            self._stats["turns"] += 1
            self._stats["audio_turns"] += int(live)
            if live:
                metric = "live_" + source
                self._stats[metric] = self._stats.get(metric, 0) + 1
            self._stats["latency_s"] += time.monotonic() - start
            reply = Reply(text, memory.language, status, audio, transcript, source, spoken)
            if request_id:
                self._cache[key] = reply
                if len(self._cache) > 32:
                    self._cache.popitem(last=False)
            return reply

    def get_metrics(self):
        distinct = set()
        for memory in self.sessions.values():
            distinct.update(memory.disclosed)
        return {**self._stats, "distinct_facts": len(distinct)}
