"""A second simulator. The same wrapper works with no shop code."""

import gymnasium as gym

from indic_rlvr import IndicEnv, Item, Language, World, decode


class Locker(gym.Env):
    action_space = gym.spaces.Discrete(2)
    observation_space = gym.spaces.Discrete(3)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.selected = 2
        return 2, {}

    def step(self, action):
        self.selected = action
        return action, 0, True, False, {}


class LockerAdapter:
    def snapshot(self, env):
        keys = tuple(
            Item(str(i), "key", color, "lock" if env.selected == i else "tray")
            for i, color in enumerate(["red", "blue"])
        )
        return World(keys, "lock")


def build():
    hindi = Language(
        "Hindi",
        "hi-IN",
        "{item} {place} में लगाओ।",
        "कौन सी?",
        "{variant} वाली।",
        dict(red="लाल", blue="नीली", key="चाबी", lock="ताले"),
    )
    return IndicEnv(Locker(), LockerAdapter(), hindi, ambiguity=1)


if __name__ == "__main__":
    env = build()
    obs, _ = env.reset(seed=1)
    print(decode(obs["request"]))
    obs, *_ = env.step(env.ask)
    reply = decode(obs["reply"])
    print(env.dialogue.question, reply)
    action = 0 if "लाल" in reply else 1
    print(env.step(action)[-1])
