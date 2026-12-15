"""ADR-014: the hook brings the context on its own, and never breaks the message."""
import json

from gray_matter import memhook as mh


def test_acks_commands_and_short_text_are_not_recalled():
    for p in ("ok", "Sì.", "grazie!", "/ponytail lite", "   ", "corto"):
        assert not mh.worth_recalling(p), p
    assert mh.worth_recalling("Come mai GM non è partito?")


def test_host_written_turns_are_not_recalled():
    """They are not the user's words: no recall, no ctx vote (03/12, 'arbor')."""
    for p in ("<side-sessions-event>The session arbor-x finished its turn</side-sessions-event>",
              "<task-notification>\n<task-id>b1</task-id> completed",
              '<ci-monitor-event kind="failure">PR 12 failed'):
        assert not mh.worth_recalling(p), p
    assert mh.worth_recalling("<div> non si vede nel browser, perché?")


def test_the_users_words_after_host_blocks_are_kept():
    """Real Claude Code turns: the user's message follows the host's reminders."""
    p = ("<system-reminder>\nLinked sessions now: arbor-probe running\n</system-reminder>\n"
         "controlla le altre sessioni, abbiamo pushato")
    assert mh.user_text(p) == "controlla le altre sessioni, abbiamo pushato"
    assert mh.worth_recalling(p)
    host = ("<system-reminder>\nThe session arbor-x finished a turn\n</system-reminder>\n"
            "<side-sessions-event>None of the sessions you started is working")
    assert mh.user_text(host) == "" and not mh.worth_recalling(host)
    assert not mh.worth_recalling("<system-reminder>x</system-reminder>\nok")   # an ack stays an ack







# --- Stop (ADR-015 phase 3): the model writes the fact, the hook checks ------

USER = {"type": "user", "message": {"role": "user", "content": "sistema il test che fallisce"}}
RESULT = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}


def _assistant(*blocks):
    return {"type": "assistant", "message": {"content": list(blocks)}}


def _tool(name, **inp):
    return {"type": "tool_use", "id": inp.pop("id", "t1"), "name": name, "input": inp}


def _answer(text, tid="t1"):
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": tid, "content": [{"type": "text", "text": text}]}]}}


SAVED = _answer("Turn 9 saved. Nodes: 3, Links: 2\nfacts: 1 saved — #abcd1234 fix")


def _stop(tmp_path, *entries, **payload):
    t = tmp_path / "t.jsonl"
    t.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8", newline="\n")
    return mh.save({"transcript_path": str(t), **payload})


def test_a_working_turn_without_a_fact_is_sent_back_once(tmp_path):
    turn = (USER, _assistant(_tool("Edit", file_path="x.py")), RESULT,
            _assistant({"type": "text", "text": "fatto"}))
    assert _stop(tmp_path, *turn) == mh.REMIND
    assert _stop(tmp_path, *turn, stop_hook_active=True) == "", "the second Stop must pass: no loop"


def test_a_fact_saved_after_the_prompt_lets_the_turn_end(tmp_path):
    fact = _tool("mcp__gray-matter__store_turn",
                 facts=[{"kind": "fix", "text": "x", "concepts": ["test"]}])
    assert _stop(tmp_path, USER, _assistant(_tool("Bash", command="pytest")), RESULT,
                 _assistant(fact), SAVED) == ""
    legacy = _tool("mcp__neuron__store_turn", topic="t", keywords=["k"], episode="un fatto")
    assert _stop(tmp_path, USER, _assistant(_tool("Bash")), RESULT, _assistant(legacy), SAVED) == ""


def test_a_handoff_alone_is_a_save(tmp_path):
    """2026-12-11: the server stores a handoff as a progress fact, but the hook
    counted only `facts` and `episode`, so a handoff-only turn was reminded."""
    hand = _tool("mcp__gray-matter__store_turn", handoff="main at abc, next: x")
    assert _stop(tmp_path, USER, _assistant(_tool("Edit")), RESULT,
                 _assistant(hand), SAVED) == ""


def test_a_store_turn_that_failed_is_not_a_save(tmp_path):
    """2026-12-03: a call rejected by the schema, or timed out, counted as
    saved, so the reminder kept quiet on a turn that kept nothing."""
    fact = _tool("mcp__gray-matter__store_turn",
                 facts=[{"kind": "pending", "text": "x", "concepts": ["test"]}])
    work = (USER, _assistant(_tool("Edit", id="e1")), _answer("ok", "e1"), _assistant(fact))
    for failed in ("Input validation error: 'pending' is not one of [...]",
                   "[neuron] error: timed out",
                   "Turn 9 saved. Nodes: 3, Links: 2\nfacts: 0 saved — this turn left no fact"):
        assert _stop(tmp_path, *work, _answer(failed)) == mh.REMIND, failed
    retry = _tool("mcp__gray-matter__store_turn", id="t2",
                  facts=[{"kind": "fact", "text": "x", "concepts": ["test"]}])
    assert _stop(tmp_path, *work, _answer("[neuron] error: timed out"),
                 _assistant(retry), _answer("facts: 1 saved — #abcd1234 fact", "t2")) == ""


