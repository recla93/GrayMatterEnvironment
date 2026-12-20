"""The domain auto-switch: one rule, and no second writer on a live graph."""


def test_the_hysteresis_rule_exists_once():
    """`auto` and `store_turn` must share one implementation of the switch.

    `auto` carried an inline copy of `_signal_domain_switch` — same rules,
    separately maintained — and it had already diverged twice: the copy never
    called `_save_domain_signal()`, so a signal counted there was forgotten
    between turns. Two copies of one rule drift in silence,
    because nothing fails when they do. This is what fails.
    """
    import pathlib

    import neuron.server as srv

    src = pathlib.Path(srv.__file__).read_text(encoding="utf-8")
    counter_bumps = src.count('_domain_signal["count"] += 1')
    assert counter_bumps == 1, (
        f"la regola dell'isteresi e' implementata {counter_bumps} volte: "
        "una copia tornera' a divergere")
    assert "_signal_domain_switch(" in src


def test_the_domain_signal_never_opens_a_second_sqlite3_writer():
    """The signal lives in the live graph's meta. A plain sqlite3 connection
    closed on a live libSQL graph deletes its WAL (db.connect_read_only); until
    2026-12-03 store_turn did that on every turn, auto-switch on or off."""
    import pathlib

    import neuron.server as srv

    src = pathlib.Path(srv.__file__).read_text(encoding="utf-8")
    body = src[src.index("def _load_domain_signal"):src.index("def _bootstrap_domain_keywords")]
    assert "import sqlite3" not in body and "sqlite3.connect(" not in body
