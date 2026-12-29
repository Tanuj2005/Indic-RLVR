# Indic-RLVR

**Indic-RLVR is a Python library that lets reinforcement learning agents ask simulated pedestrians for directions in 10 Indian languages and English.**

A courier reaches the right neighbourhood with a parcel for Rajesh Sharma but no house number. A passerby knows the way to Gupta Stationery. The shopkeeper knows which door belongs to Sharma Ji.

To find the right door, the courier must gather information while navigating. Indic-RLVR lets researchers study how an agent decides **whom to ask, what to ask next and when it knows enough to move**.

## How it works

- **Map the neighbourhood.** Connect landmarks with roads and keep the delivery address hidden from the agent.
- **Give each pedestrian partial knowledge.** Define what each person knows or generate a population from a seed. A nearby shopkeeper is more likely to know the address than a visitor across town.
- **Let the agent ask follow-up questions.** Pedestrians can express uncertainty, ask for clarification or refer the agent elsewhere. The conversation remembers the original destination while the agent asks about intermediate landmarks.

Your simulator controls movement, observations and rewards. Indic-RLVR manages the pedestrians, their knowledge and dialogue.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and run the [two-pedestrian example](examples/first_run.py) from the repository root. No API key is required.

```bash
uv sync --locked --all-extras
uv run --all-extras python examples/first_run.py
```

The browser demo uses the library in four simulated neighbourhoods. To play as the courier, start the local server.

```bash
uv run --all-extras indic-rlvr
```

Open [localhost:8000](http://127.0.0.1:8000), choose **Mohalla**, click **New delivery**, then **Ask address**. The episode review shows your route and what each pedestrian knew.

## Live voice with Sarvam AI

Copy `.env.example` to `.env`, set `SARVAM_API_KEY` using the [Sarvam dashboard](https://dashboard.sarvam.ai/) and restart the server. Enable **Use Sarvam for replies** and click **Speak**. Keep your key out of Git.

| Model | Role |
| --- | --- |
| Saaras v4 | Transcribes the agent’s spoken question. |
| Sarvam-105B | Interprets the question, drafts a reply using the pedestrian’s knowledge and checks it against the facts allowed for that turn. |
| Bulbul v4 Flash | Speaks the reply in the pedestrian’s assigned voice. |
