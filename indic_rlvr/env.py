"""Gymnasium wrapper for one delivery per episode."""

import random

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from .language import Language
from .tasks import Adapter, sample_task


def encode(text: str):
    raw = text.encode("utf-8")
    if len(raw) > 1024:
        raise ValueError("Keep the message within 1024 UTF-8 bytes")
    return np.frombuffer(raw.ljust(1024, b"\0"), dtype=np.uint8).copy()


def decode(data):
    return data.tobytes().rstrip(b"\0").decode("utf-8")


class IndicEnv(gym.Wrapper):
    """Append ASK to a zero-based discrete action space. The base simulator owns physics."""

    def __init__(
        self,
        env: gym.Env,
        adapter: Adapter,
        language: Language,
        *,
        ambiguity=0.5,
        horizon=40,
        speech=None,
        dialogue_factory=None,
    ):
        super().__init__(env)
        if (
            not isinstance(env.action_space, spaces.Discrete)
            or env.action_space.start != 0
        ):
            raise TypeError("Use zero-based Discrete actions")
        if horizon < 1:
            raise ValueError("horizon must be positive")
        self.adapter = adapter
        self.language = language
        self.ambiguity = ambiguity
        self.horizon = horizon
        self.speech = speech
        self.dialogue_factory = dialogue_factory or language.dialogue
        self.ask = int(env.action_space.n)
        self.action_space = spaces.Discrete(self.ask + 1)
        fields = {
            "scene": env.observation_space,
            "request": spaces.Box(0, 255, (1024,), np.uint8),
            "reply": spaces.Box(0, 255, (1024,), np.uint8),
        }
        if speech:
            fields["wav"] = spaces.Box(0, 255, (1024 * 1024,), np.uint8)
            fields["wav_length"] = spaces.Discrete(1024 * 1024 + 1)
        self.observation_space = spaces.Dict(fields)
        self.rng = random.Random()
        self.done = True

    def _observe(self):
        obs = {
            "scene": self.scene,
            "request": encode(self.dialogue.request),
            "reply": encode(self.reply),
        }
        if self.speech:
            audio = self.audio
            if len(audio) > 1024 * 1024:
                raise ValueError("WAV exceeds 1 MiB")
            obs["wav"] = np.frombuffer(
                audio.ljust(1024 * 1024, b"\0"), dtype=np.uint8
            ).copy()
            obs["wav_length"] = len(audio)
        return obs

    def reset(self, *, seed=None, options=None):
        self.scene, _ = self.env.reset(seed=seed, options=options)
        if seed is not None:
            self.rng.seed(int(seed))
        world = self.adapter.snapshot(self.env)
        self._task = sample_task(world, self.rng, self.ambiguity)
        self.dialogue = self.dialogue_factory(self._task)
        self.reply = ""
        self.steps = self.questions = 0
        self.done = False
        if self.speech:
            self.audio = self.speech.speak(self.dialogue.request, self.language.code)
        return self._observe(), {}

    def step(self, action):
        if self.done:
            raise gym.error.ResetNeeded("Call reset() first")
        if not self.action_space.contains(action):
            raise ValueError("Unknown action")
        self.steps += 1
        terminated = truncated = False
        if action == self.ask:
            self.questions += 1
            self.reply = self.dialogue.reply
            if self.speech:
                self.audio = self.speech.speak(self.reply, self.language.code)
        else:
            # Ignore native rewards and private info. Preserve simulator stop flags.
            self.scene, _, terminated, truncated, _ = self.env.step(int(action))
        world = self.adapter.snapshot(self.env)
        success = self._task.goal.satisfied(world)
        terminated = bool(terminated or success)
        truncated = bool(truncated or (self.steps >= self.horizon and not terminated))
        self.done = terminated or truncated
        if success:
            reward = 1.0
        elif terminated:
            reward = -1.0
        elif action == self.ask:
            reward = -0.05
        else:
            reward = -0.01
        info = dict(success=success, questions=self.questions, steps=self.steps)
        if self.done:
            info["ambiguous"] = self._task.ambiguous
        return self._observe(), reward, terminated, truncated, info
