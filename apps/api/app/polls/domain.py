from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from unicodedata import normalize
from uuid import UUID


class PollState(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"


class PollNotFound(Exception):
    pass


class PollConflict(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class PollValidation(Exception):
    def __init__(self, field: str, code: str) -> None:
        super().__init__(field, code)
        self.field = field
        self.code = code


@dataclass(frozen=True)
class Poll:
    id: UUID
    code: str
    question: str
    state: PollState
    created_at: datetime
    opened_at: datetime | None
    closed_at: datetime | None
    expires_at: datetime


@dataclass(frozen=True)
class Option:
    id: UUID
    position: int
    label: str


@dataclass(frozen=True)
class CreatedPoll:
    poll: Poll
    options: tuple[Option, ...]
    created: bool


@dataclass(frozen=True)
class Vote:
    option_id: UUID
    created_at: datetime
    created: bool


@dataclass(frozen=True)
class ResultRow:
    option: Option
    count: int


@dataclass(frozen=True)
class Results:
    poll: Poll
    rows: tuple[ResultRow, ...]

    @property
    def total(self) -> int:
        return sum(row.count for row in self.rows)

    @property
    def leaders(self) -> tuple[UUID, ...]:
        highest = max((row.count for row in self.rows), default=0)
        return tuple(
            row.option.id for row in self.rows if highest > 0 and row.count == highest
        )

    @property
    def percentages(self) -> tuple[int, ...]:
        total = self.total
        if not total:
            return (0,) * len(self.rows)
        shares = [divmod(row.count * 100, total) for row in self.rows]
        rounded = [value for value, _ in shares]
        remainder_order = sorted(
            range(len(shares)), key=lambda index: -shares[index][1]
        )
        for index in remainder_order[: 100 - sum(rounded)]:
            rounded[index] += 1
        return tuple(rounded)


def normalize_text(value: str) -> str:
    return normalize("NFC", " ".join(value.split()))


def _storable(value: str) -> bool:
    if "\x00" in value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def validate_poll(question: str, options: Sequence[str]) -> tuple[str, tuple[str, ...]]:
    normalized_question = normalize_text(question)
    if not 1 <= len(normalized_question) <= 120 or not _storable(normalized_question):
        raise PollValidation("question", "invalid_question")
    if not 2 <= len(options) <= 6:
        raise PollValidation("options", "invalid_option_count")
    cleaned_options: list[str] = []
    seen: set[str] = set()
    for index, option in enumerate(options):
        label = normalize_text(option)
        field = f"options.{index}"
        if not 1 <= len(label) <= 48 or not _storable(label):
            raise PollValidation(field, "invalid_option")
        comparison = normalize("NFC", label.casefold())
        if comparison in seen:
            raise PollValidation(field, "duplicate_option")
        seen.add(comparison)
        cleaned_options.append(label)
    return normalized_question, tuple(cleaned_options)
