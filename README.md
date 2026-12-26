# Indic-RLVR

A Python library for giving simulated locals limited knowledge of a road network and a voice. It comes with four small delivery games. Move between landmarks, ask for an address, then follow up or ask another person. The core library is independent of the demo.

## Intent debugging in 0.1.2

For an upgrade, extract into a new folder, copy your previous .env beside pyproject.toml, and run the Windows steps below. The built-in diagnostics replace any temporary print statements.

To see intent diagnostics in your PowerShell terminal, set INDIC_RLVR_DEBUG=1 in .env and restart the app. The setting is off by default. It logs validation categories, attempts and the selected intent source, excluding raw replies, names, transcripts, audio and credentials. Use Old City, seed 42, हिन्दी, New delivery, then ask the first resident “गुप्ता फैमिली कहाँ पे रहती है पता है क्या?” Follow up with “उसके बाद क्या?”

The classifier requests a strict JSON schema from Sarvam 105B, validates it locally and changes the instruction on a failed classification retry. A local match takes priority for a recognized simple request. When both classification attempts fail and the local parser has no match, the game reports an error without advancing the conversation. Live attempts can still count toward provider usage and the server limit.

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
- HTTP 401/403 usually means the key or model access needs attention. For 429, check rate limits and billing. For 400, compare the selected voice and model with the current Sarvam catalog. No provider error consumes a conversational turn.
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

For live voice, pass provider=Sarvam(api_key) when building the manager. Call sim.interact(session, wav_bytes) or await sim.ainteract(session, wav_bytes). The reply contains audio bytes, text, transcript, language and status. Pass only reply.audio to an audio-only policy. Close the Sarvam client when finished. For caller-managed retries reuse a request_id for exactly the same turn. The manager remembers the 32 most recent keyed responses.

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
| Localized templates and offline parser | src/indic_rlvr/language.py |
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

[Saaras v4](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api) receives audio. [Sarvam 105B](https://docs.sarvam.ai/api/token-factory/chat-completions) classifies intent and names from the transcript, recent turns and public recipient names. It receives no road graph or private address mapping. Python selects known facts, then renders localized templates. [Bulbul v4 Flash](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api) speaks the result. No translation API is needed. Templates constrain what can be said, while recognition and entity matching can still make mistakes.

The demo reserves reliable guides along one path and samples the other locals. Arbitrary library populations may have no solution. The game discloses the full map and personal knowledge only after completion or abandonment. SPL is zero for an abandoned game and optimal distance divided by traveled distance for success. All demo roads have the same length. Distinct facts counts route edges, referrals, confirmations and addresses, not information-theoretic gain.

## 5. Distribution and hosting

Build a wheel and source archive with the following command.

~~~powershell
uv build
~~~

A prebuilt wheel is included in dist. Install it from another uv project with an adjusted path.

~~~powershell
uv add "C:\Projects\Indic-RLVR\dist\indic_rlvr-0.1.2-py3-none-any.whl"
~~~

The package has not been published. Check PyPI name availability and release credentials before publishing. The GitHub workflow runs tests and builds on Windows and Linux. It never publishes.

For hosting, point a Docker-capable host at the Dockerfile or use these commands from the repository on a Python host.

~~~sh
uv sync --locked --extra demo --no-dev
uv run --no-sync uvicorn indic_rlvr.server:app --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log
~~~

Set the key as a host secret. Use HTTPS and a single worker. The demo keeps games in memory, expires access after 30 minutes of inactivity, and prunes stale games on the next start. It permits 100 concurrent games. Refreshing starts a new one. LIVE_TURN_LIMIT caps attempts per process including failed turns, not currency or individual calls. Restarts reset it. Use upstream request limits, budget controls and access protection before public sharing. Raw input audio is processed in memory and sent to Sarvam for live recognition. Session state includes transcripts and may cache synthesized replies. Use fictional recipients and addresses.
