"""Small, reproducible language packs. Add a pack or replace the dialogue factory."""

from dataclasses import dataclass

from .tasks import Task


@dataclass(frozen=True)
class Dialogue:
    request: str
    question: str
    reply: str


@dataclass(frozen=True)
class Language:
    name: str
    code: str
    request: str
    question: str
    reply: str
    words: dict[str, str]

    def dialogue(self, task: Task) -> Dialogue:
        item = task.target
        variant = self.words[item.variant]
        noun = self.words[item.category]
        phrase = noun if task.ambiguous else f"{variant} {noun}"
        request = self.request.format(
            item=phrase, place=self.words[task.goal.destination]
        )
        return Dialogue(request, self.question, self.reply.format(variant=variant))
