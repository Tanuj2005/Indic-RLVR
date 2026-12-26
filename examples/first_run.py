"""Two humans. Each knows one part of the journey. No API key required."""

from pathlib import Path

from indic_rlvr import Human, PedestrianManager, Position, WorldGraph

world = WorldGraph.from_json(Path(__file__).with_name("street.json"))
manager = PedestrianManager(world, seed=42)

manager.add_human(
    Human(
        id="local",
        position=Position(at="bus"),
        known=["bus", "park", "shop"],
        roads=[("bus", "park"), ("park", "shop")],
        hints={"order": "shop"},
        secondary=["hi-IN"],
    )
)
manager.add_human(
    Human(
        id="owner",
        role="shopkeeper",
        position=Position(at="shop"),
        known=["shop", "door"],
        roads=[("shop", "door")],
        addresses=["order"],
        secondary=["hi-IN"],
    )
)

conversation = manager.start_conversation("local")
print(manager.interact_text(conversation, "Where is Sharma Ji?").text)
print(manager.interact_text(conversation, "What next?").text)
manager.end_conversation(conversation)

# The external simulator would now move the courier to the shop.
conversation = manager.start_conversation("owner", language="hi-IN")
print(manager.interact_text(conversation, "शर्मा जी").text)
print(manager.get_metrics())
