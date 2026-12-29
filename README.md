# Indic-RLVR

A Python library for giving simulated locals limited knowledge of a road network and a voice. It comes with four small delivery games. Move between landmarks, ask for an address, then follow up or ask another person. The core library is independent of the demo.

## New in 0.3.0

Start in a fresh folder. Copy only your previous `.env` alongside `pyproject.toml`. On Windows, use PowerShell from this folder.

~~~powershell
uv python install 3.12
uv sync --locked --all-extras
uv run --all-extras python examples/waypoint.py
uv run --all-extras indic-rlvr
~~~

Open http://127.0.0.1:8000 in Edge or Chrome. If an older version is still running, stop it with Ctrl+C and use Ctrl+F5 after restarting. Choose **Mohalla**, **हिन्दी**, seed **42**, then **New delivery**. Stay with the same local for all four turns.

| What to say | What to expect |
|---|---|
| घर कहाँ पे है? | They ask whose house. |
| शर्मा खाघर कहाँ पे है, आपको पता है क्या? | The parser repairs this common speech error in context. The local suggests Peepal Park. |
| पीपल पार्क कहाँ पर है? | They explain the road from Bus Stop to Peepal Park. |
| उसके बाद क्या? | The original delivery is still active. They direct you to ask at Chai Point. |

The script above runs this exchange offline. With a key, run `uv run --all-extras python examples/waypoint.py --live` for the same four text inputs with generated WAV replies. This uses API credits and writes waypoint-1.wav through waypoint-4.wav. The separate live_check.py exercise includes speech recognition.

The web chat now shows the spoken version of signs, including पीपल पार्क. Live replies carry a small source label. **Sarvam** means the wording passed review. **Local wording** means Python supplied the words. A local line can still have live Bulbul audio. Session metrics include live_model and live_local once those sources are used.

- **Offline** runs locally and uses scripted dialogue. Hindi and English have the richest offline coverage. Other locales support localized prompts, simple responses and quick buttons. Free-form recognition and generative phrasing require live mode.
- **Live** uses the dashboard key. Check **Use Sarvam for replies**. Use **Speak** and **Stop & send**, or type into the box. The interaction is turn-based. No streaming or microphone interruption is required.
- **Live Hindi example** runs eight text-to-speech interactions including dialogue generation and writes turn-01.wav through turn-08.wav in the current folder. It uses credits. Run `uv run --all-extras python examples/conversation.py --live`. For a speech-to-speech round trip use the shorter live check below.
- **Debugging** uses `INDIC_RLVR_DEBUG=1`. Look for `speech source=model` or `speech source=local` in PowerShell. Set `NATURAL_SPEECH=0` to retain speech recognition and synthesis while disabling the generative rewrite and review. Restart after each change. The new behavior is on by default, even with an older .env.

### Conversation settings

Open `examples/conversation.py` for a complete deterministic setup. See `examples/random_population.py` for sampled people.

| Setting | Effect |
|---|---|
| `Human.persona` | Name, age, years in the locality, current activity, tone, formality, mood, code mixing, talkativeness and initiative. The same person retains these values across sessions and moves. Exported populations include them. Missing profiles are generated from the seed. |
| `Persona.talkativeness` | brief, balanced or chatty. Changes phrasing independently of the number of roads revealed by `Human.verbosity` and `Human.disclosure`. |
| `Persona.initiative` | Probability of offering a further step when a route continues. Answer yes to advance or no to pause. A separate explicit next request still works. |
| `Persona.delivery_check` | Ask whether this is a delivery once per recognized destination in a session. The original request is remembered. Either answer resumes it. Optional in the library, sampled for some demo residents and shopkeepers. |
| `Human.memories` | Maps a known order ID to a Recollection for its address or referral. Unspecified facts are certain. |
| `Human.road_memories` | Nested dictionary of origin and destination IDs to Recollection objects for known roads. |
| `Recollection` | Confidence, recall probability, source and days since the information was acquired. Below 0.25 the person withholds the fact. Below 0.55 they express strong uncertainty. Below 0.85 they hedge, otherwise they sound sure. Generation uses source and age to sample the initial confidence. These are simulation parameters. |
| `PopulationConfig` | Set `uncertain_memory=False` for fully reliable stored knowledge. Set `delivery_checks=True` to sample purpose questions, or set `initiative` and `talkativeness` for the population. |
| `PedestrianManager` | Pass `natural_speech=False` for controlled local wording. `pronunciations={"hi-IN":{"Peepal Park":"पीपल पार्क"}}` changes speech while retaining the displayed map label. |

