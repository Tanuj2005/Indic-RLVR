"""One short round trip. Uses Sarvam credits. Run from the project folder."""

import os
from pathlib import Path

from dotenv import load_dotenv

from indic_rlvr import Human, PedestrianManager, Position, Sarvam, WorldGraph

load_dotenv(Path.cwd() / ".env")
key = os.getenv("SARVAM_API_KEY", "")
if not key.strip():
    raise SystemExit("Set SARVAM_API_KEY in .env first.")
api = Sarvam(key)
try:
    world = WorldGraph.from_json(Path(__file__).with_name("street.json"))
    sim = PedestrianManager(world, provider=api)
    sim.add_human(
        Human(
            id="owner",
            position=Position(at="shop"),
            role="shopkeeper",
            known=["shop", "door"],
            roads=[("shop", "door")],
            addresses=["order"],
            language="hi-IN",
        )
    )
    question = api.speak("राजेश शर्मा कहाँ रहते हैं?", "hi-IN", "aparna_hi_customer", 1)
    reply = sim.interact(sim.start_conversation("owner"), question)
    print("Heard:", reply.transcript)
    print("Answer:", reply.text)
    Path("answer.wav").write_bytes(reply.audio)
    print("Saved answer.wav")
finally:
    api.close()