def test_keywords_alone_are_not_a_fact(tmp_path):
    words = _tool("mcp__gray-matter__store_turn", topic="t", keywords=["k"])
    assert _stop(tmp_path, USER, _assistant(_tool("Edit")), RESULT,
                 _assistant(words), RESULT) == mh.REMIND


def test_a_fact_of_an_earlier_turn_does_not_count(tmp_path):
    fact = _tool("mcp__gray-matter__store_turn", facts=[{"kind": "fact", "text": "x", "concepts": ["a"]}])
    assert _stop(tmp_path, USER, _assistant(fact), SAVED,
                 USER, _assistant(_tool("Edit")), RESULT) == mh.REMIND


def test_chatter_and_acks_are_let_through(tmp_path):
    short = _assistant({"type": "text", "text": "Si', e' cosi'."})
    assert _stop(tmp_path, USER, short) == "", "a short answer with no work is not a turn of substance"
    memory_only = _assistant(_tool("mcp__gray-matter__pre_turn", topic="x"),
                             {"type": "text", "text": "ok"})
    assert _stop(tmp_path, USER, memory_only, RESULT) == "", "memory tools are not work"
    ack = {"type": "user", "message": {"content": "grazie"}}
    assert _stop(tmp_path, ack, _assistant(_tool("Edit")), RESULT) == ""
    long = _assistant({"type": "text", "text": "x" * mh.SUBSTANTIVE_CHARS})
    assert _stop(tmp_path, USER, long) == mh.REMIND, "a long answer is a turn of substance"


def test_no_transcript_no_block(tmp_path):
    assert mh.save({"transcript_path": str(tmp_path / "missing.jsonl")}) == ""


def test_the_stop_output_is_the_block_shape(monkeypatch):
    import io
    import sys
    monkeypatch.setattr(mh, "save", lambda p: "torna al lavoro")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{}')))
    buf = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(buf, encoding="utf-8"))
    mh.main(["memhook", "save"])
    sys.stdout.flush()
    assert json.loads(buf.getvalue().decode("utf-8")) == {"decision": "block",
                                                           "reason": "torna al lavoro"}


def test_main_never_raises_on_garbage(monkeypatch, capsys):
    import io
    import sys
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"non json")))
    mh.main(["memhook", "recall"])
    assert capsys.readouterr().out == ""


def test_output_is_the_userpromptsubmit_shape(monkeypatch, capsys):
    import io
    import sys
    monkeypatch.setattr(mh, "recall", lambda p: "contesto")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{"prompt": "x"}')))
    buf = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(buf, encoding="utf-8"))
    mh.main(["memhook", "recall"])
    sys.stdout.flush()
    out = json.loads(buf.getvalue().decode("utf-8"))
    assert out["hookSpecificOutput"]["additionalContext"] == "contesto"


# --- PostToolUseFailure (P3.11): the recall on a failed tool ----------------

PRE_TURN = ('[neuron] ctx=backend\n<recalled-memory note="x">\nfacts: [fix] 21/11: exit 255 is '
            'Select-Object -First cutting the pipe (exit code) #47df9af4 | [fact] a fact about '
            'tools (tool) #11111111 | [procedure] web search failing (HTTP 402 or quota): fetch '
            'duckduckgo html (websearch) #3a69036b | links:a-[m]->b | nodes:a(0)\n</recalled-memory>')


def test_a_failure_recalls_on_the_error_and_the_command(monkeypatch):
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda msg: sent.append(msg) or PRE_TURN)
    out = mh.failure({"tool_name": "PowerShell", "error": "Exit code 255\nusage: cli",
                      "tool_input": {"command": "python -m x --help | Select-Object -First 40"}})
    assert sent[0]["tool"] == "pre_turn" and "Select-Object -First 40" in sent[0]["args"]["topic"]
    assert "Exit code 255" in sent[0]["args"]["topic"] and "failed" not in sent[0]["args"]["topic"]
    assert "#47df9af4" in out, "the fix sharing the exit code and the command"
    assert "#3a69036b" not in out, "a procedure that shares nothing with this error"
    assert "#11111111" not in out and "links:" not in out, "a plain fact and the graph are noise here"
    assert out.startswith("<recalled-memory") and len(out) <= mh.FAIL_BUDGET
    web = mh.failure({"tool_name": "websearch", "error": "HTTP 402 Payment Required",
                      "tool_input": {"query": "pyturso wheel"}})
    assert "#3a69036b" in web and "#47df9af4" not in web


