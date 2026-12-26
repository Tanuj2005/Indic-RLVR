"""Optional exact replay of a short experiment, stored in memory."""

from .sarvam import ProviderError


class Replay:
    """Wrap a provider to cache its calls, then disconnect it for deterministic replay.

    Input WAVs, text and output WAVs are retained in RAM until clear() or disposal.
    Use only for experiments with data you have permission to retain.
    """

    def __init__(self, provider=None):
        self.provider = provider
        self.calls = {}

    def _call(self, name, *args):
        key = (name, *args)
        if key not in self.calls:
            if self.provider is None:
                raise ProviderError(f"No recording for this {name} call")
            self.calls[key] = getattr(self.provider, name)(*args)
        return self.calls[key]

    def listen(self, wav, language):
        return self._call("listen", wav, language)

    def understand(self, text, history, vocabulary):
        return self._call("understand", text, tuple(history), tuple(vocabulary))

    def speak(self, text, language, speaker, pace):
        return self._call("speak", text, language, speaker, pace)

    def clear(self):
        self.calls.clear()
