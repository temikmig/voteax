from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.polls.domain import (
    Option,
    Poll,
    PollState,
    PollValidation,
    ResultRow,
    Results,
    validate_poll,
)


def test_normalizes_code_points_and_space() -> None:
    assert validate_poll(
        "  cafe\u0301\t вопрос  ", ["  Один  ", "два\u00a0 слова "]
    ) == (
        "café вопрос",
        ("Один", "два слова"),
    )
    assert validate_poll("😀" * 120, ["é" * 48, "два"])[0] == "😀" * 120


@pytest.mark.parametrize(
    ("question", "options", "field", "code"),
    [
        (" ", ["Один", "Два"], "question", "invalid_question"),
        ("а" * 121, ["Один", "Два"], "question", "invalid_question"),
        ("Q", ["Один"], "options", "invalid_option_count"),
        ("Q", list("abcdefg"), "options", "invalid_option_count"),
        ("Q", ["Один", "\t"], "options.1", "invalid_option"),
        ("Q", ["Один", "а" * 49], "options.1", "invalid_option"),
        ("Q", ["é", "E\u0301"], "options.1", "duplicate_option"),
        ("Q", ["Straße", "STRASSE"], "options.1", "duplicate_option"),
    ],
)
def test_invalid_fields(
    question: str, options: list[str], field: str, code: str
) -> None:
    with pytest.raises(PollValidation) as info:
        validate_poll(question, options)
    assert (info.value.field, info.value.code) == (field, code)


def test_largest_remainder_and_ties() -> None:
    now = datetime.now(UTC)
    poll = Poll(
        uuid4(),
        "ABCDEFGH23",
        "Q",
        PollState.CLOSED,
        now,
        now,
        now,
        now + timedelta(days=7),
    )
    options = tuple(Option(uuid4(), index, str(index)) for index in range(3))
    empty = Results(poll, tuple(ResultRow(option, 0) for option in options))
    assert (empty.total, empty.percentages, empty.leaders) == (0, (0, 0, 0), ())
    tied = Results(poll, tuple(ResultRow(option, 1) for option in options))
    assert tied.total == 3
    assert tied.percentages == (34, 33, 33)
    assert tied.leaders == tuple(option.id for option in options)
    single = Results(
        poll,
        tuple(
            ResultRow(option, n) for option, n in zip(options, (1, 0, 2), strict=True)
        ),
    )
    assert single.percentages == (33, 0, 67)
    assert single.leaders == (options[2].id,)
