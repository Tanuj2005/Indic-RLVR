"""Run the same tasks in every language and export per-episode scores."""

import argparse
import csv
from pathlib import Path

from indic_rlvr.benchmark import evaluate, summarize
from indic_rlvr.sarvam import Sarvam

from .agent import Agent
from .shop import PACKS, make


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=100)
    parser.add_argument("--langs", nargs="+", choices=PACKS, default=list(PACKS))
    parser.add_argument(
        "--mode",
        choices=["offline", "chat", "voice", "cached-voice"],
        default="offline",
    )
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("Use at least one episode")
    api = (
        None if args.mode == "offline" else Sarvam(offline=args.mode == "cached-voice")
    )
    voice = args.mode.endswith("voice")
    rows = []
    print("policy     language    success   questions     steps    return")
    for policy in ["guess", "always", "clarify"]:
        results = evaluate(
            lambda lang: make(lang, speech=api if voice else None),
            lambda lang, ask: Agent(PACKS[lang], ask, policy, api, voice),
            args.langs,
            range(args.episodes),
        )
        for lang in args.langs:
            s = summarize([row for row in results if row["language"] == lang])
            print(
                f"{policy:<11}{lang:<12}{s['success']:>7.1%}{s['questions']:>12.2f}{s['steps']:>10.2f}{s['score']:>10.3f}"
            )
        rows.extend(dict(policy=policy, **row) for row in results)
    path = Path(f"output/{args.mode}.csv")
    path.parent.mkdir(exist_ok=True)
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(path)


if __name__ == "__main__":
    main()
