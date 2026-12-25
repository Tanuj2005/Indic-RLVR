"""Run actual episodes, then embed the resulting traces in one local HTML file."""

import argparse
import base64
import json
import webbrowser
from pathlib import Path

from indic_rlvr import decode
from indic_rlvr.sarvam import Sarvam

from .agent import Agent
from .shop import PACKS, PRODUCTS, STOPS, Move, make


def run(lang, policy, seed, ambiguity, api=None, voice=False):
    env = make(lang, ambiguity=ambiguity, speech=api if voice else None)
    obs, _ = env.reset(seed=seed)
    agent = Agent(env.language, env.ask, policy, api, voice)
    frames = []
    total = 0
    audio = {}

    def capture(action, reward=0):
        frames.append(
            dict(
                scene=obs["scene"].tolist(),
                action=action,
                reward=reward,
                score=round(total, 3),
                reply=decode(obs["reply"]),
                heard=list(agent.heard),
                candidates=agent.candidates.copy(),
            )
        )

    def record(name, wav):
        audio[name] = "data:audio/wav;base64," + base64.b64encode(wav).decode()

    capture("START")
    if voice:
        record("request", env.audio)
    while True:
        action = agent(obs)
        obs, reward, end, limit, info = env.step(action)
        total += reward
        if action == env.ask and voice:
            record("question", api.speak(env.dialogue.question, env.language.code))
            record("reply", env.audio)
        capture("ASK" if action == env.ask else Move(action).name, reward)
        if end or limit:
            break
    env.close()
    return dict(
        language=env.language.name,
        policy=policy,
        seed=seed,
        frames=frames,
        request=env.dialogue.request,
        question=env.dialogue.question,
        audio=audio,
        **info,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--langs", nargs="+", choices=PACKS, default=None)
    parser.add_argument(
        "--mode",
        choices=["offline", "chat", "voice", "cached-voice"],
        default="offline",
    )
    parser.add_argument("--ambiguity", type=float, default=1.0)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    api = (
        None if args.mode == "offline" else Sarvam(offline=args.mode == "cached-voice")
    )
    langs = args.langs or (["hinglish"] if api else list(PACKS))
    runs = []
    for lang in langs:
        for policy in ["guess", "clarify"]:
            result = run(
                lang,
                policy,
                args.seed,
                args.ambiguity,
                api,
                args.mode.endswith("voice"),
            )
            runs.append(result)
            print(lang, policy, result["success"], result["frames"][-1]["score"])
    data = dict(runs=runs, products=PRODUCTS, stops=STOPS, mode=args.mode)
    template = Path(__file__).with_name("replay.html").read_text(encoding="utf8")
    page = template.replace("__DATA__", json.dumps(data).replace("<", r"\u003c"))
    file = Path("output/replay.html").resolve()
    file.parent.mkdir(exist_ok=True)
    file.write_text(page, encoding="utf8")
    print(file)
    if not args.no_open:
        webbrowser.open(file.as_uri())


if __name__ == "__main__":
    main()