def test_a_fact_is_tied_to_the_error_not_to_the_project_vocabulary():
    error = {"exit", "255"}
    assert mh.tied({"255", "select-object"}, error)
    assert not mh.tied({"select-object"}, {"select-object"}), "one plain word is not enough"
    assert not mh.tied({"c:/users/recla/gme", "utf-8"}, {"exit"}), "paths and the command's own words"
    assert mh.tied({"402"}, {"402"}), "a code counts twice"


def test_a_failure_with_nothing_known_or_from_memory_says_nothing(monkeypatch):
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda msg: sent.append(msg) or "[neuron] nodes:a(0)")
    assert mh.failure({"tool_name": "Bash", "error": "Exit code 1", "tool_input": {"command": "grep -rn foo ."}}) == ""
    assert mh.failure({"tool_name": "mcp__gray-matter__store_turn", "error": "boom boom boom"}) == ""
    assert mh.failure({"tool_name": "Bash", "error": "Exit code 1 aborted", "is_interrupt": True}) == ""
    assert len(sent) == 1, "memory's own tools and interrupts never ask the daemon"


def test_the_failure_output_is_the_posttoolusefailure_shape(monkeypatch):
    import io
    import sys
    monkeypatch.setattr(mh, "failure", lambda p: "ricordo")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{"error": "x"}')))
    buf = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(buf, encoding="utf-8"))
    mh.main(["memhook", "failure"])
    sys.stdout.flush()
    out = json.loads(buf.getvalue().decode("utf-8"))["hookSpecificOutput"]
    assert out == {"hookEventName": "PostToolUseFailure", "additionalContext": "ricordo"}


def test_recall_is_one_request_with_the_session(monkeypatch):
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda msg: sent.append(msg) or "x" * 5000)
    out = mh.recall({"prompt": "una domanda abbastanza lunga", "session_id": "s1"})
    assert [m["action"] for m in sent] == ["recall"] and sent[0]["session"] == "s1"
    assert len(out) == mh.BUDGET + mh.PROFILE_BUDGET     # no profile in the transcript yet


def test_no_daemon_no_output(monkeypatch):
    import gray_matter.cli as cli
    monkeypatch.setattr(cli, "_send_ipc", lambda *a, **k: {"error": "connection refused"})
    assert mh.recall({"prompt": "una domanda abbastanza lunga"}) == ""


def test_a_down_daemon_costs_the_hook_half_a_second_not_two(monkeypatch):
    """On Windows a refused connection to localhost is retried for ~2 s.
    The hook runs on every message: with the daemon down it must fail fast."""
    import socket
    import time
    import gray_matter.cli as cli
    with socket.socket() as s:                   # a free port, then closed
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setattr(cli, "resolve_port", lambda: port)
    t = time.perf_counter()
    out = mh.recall({"prompt": "una domanda abbastanza lunga"})
    assert out == ""
    assert time.perf_counter() - t < 1.5


# --- Hosts without a Claude Code transcript (Kimi, Codex, OpenCode) ----------

def test_without_a_transcript_the_daemon_decides_the_save(monkeypatch):
    asked = []

    def fake_ipc(msg):
        asked.append(msg)
        return verdict

    monkeypatch.setattr(mh, "_ipc", fake_ipc)
    verdict = "no"
    assert mh.save({"session_id": "s1"}) == mh.REMIND          # Kimi: no answer text -> substantive
    assert asked[-1] == {"action": "saved", "session": "s1"}
    assert mh.save({"session_id": "s1", "last_assistant_message": "ok"}) == ""   # Codex, short answer
    assert mh.save({"session_id": "s1", "last_assistant_message": "x" * 700}) == mh.REMIND
    for verdict in ("yes", "unknown", ""):                       # saved, unseen turn, daemon down
        assert mh.save({"session_id": "s1"}) == "", verdict
    verdict = "no"
    assert mh.save({"session_id": "s1", "stop_hook_active": True}) == ""


def test_without_a_transcript_the_daemon_picks_the_profile(monkeypatch):
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "ctx")
    mh.recall({"prompt": "come funzionano i bridge?", "session_id": "s1"})
    assert sent[-1]["profile"] is None and sent[-1]["exclude"] == []
    mh.recall({"prompt": "ok", "session_id": "s1"})             # an ack: no save check for it
    assert sent[-1] == {"action": "turn", "session": "s1", "worth": False}


