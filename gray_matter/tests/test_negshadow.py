"""V8 shadow mode: the 'never useful after n' rule replayed on the judge's verdicts."""
from gray_matter.bench.negshadow import simulate


def test_the_rule_cuts_only_facts_never_useful():
    rows = [{"t": 1, "shown": ["a", "b"], "used": []},
            {"t": 2, "shown": ["a", "b"], "used": []},
            {"t": 3, "shown": ["a", "b", "c"], "used": ["c"]},
            {"t": 4, "shown": ["a", "b"], "used": []}]
    # a: useless every time -> cut from turn 2 on. b: useful at t1 -> never cut.
    v = {"1|a": 0, "2|a": 0, "3|a": 0, "4|a": 0,
         "1|b": 1, "2|b": 0, "3|b": 0, "4|b": 1}
    s = simulate(rows, v, n=1)
    assert s["cut_useless"] == 3 and s["cut_useful"] == 0          # a at t2, t3, t4
    assert [f for f, _ in s["silenced"]] == ["a"]                  # b was useful once: protected
    assert s["judged"] == 9 and s["useful"] == 3                   # c counts useful: the turn used it
    assert round(s["precision_after"], 3) == round(3 / 6, 3)


def test_n_two_waits_for_a_second_useless_showing():
    rows = [{"t": t, "shown": ["a"], "used": []} for t in (1, 2, 3)]
    s = simulate(rows, {"1|a": 0, "2|a": 0, "3|a": 1}, n=2)
    assert s["cut_useful"] == 1 and s["cut_useless"] == 0 and s["useful_kept"] == 0.0


def test_judge_starts_ollama_when_down_and_stops_it(monkeypatch, tmp_path):
    """09/12: the PC is off at night, the task runs at wake before Ollama is up and
    skipped every pair. Now it starts Ollama, judges, and stops what it started."""
    from gray_matter.bench import negshadow as N
    (tmp_path / "use_experiment.jsonl").write_text(
        '{"t": 1, "shown": ["f1"], "used": [], "msg": "hi"}\n', encoding="utf-8")
    monkeypatch.setattr(N, "_logs", lambda: tmp_path)
    monkeypatch.setattr(N, "fact_texts", lambda g: {"f1": "a fact"})
    monkeypatch.setattr(N, "_graphs", lambda g: None)
    monkeypatch.setattr(N, "ask", lambda m, r, t: 1)
    up = iter([False, True])
    monkeypatch.setattr(N, "_ollama_up", lambda wait=0.0: next(up))

    class Proc:
        stopped = False
        def terminate(self): Proc.stopped = True
    monkeypatch.setattr(N, "_start_ollama", lambda: Proc())
    monkeypatch.setattr(N, "_stop", lambda p: p.terminate())
    assert N.main(["judge"]) == 0
    assert Proc.stopped and (tmp_path / "negshadow.json").read_text() == '{"1|f1": 1}'
