"""An offline Hindi dialogue. Use --live to get audio through Sarvam."""

import os
import sys
from pathlib import Path

from indic_rlvr import (
    Human,
    PedestrianManager,
    Persona,
    Position,
    Recollection,
    Sarvam,
    WorldGraph,
)


def run(provider):
    world = WorldGraph.from_json(Path(__file__).with_name("street.json"))
    simulation = PedestrianManager(world, seed=42, provider=provider)
    simulation.add_human(
        Human(
            id="local",
            position=Position(at="bus"),
            language="hi-IN",
            speaker="aditya_hi_conversational",
            patience=14,
            verbosity=1,
            persona=Persona(
                name="रमेश",
                age=47,
                years_local=18,
                activity="taking a walk",
                talkativeness="chatty",
                tone="warm",
                initiative=1,
                delivery_check=True,
            ),
            known=["bus", "park", "shop"],
            roads=[("bus", "park"), ("park", "shop")],
            hints={"order": "shop"},
            memories={"order": Recollection(confidence=0.73, source="memory", days_since=30)},
        )
    )
    session = simulation.start_conversation("local")
    for i, line in enumerate(
        [
            "नमस्ते",
            "आपका नाम क्या है?",
            "आप यहाँ कब से हैं?",
            "राजेश शर्मा कहाँ रहते हैं?",
            "हाँ, पार्सल देना है।",
            "पक्का?",
            "हाँ बताइए",
            "धन्यवाद",
        ],
        1,
    ):
        print("You:", line)
        reply = simulation.interact_text(session, line, live=provider is not None)
        print("Ramesh:", reply.text)
        if reply.audio:
            Path(f"turn-{i:02}.wav").write_bytes(reply.audio)


if __name__ == "__main__":
    if "--live" in sys.argv:
        from dotenv import load_dotenv

        load_dotenv(Path.cwd() / ".env")
        api = Sarvam(os.getenv("SARVAM_API_KEY", ""))
        try:
            run(api)
        finally:
            api.close()
    else:
        run(None)
