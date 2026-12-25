# Indic-RLVR

Give a discrete Gymnasium environment multilingual instructions, one clarification action and a reward that checks simulator state. The shop and locker are examples. All domain-specific words, physics and policies live outside the package.

## First run on Windows

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if needed. One PowerShell option is `winget install --id astral-sh.uv -e`. Reopen PowerShell. Extract the ZIP and open the folder containing pyproject.toml.

```powershell
uv sync --locked
uv run python -m examples.demo
```

uv uses Python 3.12 via .python-version. No activation, CUDA or API key needed. If a browser does not open, run `Start-Process .\output\replay.html`. Choose Hinglish and press Play, then Compare. The browser replays the actual Python traces. It can switch language, switch policy and scrub steps. To run new episodes change the seed.

```powershell
uv run python -m examples.demo --seed 7 --ambiguity 0.5 --langs hi en
uv run python -m examples.locker
uv run python -m examples.benchmark --episodes 100
uv run pytest -q
```

Use Windows Terminal with Indic font support. For redirected console text use `$env:PYTHONUTF8 = "1"`. The replay and CSV are written in UTF-8.

## Read the project in this order

| File | Responsibility |
|---|---|
| examples/locker.py | Smallest working integration. Two keys, one lock, a Hindi request. |
| indic_rlvr/tasks.py | Item, World, adapter protocol, goal predicate and procedural task sampler |
| indic_rlvr/language.py | Render the request, clarification question and simulated answer |
| indic_rlvr/env.py | Wrap reset and step, encode observations, check rewards |
| examples/shop.py | Store simulator, adapter and five language packs |
| examples/agent.py | Baseline policies, catalogue matching and movement |
| indic_rlvr/sarvam.py | Three REST calls and local response cache |
| indic_rlvr/benchmark.py | Reusable evaluation loop |
| examples/benchmark.py | CLI to run 3 policies on paired seeds and export CSV |
| examples/demo.py and replay.html | Record episodes and display a self-contained replay |
| record.py | Optional silent MP4 export |
| tests/test_sdk.py | API mocks, Gym checks, policy and reward tests |

## How one episode works

1. The base shop shuffles six products among six shelf stops on a walkable 9 by 5 grid. Shelf stops are traversable. The robot starts at checkout.
2. The wrapper samples a target from the adapter's world and builds a Goal(item_id, destination). A seeded draw can omit the variant from the instruction when the category has alternatives. Default demo ambiguity is 1, benchmark ambiguity is 0.5.
3. The policy gets the public scene and instruction. ASK reveals the variant from the same hidden goal. It costs one step without advancing the underlying simulator. Repeating ASK costs again and gives the same answer.
4. A deterministic agent walks horizontally then vertically, picks one item and drops it at checkout. The first delivery ends the episode. The verifier reads the actual location of the requested ID.
5. The wrapper replaces native rewards. Correct delivery earns +1, terminal failure earns -1, ASK costs 0.05, each other step costs 0.01, including ineffective actions. The default limit is 40 wrapper steps. A timeout uses the last action cost. Evaluation stores success, steps, questions and total return separately.

### Experiment with the wrapper

```python
from examples.shop import make
from indic_rlvr import decode

env = make("hinglish", ambiguity=1.0)
obs, info = env.reset(seed=1)
print(decode(obs["request"]))
obs, reward, terminated, truncated, info = env.step(env.ask)
print(decode(obs["reply"]), reward)
env.close()
```

| Input | Meaning |
|---|---|
| scene | Original observation. In the shop it is [x, y, bag, six shelf IDs]. Bag 6 means empty. Shelf IDs describe the static layout. |
| request, reply | 1024-byte padded UTF-8 arrays. Reply starts empty. Use decode(). |
| wav, wav_length | Voice only. The latest user turn as a padded byte array and its valid length, up to 1 MiB. |
| actions | Shop 0 left, 1 right, 2 up, 3 down, 4 pick, 5 drop, 6 ask. Use env.ask for other adapters. |