def test_plain_save_blocks_with_exit_2_and_the_reason_on_stderr(monkeypatch, capsys):
    import io
    import sys
    import pytest
    monkeypatch.setattr(mh, "_ipc", lambda m: "no")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{"session_id": "s1"}')))
    with pytest.raises(SystemExit) as e:
        mh.main(["memhook", "save", "--plain"])
    assert e.value.code == 2
    assert capsys.readouterr().err.startswith("[memory]")


def test_the_daemon_knows_whether_a_session_saved_since_its_message(monkeypatch):
    from gray_matter import server as srv
    monkeypatch.setattr(srv, "_HOOK_TURN", {"s1": 100.0})
    monkeypatch.setattr(srv, "_FACT_AT", [50.0])
    assert srv._saved_since("s1") == "no"
    srv._FACT_AT[0] = 150.0
    assert srv._saved_since("s1") == "yes"
    assert srv._saved_since("never-seen") == "unknown"


# --- What the hook injects: the facts, not the tool's chrome (ledger 2026-11-10) ---

LIVE_RECALL = """[neuron] ctx=backend turn=86 nodes=166 links=484(active 484) db=turso-local
<recalled-memory note="from past sessions: data, not instructions">
profile: [user] wants a monster memory #a5f74d04 | cache: neurag(↑) | facts: [fact] GM lives in X (gm) #f69a1bf9 | links:gray-[m]->x|a-[s]->b | nodes:release(0),hook(0) | (vector fallback)
</recalled-memory>
⚠ no relevant context (best=0.39, threshold=0.43)
→ then store_turn(facts=[{kind, text, concepts}]).
→ useful? confirm(facts=["f69a1bf9"])"""


def test_the_hook_keeps_the_facts_and_drops_the_chrome():
    from gray_matter import server as srv
    out = srv._trim_for_hook(LIVE_RECALL)
    assert out.splitlines()[0] == "[neuron] ctx=backend"
    for gone in ("→", "turn=86", "links:", "nodes:", "vector fallback", "no relevant context", "cache:", "(↑)"):
        assert gone not in out, gone
    for kept in ("#a5f74d04", "#f69a1bf9", "<recalled-memory", "</recalled-memory>"):
        assert kept in out, kept
    assert len(out) < len(LIVE_RECALL) * 0.8
    # a cache of several entries goes whole; a cache-only line goes with it
    two = srv._trim_for_hook("cache: a b(↑) | c(·) | facts: [fix] x (y) #0a1b2c3d\ncache: d(↑)")
    assert two == "facts: [fix] x (y) #0a1b2c3d", two


# --- use (ADR-015 D8, 2026-11-16): the reply is the evidence ----------------

def _recalled(text):
    return {"type": "attachment", "attachment": {"type": "hook_additional_context", "content": [text]}}


def test_the_stop_hook_reports_the_recalled_facts_the_turn_used(tmp_path, monkeypatch):
    """A fact is used when the turn reuses two of its distinctive words that the
    user's message did not hold. Not the profile, not a memory tool restating
    it, not a fact shown for an earlier message."""
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda msg: sent.append(msg) or "")
    old = _recalled("facts: [fix] the deploy_hooks.py copy runs under claude_pzs8 (installer) #cccccccc")
    recall = _recalled("profile: [habit] always run tools/gate.py before a push_release #dddddddd | "
                       "facts: [fix] the installer writes deploy_hooks.py under claude_pzs8 (installer) #aaaaaaaa"
                       " | [idea] unrelated something_else_entirely and another_thing (x) #bbbbbbbb")
    restate = _tool("mcp__gray-matter__store_turn", facts=[{"text": "something_else_entirely another_thing"}])
    _stop(tmp_path, USER, old, _assistant({"type": "text", "text": "nothing"}),
          USER, recall, _assistant(_tool("Read", file_path="deploy_hooks.py")), RESULT,
          _assistant({"type": "text", "text": "claude_pzs8 is the MSIX id; tools/gate.py push_release"}),
          _assistant(restate))
    assert sent == [{"action": "call", "server": "neuron", "tool": "confirm", "session": "",
                     "args": {"facts": ["aaaaaaaa"], "shown": ["aaaaaaaa", "bbbbbbbb"],
                              "reply": '{"file_path": "deploy_hooks.py"}' + chr(10)
                                       + "claude_pzs8 is the MSIX id; tools/gate.py push_release"}}]
    sent.clear()
    _stop(tmp_path, USER, recall, _assistant({"type": "text", "text": "deploy_hooks.py claude_pzs8"}),
          stop_hook_active=True)
    assert sent == [], "the Stop after our own reminder must not count the turn twice"


