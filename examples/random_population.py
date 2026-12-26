from pathlib import Path

from indic_rlvr import PedestrianManager, PopulationConfig, WorldGraph

world = WorldGraph.from_json(Path(__file__).with_name("street.json"))
manager = PedestrianManager(world, seed=17)
manager.generate_population(
    PopulationConfig(
        count=12,
        roles={"shopkeeper": 0.4, "resident": 0.4, "visitor": 0.2},
        languages={"hi-IN": 0.6, "en-IN": 0.3, "ta-IN": 0.1},
        verbosity={1: 0.8, 2: 0.2},
        helpfulness=0.9,
    )
)
# Privileged information for the researcher. Never give this table to a policy.
for human in manager.people.values():
    print(human.id, human.role, human.position.at, human.language, human.known, human.addresses)
manager.export_population("population.json")
print("Reload this exact population with manager.load_population('population.json').")
