"""Pair by seed, rebuild the policy for each episode and keep the raw outcomes."""

from statistics import mean


def evaluate(make_env, make_agent, languages, seeds):
    rows = []
    seeds = list(seeds)
    for lang in languages:
        env = make_env(lang)
        try:
            for seed in seeds:
                obs, _ = env.reset(seed=seed)
                agent = make_agent(lang, env.ask)
                total = 0
                while True:
                    obs, r, end, limit, info = env.step(agent(obs))
                    total += r
                    if end or limit:
                        rows.append(
                            dict(
                                language=lang,
                                seed=seed,
                                score=round(total, 4),
                                truncated=limit,
                                **info,
                            )
                        )
                        break
        finally:
            env.close()
    return rows


def summarize(rows):
    return {
        key: round(mean(row[key] for row in rows), 4)
        for key in ("success", "questions", "steps", "score")
    }