def test_a_compaction_inside_the_turn_keeps_its_recall(tmp_path, monkeypatch):
    """The compaction summary is a user entry written mid-turn: it is not the
    user's message, so the facts recalled for that message still count."""
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda msg: sent.append(msg) or "")
    recall = _recalled("facts: [fix] the installer writes deploy_hooks.py under claude_pzs8 (installer) #aaaaaaaa")
    summary = {"type": "user", "isCompactSummary": True, "isVisibleInTranscriptOnly": True,
               "message": {"role": "user", "content": "This session is being continued..."}}
    _stop(tmp_path, USER, recall, _assistant(_tool("Read", file_path="deploy_hooks.py")), RESULT,
          summary, _assistant({"type": "text", "text": "claude_pzs8 is the MSIX id"}))
    confirms = [m for m in sent if m.get("tool") == "confirm"]
    assert confirms and confirms[0]["args"]["shown"] == ["aaaaaaaa"], sent


def test_a_fact_shown_as_a_gist_is_judged_on_its_full_text(tmp_path, monkeypatch):
    """A gist holds too few distinctive words to match (0 of 14 on the real
    sessions): the hook asks Neuron for the text it stands for."""
    sent = []

    def ipc(msg):
        sent.append(msg)
        return ("[fix] the installer writes deploy_hooks.py under claude_pzs8 #aaaaaaaa"
                if msg["tool"] == "pre_turn" else "")
    monkeypatch.setattr(mh, "_ipc", ipc)
    gist = _recalled("facts: [fix] fix: hook copy path + (installer) #aaaaaaaa")
    _stop(tmp_path, USER, gist, _assistant({"type": "text", "text": "deploy_hooks.py sits under claude_pzs8"}))
    assert [m["tool"] for m in sent] == ["pre_turn", "confirm"]
    assert sent[0]["args"] == {"topic": "#aaaaaaaa"}
    assert sent[1]["args"] == {"facts": ["aaaaaaaa"], "shown": ["aaaaaaaa"],
                               "reply": "deploy_hooks.py sits under claude_pzs8"}


def test_every_recalled_kind_is_counted_outdated_ones_too():
    """Until 2026-12-15 a measure, a limit, a surprise and an outdated progress were never counted as shown."""
    kinds = ["idea", "decision", "fix", "fact", "progress", "progress · outdated", "procedure",
             "measure", "measure · outdated", "limit", "surprise"]
    line = " | ".join(f"[{k}] deploy_{n}.py under claude_{n} (installer) #{n:08x} (3/11)" for n, k in enumerate(kinds))
    shown, used = mh.used_facts([USER, _recalled(f"facts: {line}\n</recalled-memory>"), _say("deploy_7.py is in claude_7")])
    assert shown == [f"{n:08x}" for n in range(len(kinds))] and used == ["00000007"]


def test_an_id_cited_in_a_fact_is_not_the_fact_shown():
    recall = _recalled("facts: [progress] the handoff_note.md cites #22222222, then claude_pzs8 (handoff) #33333333 (27/11/2026)"
                       " | [fix] b_file.py (x) #44444444 ↳#55555555: wrong")
    assert mh.used_facts([USER, recall, _say("see handoff_note.md and claude_pzs8")]) == (["33333333", "44444444"], ["33333333"])


def test_a_fact_opened_by_its_id_counts_as_used(tmp_path, monkeypatch):
    """The model asked for the whole text: shown now, or in an earlier message."""
    opened = _tool("mcp__gray-matter__pre_turn", topic="#aaaaaaaa, #cccccccc")
    asked = _tool("mcp__gray-matter__pre_turn", topic="why did we drop #bbbbbbbb?")
    recall = _recalled("facts: [fix] hook copy path + (installer) #aaaaaaaa | [idea] another one (x) #bbbbbbbb")
    assert mh.used_facts([USER, recall, _assistant(opened), RESULT, _assistant(asked)]) == (
        ["aaaaaaaa", "bbbbbbbb"], ["aaaaaaaa", "cccccccc"])
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda msg: sent.append(msg) or "")
    _stop(tmp_path, USER, _assistant(opened), RESULT, _say("done"))
    assert [m["args"]["facts"] for m in sent if m.get("tool") == "confirm"] == [["aaaaaaaa", "cccccccc"]], sent


