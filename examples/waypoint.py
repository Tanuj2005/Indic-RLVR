"""Replay the Hindi exchange from the demo. Add --live for generated voice replies."""

import os
import sys
from pathlib import Path

from indic_rlvr import Sarvam
from indic_rlvr.game import Game

QUESTIONS = [
    "घर कहाँ पे है?",
    "शर्मा खाघर कहाँ पे है, आपको पता है क्या?",
    "पीपल पार्क कहाँ पर है?",
    "उसके बाद क्या?",
]


def run(provider=None):
    game = Game("Mohalla", 42, "hi-IN", provider)
    local = next(iter(game.nearby()))
    for i, question in enumerate(QUESTIONS, 1):
        print(f"\nYou · {question}")
        answer = game.talk(local, question, str(i), live=provider is not None)
        print(f"Local ({answer.source}) · {answer.spoken}")
        if answer.audio:
            Path(f"waypoint-{i}.wav").write_bytes(answer.audio)
    print(game.manager.get_metrics())


if __name__ == "__main__":
    if "--live" in sys.argv:
        from dotenv import load_dotenv

        load_dotenv(Path.cwd() / ".env")
        provider = Sarvam(os.getenv("SARVAM_API_KEY", ""))
        try:
            run(provider)
        finally:
            provider.close()
    else:
        run()