Recall is sampled on demand. Successfully recalled facts stay accessible for the conversation. A failed recall gives no new direction and leaves the route cursor untouched. Try “याद कीजिए” or “try again”. People do not deliberately send couriers to wrong addresses. Reserved guides along a demo path have reliable recall. Identity is persistent, while dialogue history belongs to one session. Simulated people can ask questions during a turn. They do not speak while nobody is interacting with them.

### Live response path

1. Saaras transcribes microphone input. Narrow Hindi repairs run on a copy, preserving the original transcript. The local parser resolves common commands and clear aliases. Ambiguous surnames need clarification.
2. When the question is clear, Python stages the permissible facts before requesting the response. Otherwise it stages them after the model proposes an interpretation. The ordinary Sarvam route combines interpretation and dialogue in one structured call. The model receives the speaker's simulated identity, current location, known landmarks, roads and confidence, known address or referral facts, public recipient names, recent dialogue and route budget. The current question may concern a side route. The original delivery and route progress survive that interruption.
3. The model speaks actual names. Python screens for obvious extra landmarks, numbers, unsupported directions, early referrals and circular answers. The reviewer gets the proposed line and the current turn's authorized facts. A rejection supplies a specific correction and triggers at most one rewrite. The same staged facts are used throughout. If no draft passes, a locally composed answer uses those facts. If the question could not be interpreted, the manager raises an error without spending patience.
4. Bulbul synthesizes the accepted answer. A typical microphone turn takes four service calls before caching and retries. A text turn skips transcription. The state commits after successful synthesis. Failures do not advance the route. Review is probabilistic and may miss mistakes. For controlled experiments use structured questions and offline wording.
5. The bundled Sarvam provider uses the new combined protocol. `legacy.py` retains compatibility for custom providers implementing only the earlier compose/verify interface.

The four maps support all eleven configured locales. The demo includes Hindi pronunciations for its English map labels. Provide your own labels for other locales using Landmark.names. Speaker IDs are selected from a curated Bulbul v4 Flash set in `personality.py`. Check the [voice catalog](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/voices) when updating them.

## Debugging on Windows

Edit .env and restart the server. Existing shell variables override the file.

| INDIC_RLVR_DEBUG | Terminal output |
|---|---|
| 0 | Default, no dialogue log |
| 1 | Category, action, pending question, rejection type and final text source |
| 2 | Also prints the transcript, normalized input, location, active destination, candidate text, approved facts, reviewer feedback and final wording when available |

Level 2 is for local testing with fictional data. It can expose names, dialogue and directions. Disable it before deployment or sharing a log. If PowerShell renders Hindi incorrectly, run `$env:PYTHONUTF8 = "1"` before starting the server. To distinguish an STT error from a dialogue error, compare what you said against the transcript, then type the intended sentence in a fresh episode.

## Hindi name matching

Choose हिन्दी and click New delivery on Mohalla, seed 42. Ask the first resident “राजेश का घर कहाँ है?” or say “राजेश शर्मा।” Then ask “उसके बाद क्या?” for the next step. Public name aliases are checked against the transcript, independently of how the model transliterates them. A person can still lack the answer. Add more aliases to each destination in your own JSON map. The quick parser covers a small set of Hindi and English forms. Live chat handles other questions.

## 1. Run on Windows

Extract the archive. In File Explorer open the folder containing this README and pyproject.toml. Type powershell in the address bar and press Enter. If uv is missing, run the following command and reopen PowerShell.

~~~powershell
winget install --id=astral-sh.uv -e
~~~

Run these commands from the project folder. The first installation downloads Python and dependencies as needed. No manual environment activation or Node.js installation is required.

~~~powershell
uv python install 3.12
uv sync --locked --all-extras
uv run --all-extras python examples/first_run.py
uv run --all-extras indic-rlvr
~~~

Open http://127.0.0.1:8000 in Edge or Chrome. Stop the server with Ctrl+C. To try another port, use the command below and open http://127.0.0.1:8080.

~~~powershell
uv run --all-extras uvicorn indic_rlvr.server:app --port 8080 --no-access-log
~~~

### First delivery

Use Mohalla, English and seed 42. Click **Ask address**, then **What next?** before leaving. Walk to Peepal Park, then Chai Point. Ask the first local there. Select House 17 and press **Deliver here**. In the review, choose a person to inspect their knowledge. Choose a different map, seed or language and press **New delivery** to apply changes.

- Tap a connected sign or use WASD / arrow keys. Each step travels a whole road.
- E focuses the question box. F tries to deliver. Wrong deliveries let you keep exploring.
- Ask address, What next? and Repeat are text prompts. Offline mode accepts names, aliases and a small set of follow-ups such as "after Peepal Park" and "is it at House 42?". Spoken requests and open-ended language understanding require a key.
- The offline example and browser need no paid API calls. The first example uses a different map from the website.

## 2. Enable speech