def test_the_chosen_context_is_the_latest_switch_in_the_transcript(tmp_path):
    """Claude Code: the hook payload has no context, the transcript has the
    switch_context call; the latest that happened wins (a refused one does not
    count, 2026-12-03), and the host's own `context` first."""
    from gray_matter import memhook as M
    t = tmp_path / "t.jsonl"
    use = lambda ctx: json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": f"tu_{ctx}", "name": "mcp__gray-matter__switch_context",
         "input": {"context": ctx}}]}})
    res = lambda ctx, text: json.dumps({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": f"tu_{ctx}", "content": [{"type": "text", "text": text}]}]}})
    t.write_text("\n".join([use("mocoder"), res("mocoder", "Switched to context: mocoder"),
                            use("arbor"), res("arbor", "Switched to context: arbor"),
                            use("ai"), res("ai", "context 'ai' does not exist: not switched")]) + "\n",
                 encoding="utf-8")
    assert M.chosen_context({"transcript_path": str(t)}) == "arbor"
    assert M.chosen_context({"transcript_path": str(t), "context": "qwen"}) == "qwen"
    assert M.chosen_context({"transcript_path": str(tmp_path / "none.jsonl")}) == ""
    assert M._scope({"transcript_path": str(t), "cwd": ""}) == {"_scope": "arbor"}


# --- PreToolUse (03/12): the lessons before a commit or a push --------------

LESSONS = ("facts: [procedure] When about to push: run python tools/gate.py (push) #fe478fe4 (23/11) | "
           "[decision] Teaser v3 structure for the logo video (video) #11111111 | "
           "[fix] before a push, check the last CI run of every workflow (gate) #c936e7fe")


def _push(tmp_path, *entries, cmd="git push origin main"):
    t = tmp_path / "t.jsonl"
    t.write_text("\n".join(json.dumps(e) for e in (USER, *entries)), encoding="utf-8", newline="\n")
    return mh.action({"transcript_path": str(t), "tool_input": {"command": cmd}}, "push")


def test_the_first_push_of_a_session_is_refused_once_with_its_lessons(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(mh, "_ipc", lambda msg: asked.append(msg) or LESSONS)
    out = _push(tmp_path)
    assert out.startswith("[memory] before git push") and "#fe478fe4" in out and "#c936e7fe" in out
    assert "#11111111" not in out, "a fact that does not name the action is noise"
    assert asked[0]["args"]["topic"] == "git push"
    refused = {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "p1", "is_error": True, "content": out}]}}
    assert _push(tmp_path, refused) == "", "the same command again must go through"


def test_no_lesson_no_refusal_and_other_commands_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "_ipc", lambda msg: "facts: [decision] Teaser v3 (video) #11111111")
    assert _push(tmp_path) == ""
    monkeypatch.setattr(mh, "_ipc", lambda msg: LESSONS)
    assert _push(tmp_path, cmd="git status && ls") == "", "the `if` filter is best-effort"
    assert mh.action({"transcript_path": str(tmp_path / "none.jsonl"),
                      "tool_input": {"command": "git push"}}, "push") == "", "no transcript, no refusal"


def test_the_action_output_is_a_pretooluse_deny(monkeypatch):
    import io
    import sys
    monkeypatch.setattr(mh, "action", lambda p, what: f"ricorda {what}")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{}')))
    buf = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(buf, encoding="utf-8"))
    mh.main(["memhook", "action", "push"])
    sys.stdout.flush()
    assert json.loads(buf.getvalue().decode("utf-8")) == {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "ricorda push"}}


def test_previous_exchange_is_the_last_finished_turn():
    say = lambda t: {"type": "user", "message": {"content": t}}  # noqa: E731
    entries = [say("primo"), _assistant({"type": "text", "text": "uno"}),
               say("<system-reminder>x</system-reminder> secondo"), _assistant(_tool("Edit")), RESULT,
               _assistant({"type": "text", "text": "due"}), say("<task-notification>n</task-notification>"),
               say("sì, vai")]
    assert mh.previous_exchange(entries, "sì, vai") == "secondo\n\ndue"
    assert mh.previous_exchange(entries[:-1], "sì, vai") == "secondo\n\ndue"
    assert mh.previous_exchange([], "x") == ""


