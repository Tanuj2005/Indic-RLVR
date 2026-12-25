"""A walking grid with six shelf stops and a single checkout."""

from dataclasses import replace
from enum import IntEnum

import gymnasium as gym
import numpy as np

from indic_rlvr import IndicEnv, Item, Language, World


class Move(IntEnum):
    LEFT, RIGHT, UP, DOWN, PICK, DROP = range(6)


# Shelf positions are public. The requested ID is private.
COUNTER = (4, 4)
STOPS = ((1, 0), (4, 0), (7, 0), (1, 2), (4, 2), (7, 2))
PRODUCTS = (
    ("milk", "Taaza"),
    ("milk", "Gold"),
    ("tea", "Assam"),
    ("tea", "Nilgiri"),
    ("rice", "Basmati"),
    ("rice", "Sona"),
)
ITEMS = tuple(
    Item(str(i), kind, brand, "shelf") for i, (kind, brand) in enumerate(PRODUCTS)
)


def pack(name, code, request, question, reply, words):
    keys = "milk tea rice counter Taaza Gold Assam Nilgiri Basmati Sona".split()
    return Language(
        name,
        code,
        request,
        question,
        reply,
        dict(zip(keys, words.split(), strict=True)),
    )


PACKS = {
    "hi": pack(
        "Hindi",
        "hi-IN",
        "{item} {place} पर ले आओ।",
        "कौन सा वाला?",
        "{variant} वाला।",
        "दूध चाय चावल काउंटर ताज़ा गोल्ड असम नीलगिरि बासमती सोना",
    ),
    "hinglish": pack(
        "Hinglish",
        "hi-IN",
        "{item} {place} par le aao.",
        "Kaunsa wala?",
        "{variant} wala.",
        "doodh chai chawal counter Taaza Gold Assam Nilgiri Basmati Sona",
    ),
    "bn": pack(
        "Bengali",
        "bn-IN",
        "{item} {place} নিয়ে এসো।",
        "কোনটা?",
        "{variant}।",
        "দুধ চা চাল কাউন্টারে তাজা গোল্ড আসাম নীলগিরি বাসমতী সোনা",
    ),
    "ta": pack(
        "Tamil",
        "ta-IN",
        "{item} {place} கொண்டு வா.",
        "எந்த வகை?",
        "{variant}.",
        "பால் தேநீர் அரிசி கவுண்டருக்கு தாசா கோல்ட் அசாம் நீலகிரி பாஸ்மதி சோனா",
    ),
    "en": pack(
        "English",
        "en-IN",
        "Bring {item} to the {place}.",
        "Which one?",
        "{variant}, please.",
        "milk tea rice counter Taaza Gold Assam Nilgiri Basmati Sona",
    ),
}


class Shop(gym.Env):
    action_space = gym.spaces.Discrete(len(Move))
    # x, y, carried product (6 means empty), then shelf IDs in stop order
    observation_space = gym.spaces.MultiDiscrete([9, 5, 7] + [6] * 6)

    def observe(self):
        return np.array([*self.position, self.held, *self.shelves], dtype=np.int64)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.position = COUNTER
        self.shelves = self.np_random.permutation(6).tolist()
        self.held = 6
        self.delivered = None
        return self.observe(), {}

    def step(self, action):
        x, y = self.position
        if action == Move.LEFT:
            x = max(0, x - 1)
        if action == Move.RIGHT:
            x = min(8, x + 1)
        if action == Move.UP:
            y = max(0, y - 1)
        if action == Move.DOWN:
            y = min(4, y + 1)
        self.position = (x, y)
        if action == Move.PICK and self.position in STOPS and self.held == 6:
            self.held = self.shelves[STOPS.index(self.position)]
        if action == Move.DROP and self.position == COUNTER and self.held != 6:
            self.delivered = self.held
            self.held = 6
        return self.observe(), 0.0, self.delivered is not None, False, {}


class ShopAdapter:
    def snapshot(self, env):
        shop = env.unwrapped

        def location(i):
            if i == shop.delivered:
                return "counter"
            if i == shop.held:
                return "bag"
            return "shelf"

        return World(
            tuple(replace(item, location=location(i)) for i, item in enumerate(ITEMS)),
            "counter",
        )


def make(lang="hinglish", **kwargs):
    return IndicEnv(Shop(), ShopAdapter(), PACKS[lang], **kwargs)