Create a key in the [Sarvam dashboard](https://dashboard.sarvam.ai/). Stop the server. Copy the template once. Keep an existing .env if you have one.

~~~powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
~~~

Paste your actual key after the equals sign on the first setting. Keep this file beside pyproject.toml. Never put it in JavaScript or commit it to Git.

~~~dotenv
SARVAM_API_KEY=replace_this_with_your_key
LIVE_TURN_LIMIT=60
~~~

Save, close Notepad and restart.

~~~powershell
uv run --all-extras indic-rlvr
~~~

Refresh the page. Select your language, press New delivery and check **Use Sarvam for replies**. Tap **Speak**, allow microphone access, ask where the named recipient lives and tap **Stop & send**. Recordings stop automatically after about 19 seconds. Replay plays the last returned audio locally. Live text buttons use chat and TTS. Microphone input adds STT. Untick the box to return to offline questions.

An optional microphone-free check synthesizes a Hindi question, transcribes it, processes the answer and writes answer.wav. It uses credits independently of the web demo limit.

~~~powershell
uv run --all-extras python examples/live_check.py
Start-Process .\answer.wav
~~~

Common issues

- Missing pyproject.toml means PowerShell is in the wrong directory. Use Get-ChildItem to find the extracted project.
- If the console cannot display Indic text, run `$env:PYTHONUTF8 = "1"` in PowerShell and use Windows Terminal with appropriate fonts.
- If voice is disabled, check the exact filename .env (avoid .env.txt), the remaining server limit and any existing SARVAM_API_KEY environment variable. Existing variables take precedence over .env. Restart the server after changes.
- Use localhost or HTTPS for microphone permission. In a browser on another device, plain HTTP on a LAN address is insufficient.
- HTTP 401/403 usually means the key or model access needs attention. For 429, check rate limits and billing. For 400, compare the selected voice and model with the current Sarvam catalog. Unrecovered errors leave the conversation unchanged. A successful template fallback counts as a turn.
- If an older uv cannot read the lockfile, update it using your installation method. The project was built with uv 0.13.15.

## 3. Use the library in your own simulator

Run the random population example and automated tests.

~~~powershell
uv run --all-extras python examples/random_population.py
uv run --all-extras pytest -q
~~~

From a different uv project, install the local source in editable mode. Adjust the absolute path to match your extraction folder.

~~~powershell
uv add --editable "C:\Projects\Indic-RLVR"
~~~

For live audio in that project add the voice extra instead.

~~~powershell
uv add --editable "C:\Projects\Indic-RLVR" --extra voice
~~~

The distribution is named Indic-RLVR. Import it as indic_rlvr. The following example runs from the extracted repository. When using another folder, update the JSON path.

~~~python
from indic_rlvr import WorldGraph, Human, Position, PedestrianManager, Question

world = WorldGraph.from_json("examples/street.json")
sim = PedestrianManager(world, seed=42)
sim.add_human(Human(
    id="neighbour", position=Position(at="bus"),
    known=["bus", "park", "shop"],
    roads=[("bus", "park"), ("park", "shop")],
    hints={"order": "shop"},
))
session = sim.start_conversation("neighbour", agent_id="courier")
reply = sim.ask(session, Question(intent="locate", target="order"))
print(reply.text)
print(sim.interact_text(session, "What next?").text)
sim.end_conversation(session)
~~~

For live voice, pass provider=Sarvam(api_key) when building the manager. Call sim.interact(session, wav_bytes) or await sim.ainteract(session, wav_bytes). The reply contains audio bytes, text, spoken text, transcript, language, source and status. Pass only reply.audio to an audio-only policy. Close the Sarvam client when finished. For caller-managed retries reuse a request_id for exactly the same turn. The manager remembers the 32 most recent keyed responses.

### What belongs where

| Edit | File |
|---|---|
| Make a custom map | examples/street.json |
| Define one person and start a conversation | examples/first_run.py |
| Change population probabilities | examples/random_population.py |
| Landmark, destination and road schemas | src/indic_rlvr/world.py |
| Role defaults and knowledge sampling | src/indic_rlvr/population.py |
| Sessions, resets, patience, live vs offline | src/indic_rlvr/manager.py |
| Entity matching and permissible routes | src/indic_rlvr/dialogue.py |
| Identity, pace, voice pools and recall | src/indic_rlvr/personality.py |
| Combined dialogue, retries and debug logging | src/indic_rlvr/conversation.py |
| Private map and factual checks | src/indic_rlvr/grounding.py |
| Localized wording and parsing | src/indic_rlvr/speech.py and language.py |
| Demo sign pronunciations | src/indic_rlvr/signs.py |
| REST calls, models, timeouts and TTS cache | src/indic_rlvr/sarvam.py |
| Optional in-memory recording and replay | src/indic_rlvr/replay.py |
| Change demo maps or game rules | src/indic_rlvr/game.py |
| Browser API and limits | src/indic_rlvr/server.py |
| Browser layout, map and audio capture | src/indic_rlvr/static/ |

### World and population rules

1. Use unique string IDs for landmarks and separate IDs for orders. A destination maps a public recipient name to a private landmark ID. Human.hints maps an order to a known referral landmark. Human.addresses lists orders whose exact location is known. A person can recognize a building without knowing who lives there.
2. World roads default to both ways. A person's roads are directed, so list both directions if known. A route can only use those edges. Distances default to 1. If you use hops instead of metres, tune the role decay scales and radius accordingly. WorldGraph.from_networkx accepts a simple Graph or DiGraph with landmarks already attached as nodes and weight or distance on roads. It does not extract streets from images or simulator meshes.
3. For fixed people use add_human. For sampled people use generate_population(PopulationConfig(...)). Generation replaces the population, so add hand-authored people afterwards. Weights between 0 and 1 are normalized. Shopkeepers spawn only at kind="shop". With no valid shops, the generator removes that role and renormalizes or raises if no role remains.
4. Landmark familiarity combines a role baseline, density times exp(-distance/radius) and a salience bonus. Exact address probability is role maximum times exp(-distance/scale). Distance is measured from a fixed familiarity anchor. These are configurable simulation assumptions, not empirical population estimates. update_position changes a person's current position without changing knowledge. For a road position pass Position(at="bus", towards="park", progress=0.25).
5. The simulator enforces interaction distance, movement, collisions, rewards, observations and termination. Start a session per human and policy. Pass language="hi-IN" when starting or changing a turn. Use suspend and resume to preserve a conversation for 120 seconds by default. Patience is shared across sessions for one agent-human pair until reset. Recent history is capped at eight turns.
6. reset() restores the starting population and clears sessions. reset(seed=19, regenerate=True) resamples the last population config and drops later manual additions. Use export_population and load_population to share exact configurations. Live model outputs can vary. Wrap the provider in Replay(provider) to cache calls in RAM. Set the wrapper's provider to None and repeat identical inputs from a fresh session for API-free replay. Clear it after use. The browser does not enable this optional recording layer.

## 4. Language and observation boundaries

The 11 REST locales are en-IN, hi-IN, bn-IN, ta-IN, te-IN, kn-IN, ml-IN, mr-IN, gu-IN, pa-IN and od-IN. The demo uses your chosen locale for every local. The library supports mixed populations with secondary languages. Set localized landmark labels in names and spelling variants in aliases. The demo retains English map signs across languages.

[Saaras v4](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api) receives audio. [Sarvam 105B](https://docs.sarvam.ai/api/token-factory/chat-completions) receives a single simulated pedestrian’s known graph and associations in natural speech mode. The application does not export the global map to the model. A pedestrian with complete knowledge could still know all of it. Only use fictional maps, addresses and names or information you have permission to share. [Bulbul v4 Flash](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api) speaks the result. No translation API is needed. Recognition, language generation and entity matching can make mistakes.

The demo reserves reliable guides along one path and samples the other locals. Arbitrary library populations may have no solution. The game discloses the full map and personal knowledge only after completion or abandonment. SPL is zero for an abandoned game and optimal distance divided by traveled distance for success. All demo roads have the same length. Distinct facts counts route edges, referrals, confirmations and addresses, not information-theoretic gain.

## 5. Distribution and hosting

Build a wheel and source archive with the following command.

~~~powershell
uv build
~~~

A prebuilt wheel is included in dist. Install it from another uv project with an adjusted path.

~~~powershell
uv add "C:\Projects\Indic-RLVR\dist\indic_rlvr-0.3.0-py3-none-any.whl"
~~~

The package has not been published. Check PyPI name availability and release credentials before publishing. The GitHub workflow runs tests and builds on Windows and Linux. It never publishes.

For hosting, point a Docker-capable host at the Dockerfile or use these commands from the repository on a Python host.

~~~sh
uv sync --locked --extra demo --no-dev
uv run --no-sync uvicorn indic_rlvr.server:app --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log
~~~

Set the key as a host secret. Use HTTPS and a single worker. The demo keeps games in memory, expires access after 30 minutes of inactivity, and prunes stale games on the next start. It permits 100 concurrent games. Refreshing starts a new one. LIVE_TURN_LIMIT caps attempts per process including failed turns, not currency or individual calls. Restarts reset it. Use upstream request limits, budget controls and access protection before public sharing. Raw input audio is processed in memory and sent to Sarvam for live recognition. Session state includes transcripts and may cache synthesized replies. Use fictional recipients and addresses.
