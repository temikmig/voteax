"""Focused fixture and integrity checks without any HTTP or database writes."""

from collections import Counter
from unittest.mock import MagicMock, Mock
from urllib.error import URLError

import run


def test_assignments_have_deterministic_exact_distribution():
    options = ["one", "two", "three", "four"]
    assert Counter(run.assignment(100, "write-uniform", options)) == {
        "one": 25,
        "two": 25,
        "three": 25,
        "four": 25,
    }
    hot = run.assignment(1000, "write-hot", options)
    assert hot == run.assignment(1000, "write-hot", options)
    assert hot.count("one") == 900
    assert set(hot) == set(options)


def test_failed_receipt_reconciliation_does_not_discard_trial(monkeypatch):
    connection = MagicMock()
    connection.cursor.return_value.__enter__.return_value.fetchall.return_value = []
    results = {"state": "open", "total": 0, "options": [{"id": "one", "count": 0}]}
    api = Mock(side_effect=[URLError("timeout"), (200, results, None)])
    monkeypatch.setattr(run, "api", api)
    plan = {
        "profile": "write-uniform",
        "code": "TESTCODE01",
        "votes": [{"option": "one", "cookie": "synthetic"}],
    }
    rows = [
        {"kind": "vote", "index": 0, "valid": False, "status": 0, "conflict": False}
    ]
    outcome = run.reconcile("http://127.0.0.1:8000", connection, plan, ["one"], rows)
    assert outcome["unresolved_receipts"] == 1
    assert not outcome["consistent"]
    assert outcome["api"] == outcome["database"] == [0]


def test_closing_counts_are_independently_verified(monkeypatch):
    connection = MagicMock()
    connection.cursor.return_value.__enter__.return_value.fetchall.return_value = [
        ("one", 1)
    ]
    monkeypatch.setattr(
        run,
        "api",
        Mock(
            return_value=(
                200,
                {"state": "closed", "total": 1, "options": [{"id": "one", "count": 1}]},
                None,
            )
        ),
    )
    plan = {
        "profile": "mixed",
        "code": "TESTCODE01",
        "votes": [{"option": "one", "cookie": "synthetic"}],
    }
    rows = [
        {"kind": "vote", "index": 0, "valid": True},
        {"kind": "close", "counts": [0]},
    ]
    outcome = run.reconcile("http://127.0.0.1:8000", connection, plan, ["one"], rows)
    assert outcome["api"] == outcome["database"] == outcome["expected"] == [1]
    assert not outcome["consistent"]
    assert not outcome["close_agrees"]