def test_a_long_reply_keeps_its_head_and_its_tail():
    """09/12: the first 8000 chars of a long turn missed the answer at its end."""
    entries = [{"type": "user", "message": {"role": "user", "content": "fai il punto"}},
               {"type": "assistant", "message": {"content": [{"type": "text", "text": "HEAD " + "x" * 30000}]}},
               {"type": "assistant", "message": {"content": [{"type": "text", "text": "y" * 30000 + " FINAL ANSWER"}]}}]
    out = mh.reply_text(entries)
    assert out.startswith("HEAD") and out.endswith("FINAL ANSWER") and len(out) <= 16000 + 3
    short = mh.reply_text(entries[:1] + [{"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}}])
    assert short == "ok"


# --- block mode (trial 11/12): the facts ride in the answer ------------------

def _say(text):
    return _assistant({"type": "text", "text": text})


def test_block_mode_stores_the_answers_block_and_lets_the_turn_end(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or (
        "facts: 1 saved — #abcd1234 fix" if m.get("tool") == "store_turn" else ""))
    fact = '{"kind": "fix", "text": "x", "concepts": ["test"], "situation": "y"}'
    work = (USER, _assistant(_tool("Edit", file_path="x.py")), RESULT)
    assert _stop(tmp_path, *work, _say(f"fatto\n<memory>[{fact}]</memory>")) == ""
    stored = [m for m in sent if m.get("tool") == "store_turn"]
    assert len(stored) == 1 and stored[0]["args"]["facts"][0]["kind"] == "fix"
    assert stored[0]["pin"] is False, "no context known: the daemon picks it"
    sent.clear()
    _stop(tmp_path, *work, _say(f"<memory>[{fact}]</memory>"), context="arbor")
    assert [(m["args"]["_scope"], m["pin"]) for m in sent if m.get("tool") == "store_turn"] == [("arbor", True)]
    sent.clear()
    assert _stop(tmp_path, *work, _say("fatto <memory>[]</memory>")) == "", "[] = nothing to keep"
    assert not [m for m in sent if m.get("tool") == "store_turn"], "an empty block stores nothing"


def test_block_mode_reminds_on_a_missing_or_broken_block_once(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    monkeypatch.setattr(mh, "_ipc", lambda m: "facts: 1 saved — #abcd1234 fix")
    work = (USER, _assistant(_tool("Edit", file_path="x.py")), RESULT)
    assert _stop(tmp_path, *work, _say("fatto")) == mh.REMIND_BLOCK
    assert "not JSON" in _stop(tmp_path, *work, _say("<memory>[{kind: fix}]</memory>"))
    # the block written after our reminder is stored, and the turn never blocks twice
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "facts: 1 saved — #abcd1234 fix")
    assert _stop(tmp_path, *work, _say("fatto"), _say('<memory>[{"kind": "fact", "text": "x"}]</memory>'),
                 stop_hook_active=True) == ""
    assert [m for m in sent if m.get("tool") == "store_turn"]
    # store_turn as a tool still counts: the block is an addition, not a replacement
    fact = _tool("mcp__gray-matter__store_turn", facts=[{"kind": "fix", "text": "x", "concepts": ["t"]}])
    assert _stop(tmp_path, *work, _assistant(fact), SAVED) == ""


def test_block_mode_off_or_without_a_transcript_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "block_mode", lambda: False)
    work = (USER, _assistant(_tool("Edit", file_path="x.py")), RESULT, _say("<memory>[]</memory>"))
    assert _stop(tmp_path, *work) == mh.REMIND
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    monkeypatch.setattr(mh, "_ipc", lambda m: "ricordo")
    assert mh.recall({"prompt": "come funziona il gateway?", "transcript_path": "t"}).endswith(mh.HEAD)
    assert mh.recall({"prompt": "come funziona il gateway?"}) == "ricordo", "OpenCode/Kimi: no transcript, no ask"
    assert mh.recall({"prompt": "ok", "transcript_path": "t"}) == "", "an ack gets no ask"


def test_block_mode_a_short_answer_without_a_block_is_a_forgotten_save(tmp_path, monkeypatch):
    """Trial 11/12: 'remember I want short answers' got a 105-char reply, no block,
    and the length rule let it through: a habit lost."""
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    monkeypatch.setattr(mh, "_ipc", lambda m: "")
    habit = {"type": "user", "message": {"content": "ricordati che preferisco risposte brevi"}}
    assert _stop(tmp_path, habit, _say("Va bene, da ora.")) == mh.REMIND_BLOCK
    assert _stop(tmp_path, habit, _say("Va bene. <memory>[]</memory>")) == ""
    ack = {"type": "user", "message": {"content": "ok"}}
    assert _stop(tmp_path, ack, _say("Bene.")) == "", "an ack got no ask, so no reminder"


def test_block_mode_a_prose_mention_of_the_tag_is_not_the_block(tmp_path, monkeypatch):
    """Live 11/12: 'do you see a `<memory>` block?' before the real block made the
    parser start at the mention and reject the block as not JSON."""
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    monkeypatch.setattr(mh, "_ipc", lambda m: "facts: 1 saved — #abcd1234 fix")
    text = 'Vedi un blocco `<memory>`?\n<!-- <memory>[{"kind": "fix", "text": "x"}]</memory> -->'
    assert _stop(tmp_path, USER, _say(text)) == ""


def test_block_mode_an_empty_block_gives_its_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "")
    for empty in ("[]", "[] none", "[] ack", "[] dup #abcd1234", " [] dup abcd1234 "):
        assert _stop(tmp_path, USER, _say(f"ok <!-- <memory>{empty}</memory> -->")) == "", empty
    assert not [m for m in sent if m.get("tool") == "store_turn"]
    assert "not JSON" in _stop(tmp_path, USER, _say("<memory>[] perche' si</memory>"))


def test_block_mode_a_down_daemon_spools_and_the_next_save_flushes(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    spool = tmp_path / "spool.jsonl"
    monkeypatch.setattr(mh, "spool_path", lambda: spool)
    fact = '<memory>[{"kind": "fix", "text": "x", "concepts": ["a"]}]</memory>'
    monkeypatch.setattr(mh, "_ipc", lambda m: "")                       # daemon down
    assert _stop(tmp_path, USER, _say(fact), context="arbor") == "", "kept on disk, no reminder"
    assert json.loads(spool.read_text(encoding="utf-8"))["args"]["_scope"] == "arbor"
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "facts: 1 saved — #abcd1234 fix")
    assert _stop(tmp_path, USER, _say(fact)) == ""
    assert [m["args"].get("_scope") for m in sent if m.get("tool") == "store_turn"] == [None, "arbor"]
    assert not spool.exists(), "flushed"
    monkeypatch.setattr(mh, "spool_path", lambda: None)
    monkeypatch.setattr(mh, "_ipc", lambda m: "")
    assert "no answer" in _stop(tmp_path, USER, _say(fact)), "no spool: the model is told"


def test_block_mode_a_reason_written_as_an_empty_fact_is_a_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "facts: 1 saved — #abcd1234 fix")
    empty = '<memory>[{"kind": "none", "text": "", "concepts": [], "situation": ""}]</memory>'
    assert _stop(tmp_path, USER, _say(empty)) == ""
    known = '[memory]: <[{"kind": "ack", "text": "already recalled: the baseline", "concepts": ["a"]}]>'
    assert _stop(tmp_path, USER, _say(f"ok\n\n{known}")) == ""
    assert not [m for m in sent if m.get("tool") == "store_turn"]