The hidden goal and full dialogue are internal simulator state. Pass only observations to a policy. Voice mode includes reference text for diagnostics. The example voice policy uses the transcription to select products. Mask reference text for audio-only training and encode speech before large replay buffers. The SDK supplies an RL environment. The examples use scripted policies with optional model inference, with no PPO training.

## Enable Sarvam

Create a key on [Indus](https://indus.sarvam.ai/key-management). Keep it local. From PowerShell, copy the template once, then put the key after the equals sign in .env and save.

```powershell
Copy-Item .env.example .env
notepad .env
uv run --env-file .env python -m examples.demo --mode voice --langs hi
```

Press Play for audio. Bulbul synthesizes the simulated customer's request, the robot's question and the reply when asked. Saaras transcribes the customer's audio. Sarvam 105B selects matching catalogue IDs from the transcript. Only public catalogue entries and heard text are given to the model. The simulator verifies the outcome. The dialogue is simulated, with no microphone recording. The transcript for each decision is in the replay data under heard. For a WAV of your own use `Sarvam().transcribe(Path("sample.wav").read_bytes())` with the corresponding imports.

| Mode | Network use |
|---|---|
| offline | Default. Fixed multilingual templates and exact token matching. No calls. |
| chat | Send text and candidate catalogue to Sarvam 105B. |
| voice | Send the generated text and audio to Sarvam. Adds speech synthesis and transcription. |
| cached-voice | Only read previously saved voice responses. A missing response raises an error. |

```powershell
uv run python -m examples.demo --mode cached-voice --langs hi
uv run --env-file .env python -m examples.benchmark --mode chat --episodes 2 --langs hi en
```

Online requests may consume credits. Start small. Results including transcripts and audio are cached in output/cache by request content, with no key in filenames or replay. Keep .env and output private. Delete the cache to repeat fresh inference or after an invalid model answer. Each demo replaces output/replay.html. The model can miss items or fail strict parsing. API errors surface without fallback. Check the key, credit balance, account access and current model IDs if a request fails. Sarvam.paraphrase is an optional tool for drafting variations. Review meaning and omissions before benchmarking.

Official references: [Bulbul REST](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api), [Saaras REST](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api), [Chat V2](https://docs.sarvam.ai/api/token-factory/chat-completions).

## Add your own environment

Start from examples/locker.py. The simulator needs zero-based discrete actions, a public observation and a reset that accepts seed and options. Implement snapshot(env) returning a World with one destination and reachable items. Give each a stable ID and a unique category/variant pair. Update their locations after actions. A wrong terminal delivery must end the base episode. Provide a Language with translated words for the categories, variants and destination. Wrap it with IndicEnv(base, adapter, language). For unusual grammar pass dialogue_factory as a callable from Task to Dialogue. The stock task is a single object reaching one destination. Other predicates, continuous actions and arbitrary conversations require extensions.

To reuse the package in a different uv project, run `uv add --editable ..\Indic-RLVR` from a sibling folder. Run `uv build --wheel` to package only indic_rlvr.

## Benchmark and video

The benchmark repeats seeds 0 through N-1 for every language and policy, with freshly initialized policies. See output/offline.csv and the included sample in results/. The shop uses a fixed catalogue, deterministic templates and a simulated customer who always knows the variant. These numbers test the pipeline. They do not estimate human speech accuracy or real robot performance. Check translations with fluent speakers before publishing results.

For a fresh silent MP4 on Windows with Microsoft Edge installed, run the default replay first. uv installs the optional recorder packages separately. Set CHROME_PATH to the full browser executable if Edge is unavailable.

```powershell
uv run python -m examples.demo --no-open
uv run record.py
```

The recording uses the default offline seed and all five packs. It saves output/Indic-RLVR.mp4. To show actual Sarvam audio, run voice mode instead and screen-record the browser with system audio enabled. Test playback before submitting.
