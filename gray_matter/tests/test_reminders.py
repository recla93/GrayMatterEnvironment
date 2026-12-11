"""SELF's ignored-reminders count (gray_matter/bench/reminders.py)."""
import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "reminders", Path(__file__).resolve().parents[1] / "bench" / "reminders.py")
reminders = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(reminders)


def test_a_reminder_passes_unless_a_fact_is_saved_after_it():
    reminders._demo()