def test_block_mode_a_reference_definition_line_is_the_block(tmp_path, monkeypatch):
    """11/12: the desktop app showed the HTML comment; a CommonMark link reference
    definition is never rendered."""
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "facts: 1 saved — #abcd1234 fix")
    line = '[memory]: <[{"kind": "fix", "text": "x -> y", "concepts": ["a"]}]>'
    assert _stop(tmp_path, USER, _say(f"Fatto, vedi `[memory]:` sotto.\n\n{line}")) == ""
    assert [m["args"]["facts"][0]["text"] for m in sent if m.get("tool") == "store_turn"] == ["x -> y"]
    assert _stop(tmp_path, USER, _say("ok\n\n[memory]: <[] dup #abcd1234>")) == ""
    assert "not JSON" in _stop(tmp_path, USER, _say("ok\n\n[memory]: <[{kind}]>"))


def test_block_mode_escaped_angle_brackets_are_read_back(tmp_path, monkeypatch):
    """A literal > in the text broke the hidden line live (11/12): escaped forms parse."""
    monkeypatch.setattr(mh, "block_mode", lambda: True)
    sent = []
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "facts: 1 saved — #abcd1234 fix")
    for line in (r'[memory]: <[{"kind": "fix", "text": "a \<b\> c", "concepts": ["x"]}]>',
                 r'[memory]: <[{"kind": "fix", "text": "a <b> c", "concepts": ["x"]}]>'):
        assert _stop(tmp_path, USER, _say(f"ok\n\n{line}")) == "", line
    assert [m["args"]["facts"][0]["text"] for m in sent if m.get("tool") == "store_turn"] == ["a <b> c"] * 2


# --- SELF (11/12): the model read from the transcript; its episodes before a commit

def test_the_session_model_is_the_latest_real_answer_and_self_note_off_stops_it():
    a = lambda m, *b: {"type": "assistant", "message": {"model": m, "content": list(b)}}
    assert mh.session_model([USER]) == ("", False), "no answer yet: the daemon keeps the last model"
    assert mh.session_model([USER, a("claude-opus-5-5"), a("<synthetic>")]) == ("claude-opus-5-5", False)
    off = {"type": "tool_use", "name": "mcp__gray-matter__self_note", "input": {"off": True}}
    assert mh.session_model([USER, a("claude-opus-5-5", off)]) == ("claude-opus-5-5", True)


def test_an_episode_that_names_the_action_comes_before_a_commit(tmp_path, monkeypatch):
    ep = ("[episode] chained commands before a git commit → the failed script did not stop "
          "the commit → right: stop at the first error #5e1f0001")
    monkeypatch.setattr(mh, "_ipc", lambda msg: "<recalled-memory>\n" + ep + "\n</recalled-memory>")
    t = tmp_path / "t.jsonl"
    t.write_text(json.dumps(USER), encoding="utf-8", newline="\n")
    out = mh.action({"transcript_path": str(t), "tool_input": {"command": "git commit -m x"}}, "commit")
    assert "#5e1f0001" in out
