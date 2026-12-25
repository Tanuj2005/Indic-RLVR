"""A transparent baseline. Receives observations only, never the hidden task."""

from indic_rlvr import decode

from .shop import COUNTER, ITEMS, STOPS, Move


def matches(text, language):
    words = language.words
    # Token boundaries matter. Bengali tea (চা) is a prefix of rice (চাল).
    tokens = set(text.casefold().translate(str.maketrans("।.,?", "    ")).split())

    def mentioned(key):
        return words[key].casefold() in tokens

    explicit = any(mentioned(j.variant) for j in ITEMS)
    return [
        i
        for i, item in enumerate(ITEMS)
        if mentioned(item.category) and (not explicit or mentioned(item.variant))
    ]


def interpret(api, text):
    labels = ", ".join(f"{i}={a.variant} {a.category}" for i, a in enumerate(ITEMS))
    answer = api.chat(
        "Select all catalogue entries consistent with this customer request and any clarification. "
        "If only a category is specified include BOTH variants. Return only comma separated digits. Catalogue "
        + labels,
        text,
    )
    ids = sorted(set(int(x.strip()) for x in answer.split(",")))
    if not ids or min(ids) < 0 or max(ids) >= len(ITEMS):
        raise ValueError(f"Invalid model selection: {answer}")
    return ids


def walk(scene, product):
    x, y, held, *shelves = scene.tolist()
    tx, ty = COUNTER if held != 6 else STOPS[shelves.index(product)]
    if x < tx:
        return Move.RIGHT
    if x > tx:
        return Move.LEFT
    if y < ty:
        return Move.DOWN
    if y > ty:
        return Move.UP
    return Move.PICK if held == 6 else Move.DROP


class Agent:
    def __init__(self, language, ask, policy="clarify", api=None, voice=False):
        self.language = language
        self.ask = ask
        self.policy = policy
        self.api = api
        self.voice = voice
        self.heard = []
        self.candidates = []

    def __call__(self, obs):
        reply = decode(obs["reply"])
        if not self.heard or (reply and len(self.heard) == 1):
            if self.voice:
                wav = obs["wav"][: obs["wav_length"]].tobytes()
                message = self.api.transcribe(
                    wav, "codemix" if self.language.name == "Hinglish" else "transcribe"
                )
            else:
                message = reply or decode(obs["request"])
            self.heard.append(message)
            text = " ".join(self.heard)
            self.candidates = (
                interpret(self.api, text) if self.api else matches(text, self.language)
            )
        if not reply and (
            self.policy == "always"
            or (self.policy == "clarify" and len(self.candidates) > 1)
        ):
            return self.ask
        return walk(obs["scene"], self.candidates[0])
