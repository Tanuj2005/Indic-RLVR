# Indic-RLVR

**Multilingual instructions and verifiable rewards for Gymnasium environments.**

Indic-RLVR is a Python SDK for studying how embodied agents follow instructions in Indian languages. It lets researchers vary the language, speech input and amount of information in a request while keeping the simulated world and intended outcome fixed.

## When should an agent ask for help?

In the [grocery example](examples/shop.py), two milk packets match the customer's request. The agent can pick one immediately or spend a step asking which one the customer wants.

> **Customer** · Doodh counter par le aao.  
> **Agent** · Kaunsa wala?  
> **Customer** · Gold wala.

The simulator knows which packet the customer wanted from the start. Asking reveals the missing detail. At checkout, the SDK compares the delivered object's ID and location with the original goal. That check determines the reward, even if the agent misunderstood the conversation.

The example includes Hindi, Hinglish, Bengali, Tamil and English. A separate [two-key locker](examples/locker.py) shows how the same wrapper works in a different environment.

## Quickstart

From the repository root with [uv](https://docs.astral.sh/uv/) installed, run the offline demo.

```sh
uv sync --locked
uv run python -m examples.demo
```

The browser opens a replay of two policies on the same task. Select **Play** to follow the first agent and **Compare** to see how asking a question changes the outcome. The offline demo runs without an API key.

## Python API

The wrapper keeps the simulator's actions and adds `env.ask`. The observation contains the original scene, the initial request and the latest reply. The reply stays empty until the agent asks.

```python
from indic_rlvr import IndicEnv, decode
from examples.shop import PACKS, Shop, ShopAdapter

env = IndicEnv(Shop(), ShopAdapter(), PACKS["hinglish"], ambiguity=1.0)
obs, _ = env.reset(seed=1)
print(decode(obs["request"]))  # doodh counter par le aao.

obs, reward, terminated, truncated, info = env.step(env.ask)
print(decode(obs["reply"]))    # Gold wala.
print(reward)                  # -0.05
env.close()
```

To adapt an existing environment, implement [`snapshot(env)`](indic_rlvr/tasks.py) to return a `World` containing reachable objects, their current locations and a destination. A [language pack](indic_rlvr/language.py) supplies the vocabulary and dialogue templates. The simulator retains control of movement, interaction and termination.

The current wrapper supports zero-based discrete actions, one target object per episode and clarification of one missing variant. The included policies are scripted baselines.

## Speech and language models

The optional Sarvam integration supports two experiments on the same tasks.

| Mode | What the agent receives |
| --- | --- |
| `chat` | Sarvam 105B selects matching catalogue entries from the written dialogue. |
| `voice` | Bulbul synthesizes the dialogue. Saaras transcribes the simulated customer's speech, and Sarvam 105B selects matching entries from the transcript. |

Set `SARVAM_API_KEY` in a local `.env` file using [the example](.env.example), then run a Hindi episode.

```sh
uv run --env-file .env python -m examples.demo --mode voice --langs hi
```

Online modes send data to Sarvam and may consume credits. The [client](indic_rlvr/sarvam.py) caches responses locally. Use `--mode cached-voice` to replay a previously generated voice experiment without network calls.

## Benchmark

How many questions can an agent avoid while still delivering the correct item? The [offline benchmark](results/offline.csv) compares three policies on 100 shared seeds across five language settings, for 1,500 episodes in total.

| Policy | Successful deliveries | Questions per episode | Mean return |
| --- | ---: | ---: | ---: |
| Pick the first match | 73% | 0.00 | 0.348 |
| Always ask | 100% | 1.00 | 0.838 |
| Ask only when multiple items match | 100% | 0.60 | 0.858 |

Asking only when multiple items matched saved **40 questions per 100 episodes** while preserving every correct delivery in this run. The [reward function](indic_rlvr/env.py) assigns +1 for success, −1 for terminal failure, −0.05 for a question and −0.01 for each other step.

These results use fixed templates, exact word matching and a simulated customer who always supplies the requested variant. They measure the cost of clarification under those conditions. Speech recognition and model accuracy require separate evaluation.

### Reproduce the results

```sh
uv run python -m examples.benchmark --episodes 100
uv run pytest -q
```

The benchmark writes per-episode outcomes to `output/offline.csv`. The [evaluation loop](indic_rlvr/benchmark.py) accepts custom environment and agent factories for comparisons on the same seeds.
