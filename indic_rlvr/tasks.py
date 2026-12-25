"""The adapter reads a simulator. The verifier only reads the resulting facts."""

import random
from dataclasses import dataclass
from typing import Protocol

import gymnasium as gym


@dataclass(frozen=True)
class Item:
    id: str
    category: str
    variant: str
    location: str


@dataclass(frozen=True)
class World:
    items: tuple[Item, ...]
    destination: str


class Adapter(Protocol):
    def snapshot(self, env: gym.Env) -> World:
        """Return selectable objects with stable IDs and their current locations."""
        ...


@dataclass(frozen=True)
class Goal:
    item_id: str
    destination: str

    def satisfied(self, world: World) -> bool:
        return any(
            i.id == self.item_id and i.location == self.destination for i in world.items
        )


@dataclass(frozen=True)
class Task:
    target: Item
    goal: Goal
    ambiguous: bool


def sample_task(world: World, rng: random.Random, ambiguity: float) -> Task:
    """Only include reachable objects in the adapter's catalogue."""
    choices = [i for i in world.items if i.location != world.destination]
    if not choices or not 0 <= ambiguity <= 1:
        raise ValueError("Need eligible objects and ambiguity in [0, 1]")
    if len({i.id for i in world.items}) != len(world.items):
        raise ValueError("IDs must be unique")
    if len({(i.category, i.variant) for i in choices}) != len(choices):
        raise ValueError("Each category + variant must identify one object")
    item = rng.choice(choices)
    similar = sum(i.category == item.category for i in choices)
    return Task(
        item, Goal(item.id, world.destination), similar > 1 and rng.random() < ambiguity
    )
