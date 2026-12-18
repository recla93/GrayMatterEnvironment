"""ADR-014: the daemon builds in one request what the memory hook injects."""
import asyncio
import json
from types import SimpleNamespace

import pytest


def _forgotten(topic: str, concept: str) -> str:
    """Neuron's forgotten(facts=True): one dormant fact near the topic."""
    return (f"Dormant facts near '{topic}':\n"
            f"  [idea] eventi in stile aspect per gli stimoli ({concept}) #0a1b2c3d")


@pytest.fixture
def srv(monkeypatch):
    import gray_matter.server as S
    alive = SimpleNamespace(is_alive=lambda: True, collaborative=True)
    monkeypatch.setattr(S._registry, "get_server", lambda name: alive)
    monkeypatch.setattr(S, "FLASH_MIN_GAP", 0)
    monkeypatch.setattr(S, "PROACTIVE_BUDGET", 800)
    monkeypatch.setattr(S, "_last_topic", "")
    S._HOOK_SEEN.clear()
    getattr(S, "_HOOK_PROFILED", set()).clear()
    calls = []

    async def fake_call(server, tool, args):
        calls.append(tool)
        if tool == "extract":
            return json.dumps({"topic": args["text"][:20], "keywords": ["flash", "hook"]})
        if tool == "pre_turn":
            return "[neuron] CTX"
        if tool == "forgotten":
            assert args.get("facts") is True, "a flash is a fact (ADR-016 D2)"
            return S._forgotten_reply or _forgotten(args["near"], "around")
        if tool == "knowledge_neighbors":
            return json.dumps({"node": None, "neighbors": []})
        if tool == "knowledge_query":
            return S._kq_reply
        raise AssertionError(f"unexpected {server}.{tool}")
    monkeypatch.setattr(S, "_call_server_async", fake_call)
    S._calls = calls
    S._forgotten_reply = ""
    S._kq_reply = ("Top 1 results:\n  [1] D:\\repo\\docs\\INSTALL.md :: Install > Long paths (3/7)"
                   "  (cos 0.61)\n")
    return S


@pytest.fixture
def going(srv, monkeypatch):
    """A session already under way: its messages have a previous exchange, so none is the opening one."""
    real = srv._hook_recall
    monkeypatch.setattr(srv, "_hook_recall", lambda *a, **k: real(*a, **{"around": "an earlier exchange", **k}))


def test_the_flash_is_a_fact_once_per_session(srv):
    flashed: set = set()
    first, concept = asyncio.run(srv._maybe_flash("primo argomento", flashed))
    again, _ = asyncio.run(srv._maybe_flash("secondo argomento", flashed))
    assert first == "⚡ Flash: [idea] eventi in stile aspect per gli stimoli (around) #0a1b2c3d", first
    assert concept == "around"
    assert again == "", "the same fact does not come back just because the topic changed"


def test_no_dormant_fact_no_flash(srv):
    """ADR-016 D2: nothing near the topic means no flash. It used to fall back
    to the oldest node: "che tempo fara' domani a Milano?" got `clipboard`."""
    srv._forgotten_reply = "No dormant fact near 'che tempo fara domani a Milano?'."
    out, concept = asyncio.run(srv._maybe_flash("che tempo fara domani a Milano?", set()))
    assert (out, concept) == ("", "")


@pytest.mark.usefixtures("going")
def test_one_request_brings_context_and_flash(srv):
    out = asyncio.run(srv._hook_recall("parliamo ancora del flash di GM", "s1"))
    assert out.startswith("[neuron] CTX")
    assert "⚡ Flash: [idea]" in out and "around" in out
    # The KB pointer is by vector: the search by name pointed at whole folders.
    assert "knowledge_query" in srv._calls and "knowledge_neighbors" not in srv._calls
    assert '📚 KB: "INSTALL.md :: Long paths" (cos 0.61)' in out, out


def test_recall_searches_the_message_not_the_extracted_words(srv, monkeypatch):
    """extract let greetings and verbs through (`ciao`, `visto`), and pre_turn
    searches each keyword as a key of its own: each one stole a place in the
    context. The whole message is one key, with the meaning inside."""
    seen = {}
    fake = srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            seen.update(args)
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    msg = "Ciao! Ho visto che ieri hai pushato. Come va la suite?"
    asyncio.run(srv._hook_recall(msg, "s1"))
    assert seen["topic"] == msg and not seen.get("keywords"), seen
    assert "extract" not in srv._calls


@pytest.mark.usefixtures("going")
def test_each_session_has_its_own_cooldown(srv):
    a1 = asyncio.run(srv._hook_recall("primo messaggio abbastanza lungo", "s1"))
    a2 = asyncio.run(srv._hook_recall("secondo messaggio su altro tema", "s1"))
    b1 = asyncio.run(srv._hook_recall("terzo messaggio in un'altra sessione", "s2"))
    assert "⚡" in a1 and "⚡" not in a2 and "⚡" in b1


def test_a_gateway_pre_turn_carries_the_flash_too(srv, monkeypatch):
    """Phase 4: clients without the hook get the flash on pre_turn, without pulse."""
    from gray_matter.registry import ServerEntry
    neuron = ServerEntry(name="neuron", tool_names=["pre_turn"], socket_path="", pid=0)
    monkeypatch.setattr(srv._registry, "find_server_by_tool",
                        lambda tool: neuron if tool == "pre_turn" else None)
    monkeypatch.setattr(srv, "_flashed", set())
    out = asyncio.run(srv.call_tool("pre_turn", {"topic": "flash", "keywords": ["flash"]}))
    assert out[0].text.startswith("[neuron] CTX")
    assert "⚡ Flash: [idea]" in out[0].text


def test_a_weak_kb_match_gives_no_pointer(srv):
    srv._kq_reply = "Top 1 results:\n  [1] D:\\repo\\A.md :: Titolo (1/2)  (cos 0.46)\n"
    out = asyncio.run(srv._hook_recall("dove salva le credenziali Turso per il cloud?", "s1"))
    assert "📚" not in out, "below the threshold the vector hit was wrong: better nothing"


@pytest.mark.usefixtures("going")
def test_the_pointer_skips_documents_of_the_current_project(srv):
    """A document inside the client's working directory is already on disk:
    the pointer takes the first hit outside it, with the same threshold
    (2026-11-23: in this repo the pointer was followed 0 times in 17)."""
    srv._kq_reply = ("Top 3 results:\n"
                     "  [1] D:\\repo\\docs\\INSTALL.md :: Install > Long paths (3/7)  (cos 0.71)\n"
                     "  [2] X:\\ARBOR\\PIANO.md :: Piano > Hardware (2/5) [2026-11-22]  (cos 0.62)\n"
                     "  [3] X:\\ARBOR\\NOTTE_LORA.md :: Notte (1/4)  (cos 0.50)\n")
    out = asyncio.run(srv._hook_recall("come si installa con i path lunghi?", "s1", cwd="D:\\repo"))
    assert '📚 KB: "PIANO.md :: Hardware [2026-11-22]" (cos 0.62)' in out, out
    srv._HOOK_SEEN.clear()
    out = asyncio.run(srv._hook_recall("come si installa con i path lunghi?", "s2", cwd="D:\\repository"))
    assert "INSTALL.md" in out, "D:\\repository does not contain D:\\repo: a prefix is not a parent"
    srv._HOOK_SEEN.clear()
    srv._kq_reply = "Top 1 results:\n  [1] D:\\repo\\docs\\INSTALL.md :: Install (3/7)  (cos 0.71)\n"
    out = asyncio.run(srv._hook_recall("come si installa con i path lunghi?", "s3", cwd="D:\\repo"))
    assert "📚" not in out, "only the current project's documents: no pointer"
    srv._HOOK_SEEN.clear()
    out = asyncio.run(srv._hook_recall("come si installa con i path lunghi?", "s4"))
    assert "INSTALL.md" in out, "no cwd (other clients): the first hit, as before"


@pytest.mark.usefixtures("going")
def test_the_same_kb_section_is_pointed_at_once_per_session(srv):
    a = asyncio.run(srv._hook_recall("come si installa con i path lunghi?", "s1"))
    b = asyncio.run(srv._hook_recall("e ancora sui path lunghi di Windows?", "s1"))
    assert "📚" in a and "📚" not in b


def test_the_vector_pointer_mints_no_bridge(srv, monkeypatch):
    from gray_matter import bridges
    minted = []
    monkeypatch.setattr(bridges, "add_bridge", lambda *a, **k: minted.append(a) or True)
    asyncio.run(srv._hook_recall("come si installa con i path lunghi?", "s1"))
    assert minted == [], "a pointer is a suggestion, a bridge is a claim"


def test_a_long_memory_context_does_not_cut_the_flash(srv, monkeypatch):
    """Live on 2026-11-08 three long facts filled the hook budget and the flash,
    last, arrived as `[fact] mocoder architecture in docs/ARCHITETTURA.…`."""
    from gray_matter import memhook
    fake = srv._call_server_async

    async def long_ctx(server, tool, args):
        if tool == "pre_turn":
            return "[neuron] " + "x" * 5000
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", long_ctx)
    out = asyncio.run(srv._hook_recall("parliamo ancora del flash di GM", "s1", profile=False))
    assert len(out) <= memhook.BUDGET, len(out)
    assert out.endswith("⚡ Flash: [idea] eventi in stile aspect per gli stimoli (around) #0a1b2c3d"), out[-120:]
    assert "📚 KB:" in out
    assert memhook.fit(out) == out, "the hook's own cut must not touch it any more"


def test_the_daemon_warms_neurons_model_and_recall_vectors():
    """ADR-016 D6: `status` loaded the graph, not the model nor the vectors, and
    the first recall after a start waited 44 s. forgotten(facts) loads both and
    has no side effect."""
    import gray_matter.server as S
    tool, args = S._WARM_TOOL["neuron"]
    assert (tool, args.get("facts")) == ("forgotten", True)


def _profile_spy(srv, monkeypatch):
    sent, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            sent.append(bool(args.get("profile")))
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    return sent


def test_the_hook_asks_for_the_profile_once_per_session(srv, monkeypatch):
    """ADR-015 D7.1: user/habit facts on a session's first message only."""
    sent = _profile_spy(srv, monkeypatch)
    for msg, session in (("first message long enough", "s1"), ("second message, same session", "s1"),
                         ("first message of another session", "s2")):
        asyncio.run(srv._hook_recall(msg, session))
    assert sent == [True, False, True], sent


def test_a_gateway_asks_for_the_profile_on_its_first_pre_turn_only(srv, monkeypatch):
    """A stdio gateway lives as long as its client's session: clients without
    the hook get the profile on their first pre_turn."""
    from gray_matter.registry import ServerEntry
    neuron = ServerEntry(name="neuron", tool_names=["pre_turn"], socket_path="", pid=0)
    monkeypatch.setattr(srv._registry, "find_server_by_tool",
                        lambda tool: neuron if tool == "pre_turn" else None)
    monkeypatch.setattr(srv, "_PROFILE_SENT", False)
    sent = _profile_spy(srv, monkeypatch)
    args = {"topic": "flash"}
    for _ in range(2):
        asyncio.run(srv.call_tool("pre_turn", args))
    assert sent == [True, False], sent
    assert "profile" not in args, "the caller's arguments are not mutated"


def _ctx_spy(srv, monkeypatch, replies):
    excluded, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            excluded.append(list(args.get("exclude") or []))
            return replies.pop(0)
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    return excluded


def test_the_hook_does_not_bring_back_a_fact_of_this_session(srv, monkeypatch):
    """ADR-015 D7: the ids a pre_turn showed travel as `exclude` on the next one."""
    excluded = _ctx_spy(srv, monkeypatch, ["facts: [habit] no push (push) #0a1b2c3d", "", ""])
    for msg, session in (("first message long enough", "s1"), ("second message, same session", "s1"),
                         ("first message of another session", "s2")):
        asyncio.run(srv._hook_recall(msg, session))
    assert excluded[1] == ["0a1b2c3d"] and "0a1b2c3d" not in excluded[2], excluded


def test_a_gateway_does_not_bring_back_a_fact_of_its_session(srv, monkeypatch):
    from gray_matter.registry import ServerEntry
    neuron = ServerEntry(name="neuron", tool_names=["pre_turn"], socket_path="", pid=0)
    monkeypatch.setattr(srv._registry, "find_server_by_tool",
                        lambda tool: neuron if tool == "pre_turn" else None)
    monkeypatch.setattr(srv, "_flashed", set())
    excluded = _ctx_spy(srv, monkeypatch, ["facts: [fix] a fix (wal) #00ff00ff", ""])
    for _ in range(2):
        asyncio.run(srv.call_tool("pre_turn", {"topic": "flash"}))
    assert excluded[0] == [] and "00ff00ff" in excluded[1], excluded   # the flash's id joins too



def test_the_hook_decides_profile_and_exclusions(srv, monkeypatch):
    """The hook reads them from the transcript; the daemon follows it, even for
    a session it has never seen (it restarted) or one it saw (a recall the hook
    gave up on, cold, 2026-11-08)."""
    seen, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            seen.append((args.get("profile"), list(args.get("exclude") or [])))
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    asyncio.run(srv._hook_recall("first message long enough", "s1", profile=False, exclude=["0a1b2c3d"]))
    asyncio.run(srv._hook_recall("second message long enough", "s1", profile=True))
    assert seen[0] == (False, ["0a1b2c3d"]) and seen[1][0] is True, seen


def test_the_hook_reads_what_it_injected_from_the_transcript(tmp_path):
    from gray_matter import memhook as mh
    ctx = "[neuron] ...\\nprofile: [habit] no push #0a1b2c3d | facts: [fix] wal (wal) #00ff00ff"
    lines = [{"type": "attachment", "attachment": {"type": "hook_additional_context",
                                                   "content": [ctx]}},
             {"type": "user", "message": {"role": "user", "content": "profile: [habit] typed #11111111"}}]
    t = tmp_path / "t.jsonl"
    t.write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n", encoding="utf-8")
    assert mh.session_memory(str(t)) == (True, ["00ff00ff", "0a1b2c3d"])
    assert mh.session_memory(str(tmp_path / "missing.jsonl")) == (False, [])


def _call(i, tool, result, **entry):
    return [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": i, "name": tool, "input": {}}]}, **entry},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": i,
                                                      "content": [{"type": "text", "text": result}]}]}, **entry}]


def test_a_fact_the_model_saved_or_read_is_already_in_its_context():
    from gray_matter import memhook as mh
    saved = "Turn 9 saved.\nfacts: 2 saved — #aaaaaaaa decision supersedes #bbbbbbbb, #cccccccc idea, comes_from #dddddddd\nsaved in 'x'"
    store = _call("t1", "mcp__gray-matter__store_turn", saved)
    read = _call("t2", "mcp__gray-matter__pre_turn", "facts: [fix] as #99999999 says, wal (wal) #eeeeeeee | [fact] x (y) #ffffffff (27/11)")
    assert mh.in_context(store + read) == (["aaaaaaaa", "cccccccc", "eeeeeeee", "ffffffff"], [])
    assert mh.in_context(_call("t3", "Bash", saved)) == ([], []), "a command that prints the same text saved nothing"
    assert mh.in_context(_call("t4", "mcp__gray-matter__store_turn", saved, isSidechain=True)) == ([], []), "a subagent's context"
    summary = [{"type": "user", "isCompactSummary": True, "message": {"content": "summary"}}]
    assert mh.in_context(store + summary + read) == (["eeeeeeee", "ffffffff"], []), "gone with the compaction: it may come back"


def test_a_fact_far_back_in_the_context_may_come_back():
    """2026-12-16: the window is in the tokens the host records, for what the hook showed too."""
    from gray_matter import memhook as mh

    def size(n):
        return {"type": "assistant", "message": {"content": [], "usage": {
            "input_tokens": 1, "cache_read_input_tokens": n - 2, "cache_creation_input_tokens": 1}}}
    hook = {"type": "attachment", "attachment": {"type": "hook_additional_context", "content": ["facts: [fix] w (w) #bbbbbbbb"]}}
    both = ["aaaaaaaa", "bbbbbbbb"]
    start = [size(50_000), hook] + _call("t1", "mcp__gray-matter__store_turn", "facts: 1 saved — #aaaaaaaa fix")
    assert mh.in_context(start + [size(349_999)]) == (both, [])
    assert mh.in_context(start + [size(350_000)]) == ([], both), "300,000 tokens later both may come back, short"
    assert mh.in_context(start + [size(200_000), hook, size(400_000)]) == (["bbbbbbbb"], ["aaaaaaaa"]), "shown again: near again"
    assert mh.in_context(start + [{**size(900_000), "isSidechain": True}]) == (both, []), "a subagent's size"
    assert mh.in_context(start[1:]) == (both, []), "no token count: nothing is far"


def test_the_recall_hook_sends_the_facts_in_context_as_excluded(tmp_path, monkeypatch):
    from gray_matter import memhook as mh
    t, sent = tmp_path / "t.jsonl", []
    t.write_text("\n".join(json.dumps(x) for x in _call("t1", "mcp__gray-matter__store_turn", "facts: 1 saved — #aaaaaaaa fix")), encoding="utf-8")
    monkeypatch.setattr(mh, "_ipc", lambda m: sent.append(m) or "")
    mh.recall({"prompt": "how do we build the installer?", "session_id": "s", "transcript_path": str(t)})
    assert sent[0]["exclude"] == ["aaaaaaaa"] and sent[0]["brief"] == [] and sent[0]["profile"] is None, sent
    far = [{"type": "assistant", "message": {"content": [], "usage": {"input_tokens": 400_000}}}]
    t.write_text("\n".join(json.dumps(x) for x in [{**far[0], "message": {"content": [], "usage": {"input_tokens": 9}}}]
                           + _call("t1", "mcp__gray-matter__store_turn", "facts: 1 saved — #aaaaaaaa fix") + far), encoding="utf-8")
    mh.recall({"prompt": "how do we build the installer?", "session_id": "s", "transcript_path": str(t)})
    assert sent[1]["exclude"] == [] and sent[1]["brief"] == ["aaaaaaaa"], sent


def test_a_far_fact_travels_as_brief_to_neuron(srv, monkeypatch):
    seen, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        seen.append((tool, args))
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    asyncio.run(srv._hook_recall("a message long enough", "s-far", profile=False, exclude=["bbbbbbbb"], around="x", brief=["aaaaaaaa"]))
    args = next(a for t, a in seen if t == "pre_turn")
    assert args["_brief"] == ["aaaaaaaa"] and args["exclude"] == ["bbbbbbbb"], args


def test_the_transcript_decides_what_is_still_hidden(srv, monkeypatch):
    """The daemon's own memory of a session must not outlive a compaction the transcript shows."""
    excluded = _ctx_spy(srv, monkeypatch, ["", "", ""])
    for ids, profile in ((["aaaaaaaa"], False), ([], False), ([], None)):
        asyncio.run(srv._hook_recall("a message long enough", "s-compact", profile=profile, exclude=ids, around="x"))
    assert excluded == [["aaaaaaaa"], [], []], excluded


def test_a_message_of_a_few_plain_words_gets_no_guess(srv, monkeypatch):
    seen, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        seen.append((tool, args))
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    for msg, quiet in (("Sì, installa", True), ("Verifica reale fatta?", True), ("KeyError: 'embedding'", False),
                       ("apri server.py", False), ("cos'è #0a1b2c3d", False), ("ModuleNotFoundError", False),
                       ("come si installa adesso?", False)):
        seen.clear()
        asyncio.run(srv._hook_recall(msg, "s-short", profile=False, around="an earlier exchange"))
        assert next(a for t, a in seen if t == "pre_turn").get("_opening", False) is quiet, msg
        assert quiet is ({t for t, _a in seen} == {"pre_turn"}), (msg, seen)
    seen.clear()
    asyncio.run(srv._hook_recall("dove eravamo rimasti?", "s-first", profile=True, around="resumed"))
    assert seen[0][1]["profile"] is True, "a short first message still gets the state"


def test_a_fact_only_cited_is_not_excluded_from_the_session(tmp_path):
    """50 of 62 real sessions hid facts whose id a handoff merely cited (187 facts, 2026-12-15)."""
    from gray_matter import memhook as mh
    text = ("last: [progress] handoff cites #22222222, then IDEAS (handoff) #33333333 (27/11/2026) | "
            "profile: [habit] h #66666666\n</recalled-memory>")
    p = tmp_path / "t.jsonl"
    p.write_text(json.dumps({"attachment": {"type": "hook_additional_context", "content": [text]}}), encoding="utf-8")
    assert mh.session_memory(str(p)) == (True, ["33333333", "66666666"])


def test_pulse_reads_facts_like_pre_turn_and_mints_no_bridge(srv, monkeypatch):
    """ADR-016 D1/D4: pulse used get_context (names, zero facts) and minted a
    bridge from every flash that met a KB hit."""
    import gray_matter.bridges as br

    async def no_bridges(*_a):
        return []
    monkeypatch.setattr(srv, "_bridge_blocks", no_bridges)
    monkeypatch.setattr(br, "add_bridge", lambda *a, **k: pytest.fail("a flash minted a bridge"))
    monkeypatch.setattr(srv, "_flashed", set())
    out = asyncio.run(srv.call_tool("gray_matter_pulse", {"topic": "flash pulse unique topic"}))[0].text
    assert "pre_turn" in srv._calls and "get_context" not in srv._calls, srv._calls
    assert "knowledge_neighbors" not in srv._calls, srv._calls
    assert out.startswith("[neuron] CTX") and "⚡ Flash: [idea]" in out, out


def test_a_bridge_needs_a_neurag_node_with_that_exact_name(srv, monkeypatch):
    """ADR-016 D4: bridges were born pointing at the question's text."""
    import gray_matter.bridges as br
    made = []
    monkeypatch.setattr(br, "add_bridge", lambda n, r, why="": made.append((n, r)) or True)

    async def kb(server, tool, args):
        name = {"install guide": "Install Guide", "install": "Install Guide"}.get(args["query"].lower())
        return json.dumps({"node": {"name": name} if name else None, "neighbors": []})
    monkeypatch.setattr(srv, "_call_server_async", kb)
    bridge = lambda node: asyncio.run(srv.call_tool("gray_matter_bridge", {  # noqa: E731
        "neuron_concept": "venv", "neurag_node": node}))[0].text
    assert bridge("install guide") == "Bridge saved." and made == [("venv", "Install Guide")]
    assert "Did you mean 'Install Guide'" in bridge("install")
    assert "no NeuRAG node named 'come installo?'" in bridge("come installo?")
    assert len(made) == 1


def test_a_claude_code_gateway_leaves_the_profile_to_the_hook(srv, monkeypatch, tmp_path):
    """Seen live 2026-11-08: Claude Code got the profile from the hook AND from
    its gateway's first pre_turn."""
    from types import SimpleNamespace as NS
    from gray_matter.registry import ServerEntry
    neuron = ServerEntry(name="neuron", tool_names=["pre_turn"], socket_path="", pid=0)
    monkeypatch.setattr(srv._registry, "find_server_by_tool",
                        lambda tool: neuron if tool == "pre_turn" else None)
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text('{"hooks": "gm_memhook.py recall"}')
    monkeypatch.setenv("USERPROFILE", str(tmp_path)); monkeypatch.setenv("HOME", str(tmp_path))
    for client, expect in (("claude-code", False), ("cursor", True)):
        ctx = NS(session=NS(client_params=NS(clientInfo=NS(name=client))))
        monkeypatch.setattr(type(srv.app), "request_context", property(lambda self, c=ctx: c))
        monkeypatch.setattr(srv, "_PROFILE_SENT", False)
        sent = _profile_spy(srv, monkeypatch)
        asyncio.run(srv.call_tool("pre_turn", {"topic": "flash"}))
        assert sent == [expect], (client, sent)


def test_an_opening_message_brings_the_state_and_no_guess(srv, monkeypatch):
    """The user, 2026-12-15: with nothing said yet there is nothing to compare a message with. Flash,
    KB pointer, context vote and recalled facts wait for the second; a resumed session is not opening."""
    seen, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        seen.append((tool, args))
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)

    def ask(session, **kw):
        seen.clear()
        out = asyncio.run(srv._hook_recall("how do we build the installer?", session, **kw))
        pre = next(a for t, a in seen if t == "pre_turn")
        return out, pre.get("_opening", False), "ctx_vote" in pre, {t for t, _a in seen}
    out, opening, vote, tools = ask("s-open", profile=True)
    assert opening and not vote and tools == {"pre_turn"} and out == "[neuron] CTX", (out, tools)
    out, opening, vote, tools = ask("s-open", profile=False, around="how do we build the installer?")
    assert not opening and vote and "Flash" in out and "knowledge_query" in tools, (out, tools)
    assert not ask("s-resumed", profile=True, around="we were on the installer")[1]


def test_the_first_message_has_room_for_the_profile_too(srv, monkeypatch):
    """Live 2026-11-08: a 600-char profile and the 1200-char hook budget left
    out 2 of the 4 user/habit facts. The first message gets the profile's room
    on top; later ones the usual budget."""
    from gray_matter import memhook as mh
    long_ctx = "[neuron] ...\nprofile: " + "p" * 900 + " | facts: " + "f" * 900

    async def fake(server, tool, args):
        return long_ctx if tool == "pre_turn" else ""
    monkeypatch.setattr(srv, "_call_server_async", fake)
    first = asyncio.run(srv._hook_recall("first message long enough", "s1", profile=True))
    later = asyncio.run(srv._hook_recall("second message long enough", "s1", profile=False))
    assert mh.BUDGET < len(first) <= mh.BUDGET + mh.PROFILE_BUDGET, len(first)
    assert len(later) <= mh.BUDGET, len(later)
    assert len(mh.fit("x" * 9000, mh.BUDGET + mh.PROFILE_BUDGET)) == mh.BUDGET + mh.PROFILE_BUDGET


def test_only_the_gm_neurag_ipc_marks_a_call_as_the_users(monkeypatch):
    """The daemon sends `user` to the worker only for its authenticated
    `gm-neurag` action; a gateway's MCP call never carries it, whatever the
    arguments say."""
    import gray_matter.server as S
    sent = []

    class _P:
        class stdin:
            @staticmethod
            def write(s): sent.append(json.loads(s))
            @staticmethod
            def flush(): pass

        class stdout:
            @staticmethod
            def readline(): return json.dumps({"ok": True, "text": "x"}) + "\n"
    monkeypatch.setattr(S, "_worker_for", lambda name: _P)
    monkeypatch.setattr(S, "_daemon_reachable", lambda: False)
    asyncio.run(S._call_server_async("neurag", "knowledge_ingest", {"path": "p", "user": True}))
    asyncio.run(S._call_server_async("neurag", "knowledge_ingest", {"path": "p"}, user=True))
    assert "user" not in sent[0] and sent[1]["user"] is True, sent


def test_the_recall_shows_the_bridge_of_a_fact_it_shows(srv, monkeypatch, tmp_path):
    """Episodes -> knowledge on the everyday path: a promoted fact carries its
    `#id <-> node` bridge, and the hook shows it with the fact."""
    monkeypatch.setenv("GRAY_MATTER_BRIDGES", str(tmp_path / "bridges.db"))
    from gray_matter import bridges
    bridges.add_bridge("#0a1b2c3d", "turso", "promoted decision")
    fake = srv._call_server_async

    async def ctx(server, tool, args):
        if tool == "pre_turn":
            return "facts: [decision] Turso in local too (turso) #0a1b2c3d"
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", ctx)
    out = asyncio.run(srv._hook_recall("which database do we use locally?", "s1", profile=False))
    assert "🔗 #0a1b2c3d ↔ turso" in out, out


def test_each_recalled_turn_logs_its_message_and_facts(srv, tmp_path, monkeypatch):
    """V8 shadow mode reads logs/use_experiment.jsonl: one line per recalled
    turn, written by the Stop hook's confirm, with the message its facts were
    shown for. A confirm with no recall before it writes nothing. (The ADR-021
    arm went 2026-12-10: the use bonus was never adopted.)"""
    import gray_matter.paths as P
    monkeypatch.setattr(P, "logs_dir", lambda: tmp_path)
    sent = []
    real = srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            sent.append(args)
        return await real(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    for i in range(3):
        asyncio.run(srv._hook_recall(f"messaggio numero {i} sul recall", "s1"))
        srv._log_use("s1", {"shown": ["aaaaaaaa", "bbbbbbbb"], "facts": ["aaaaaaaa"]})
    srv._log_use("s1", {"shown": ["cccccccc"], "facts": []})   # no recall before it: not logged
    lines = [json.loads(x) for x in (tmp_path / "use_experiment.jsonl").read_text("utf-8").splitlines()]
    assert [x["msg"] for x in lines] == [f"messaggio numero {i} sul recall" for i in range(3)]
    assert all(x["used"] == ["aaaaaaaa"] and "arm" not in x for x in lines)
    assert all("arm" not in a for a in sent)


def test_a_daemon_that_wakes_wakes_its_servers(monkeypatch):
    """2026-11-24: after one idle sleep `gray-matter status` read "sleeping" for
    the rest of the daemon's life, while its workers answered every call."""
    import gray_matter.server as S
    srv = SimpleNamespace(status="alive")
    monkeypatch.setattr(S._registry, "all_servers", lambda: [srv])
    monkeypatch.setattr(S, "_IS_DAEMON", False)
    monkeypatch.setattr(S, "_is_sleeping", False)
    seen, ticks = [], iter([S.IDLE_SLEEP_TIMEOUT + 1, 0])

    async def tick(_s):
        try:
            S._last_call_time = S.time.time() - next(ticks)
        except StopIteration:
            raise asyncio.CancelledError
    monkeypatch.setattr(S.asyncio, "sleep", tick)
    orig = S._registry.all_servers

    def spy():
        seen.append(srv.status)
        return orig()
    monkeypatch.setattr(S._registry, "all_servers", spy)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(S._sleep_monitor())
    assert seen == ["alive", "sleeping"] and srv.status == "alive"


def test_only_a_hook_with_a_folder_sets_the_turn_project(srv, monkeypatch):
    """OpenCode's plugin sends no cwd: its recall resolves to the inbox, and that
    must not override the project of the gateways' calls (2026-11-27)."""
    monkeypatch.setattr(srv, "_LAST_HOOK_SCOPE", [""])
    monkeypatch.setattr(srv, "_project_scope", lambda cwd: "graymatter" if cwd else "inbox")
    asyncio.run(srv._hook_recall("un messaggio senza cartella", "s1", cwd=""))
    assert srv._LAST_HOOK_SCOPE == [""]
    asyncio.run(srv._hook_recall("un messaggio dal progetto", "s2", cwd="D:/gm"))
    assert srv._LAST_HOOK_SCOPE == ["graymatter"]


@pytest.mark.usefixtures("going")
def test_the_flash_looks_in_the_sessions_project(srv, monkeypatch):
    """The recall had the session's project and the flash did not: Neuron read
    its global active context, and every project got graymatter's flashes
    (2026-11-27)."""
    seen = {}
    real = srv._call_server_async

    async def spy(server, tool, args):
        seen[tool] = dict(args)
        return await real(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    monkeypatch.setattr(srv, "_project_scope", lambda cwd: "mocoder")
    asyncio.run(srv._hook_recall("parliamo del runner di mocoder", "s1", cwd="D:/mocoder"))
    assert seen["pre_turn"]["_scope"] == "mocoder"
    assert seen["forgotten"]["_scope"] == "mocoder"


def test_a_flash_already_in_the_recall_is_dropped(srv, monkeypatch):
    """Recall and flash run in parallel: the flash cannot exclude what the
    recall picks, and on a live probe it repeated a fact of the same message."""
    real = srv._call_server_async

    async def recall_with_the_flash_fact(server, tool, args):
        if tool == "pre_turn":
            return "[neuron] CTX facts: [idea] eventi in stile aspect (around) #0a1b2c3d"
        return await real(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", recall_with_the_flash_fact)
    out = asyncio.run(srv._hook_recall("parliamo ancora del flash di GM", "s-dup"))
    assert "#0a1b2c3d" in out and "⚡ Flash" not in out
    assert srv._unless_shown("⚡ Flash: [idea] x (c) #11112222", "facts: #0a1b2c3d") != ""


def test_only_the_ids_that_close_a_fact_count_as_shown():
    """An id CITED in a fact's text is not a shown fact: on 2026-11-28 a handoff
    citing the inbox definition hid it for the whole session, never shown."""
    import gray_matter.server as S
    seen: set = set()
    S._note_facts("facts: [fact] a (inbox) #11111111 (27/11) | [progress] handoff cites "
                  "fact #22222222, IDEAS (handoff) #33333333\n"
                  "pending: do X #44444444 (27/11) | do Y #55555555\n"
                  "profile: [habit] h + #66666666 | [procedure] steps (gate) #88888888 "
                  "· 1) fix [proven #99999999]\n</recalled-memory>", seen)
    assert seen == {"11111111", "33333333", "44444444", "55555555", "66666666", "88888888", "99999999"}


def test_an_id_dated_with_its_year_counts_as_shown_too():
    """Neuron writes the year when it is not this one: from 1 January every old fact would have
    looked never shown, and come back at each message."""
    import gray_matter.server as S
    seen: set = set()
    S._note_facts("facts: [fact] a (inbox) #11111111 (27/11/2026) | [fix] b (x) #22222222 (3/1)", seen)
    assert seen == {"11111111", "22222222"}


def test_the_hook_gives_neuron_its_room(srv, monkeypatch):
    """Without it pre_turn used its own 800 characters and cut 39% of the recalls inside a fact."""
    from gray_matter import memhook
    seen, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            seen.append(args.get("max_tokens"))
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    asyncio.run(srv._hook_recall("first message long enough", "s1"))
    assert 1000 <= seen[0] * 4 <= memhook.BUDGET - 100, seen


def test_a_long_flash_gives_way_to_the_recalled_fact(srv, monkeypatch):
    """Live 2026-12-15: a 800-character flash left the best fact cut, without its id."""
    async def fake(server, tool, args):
        return ("[neuron] ctx=x turn=1\n<recalled-memory note=\"n\">\nfacts: [fix] " + "f" * 500
                + " (wal) #0a1b2c3d\n</recalled-memory>") if tool == "pre_turn" else ""

    async def long_flash(topic, seen, scope=""):
        seen.add("11112222")
        return "⚡ Flash: [idea] " + "i" * 800 + " (c) #11112222", None
    monkeypatch.setattr(srv, "_call_server_async", fake)
    monkeypatch.setattr(srv, "_maybe_flash", long_flash)
    out = asyncio.run(srv._hook_recall("first message long enough", "s-long", profile=False))
    assert "#0a1b2c3d" in out and out.endswith("</recalled-memory>") and "Flash" not in out, out[-80:]
    assert srv._HOOK_SEEN["s-long"][1] == {"0a1b2c3d"}, "the flash was not shown: it may come again"


def test_a_cut_drops_whole_facts(srv):
    from gray_matter import memhook
    rec = lambda n, c: f"[fact] {c * 300} (inbox) #{str(n) * 8}"
    body = " | ".join([rec(1, "a"), rec(2, "b") + " (3/11/2026)", rec(3, "c"), rec(4, "d")])
    text = f'[neuron] ctx=x\n<recalled-memory note="n">\nfacts: {body}\n</recalled-memory>'
    for budget in (450, 800, 1000, 1200):
        out = memhook.fit(text, budget)
        assert len(out) <= budget and out.endswith("\n</recalled-memory>") and "…" not in out, (budget, out[-60:])
        assert out.count("[fact]") == out.count(" #"), out[-80:]
    assert memhook.fit(text, 800).count("[fact]") == 2
    noted = text.replace("#22222222 (3/11/2026)", "#22222222 ↳#55555555: it is wrong, see this")
    out = memhook.fit(noted, 800)          # a correction is never parted from the fact it corrects
    assert ("#22222222" in out) == ("it is wrong, see this" in out), out[-120:]


def _voting(srv, monkeypatch, votes: dict):
    """pre_turn answers with Neuron's ctx vote for the messages in `votes`."""
    seen = []
    fake = srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            seen.append(dict(args))
            v = votes.get(args["topic"])
            return "[neuron] ctx=inbox" + (f"\nctx-vote: {v} 0.61" if v and args.get("ctx_vote") else "") + "\nfacts: x"
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    srv._CTX_CHECK.clear()
    srv._CTX_AUTO.clear()
    srv._INBOX_SAVED.clear()
    if srv._project_scope("") == "":           # no projects.json here: a folder-less session is in the inbox
        monkeypatch.setattr(srv, "_project_scope", lambda cwd: "inbox")
    return seen


@pytest.mark.usefixtures("going")
def test_the_ctx_check_moves_an_inbox_session_by_itself(srv, monkeypatch):
    """2026-12-02: who opens a client outside any project folder (a person who
    does not write code, a chat in the home folder) starts in the inbox; when
    the first messages keep matching one project and no other, the daemon
    switches the session itself: live, qwen9b ignored a proposal on 4 turns."""
    msgs = ["primo messaggio sul layer di rischio", "secondo messaggio sul rischio",
            "terzo messaggio sul rischio", "quarto messaggio sul rischio"]
    seen = _voting(srv, monkeypatch, {m: "arbor" for m in msgs})
    outs = [asyncio.run(srv._hook_recall(m, "s1", cwd="")) for m in msgs]
    assert all("ctx-vote" not in o for o in outs), "the vote line is Gray Matter's, never the model's"
    assert "ctx check" not in outs[0], "one vote is not enough"
    assert outs[1].startswith("[neuron] ctx=arbor\nctx check: this conversation is about the project "
                              "'arbor' (2 of the first 2 messages)"), outs[1]
    assert "switch_context('inbox')" in outs[1], "the user can undo it"
    assert all("ctx check" not in o for o in outs[2:]), "said once per session"
    assert [a.get("_scope") for a in seen[2:]] == ["arbor", "arbor"], "the next messages recall the project"
    assert srv._LAST_HOOK_SCOPE[0] == "arbor", "and the model's store_turn saves there"
    assert [bool(a.get("ctx_vote")) for a in seen] == [True, True, False, False], "no vote once decided"


@pytest.mark.usefixtures("going")
def test_split_votes_ask_the_user_instead(srv, monkeypatch):
    """Low confidence: the messages point at two projects. The model asks."""
    msgs = ["primo messaggio sul layer di rischio", "secondo messaggio su qwen",
            "terzo messaggio sul rischio"]
    _voting(srv, monkeypatch, {msgs[0]: "arbor", msgs[1]: "qwen", msgs[2]: "arbor"})
    outs = [asyncio.run(srv._hook_recall(m, "s1", cwd="")) for m in msgs]
    assert "Ask the user whether they are working on 'arbor'" in outs[2], outs[2]
    assert outs[2].startswith("[neuron] ctx=inbox\n"), "nothing moved"
    assert "s1" not in srv._CTX_AUTO


@pytest.mark.usefixtures("going")
def test_a_project_session_is_asked_never_moved(srv, monkeypatch):
    """In a project folder the folder is a strong signal: a question, no switch."""
    monkeypatch.setattr(srv, "_project_scope", lambda cwd: "graymatter" if cwd else "inbox")
    msgs = ["primo messaggio sul layer di rischio", "secondo messaggio sul rischio"]
    _voting(srv, monkeypatch, {m: "arbor" for m in msgs})
    outs = [asyncio.run(srv._hook_recall(m, "s1", cwd="D:/gm")) for m in msgs]
    assert "Ask the user whether they are working on 'arbor'" in outs[1], outs[1]
    assert "s1" not in srv._CTX_AUTO


@pytest.mark.usefixtures("going")
def test_the_move_takes_the_inbox_facts_written_since_the_session_began(srv, monkeypatch):
    calls = []
    msgs = ["primo messaggio sul layer di rischio", "secondo messaggio sul rischio"]
    _voting(srv, monkeypatch, {m: "arbor" for m in msgs})
    fake = srv._call_server_async

    async def spy(server, tool, args):
        if tool == "move_facts":
            calls.append(args)
            return '{"moved": []}'
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    srv._INBOX_SAVED[:] = [(0.0, "00000000")]          # another, older session's fact
    asyncio.run(srv._hook_recall(msgs[0], "s1", cwd=""))
    srv._note_inbox_save("Turn 3 saved.\nfacts: 2 saved — #aaaaaaaa fact, #bbbbbbbb idea\n"
                         "saved in 'inbox' (no project here): pass context=...")
    srv._note_inbox_save("facts: 1 saved — #cccccccc fact\nsaved in 'qwen'")
    asyncio.run(srv._hook_recall(msgs[1], "s1", cwd=""))
    assert calls == [{"facts": ["aaaaaaaa", "bbbbbbbb"], "source": "inbox", "target": "arbor"}], calls


def test_files_written_in_one_project_move_an_inbox_session(srv, monkeypatch):
    """A CLI opened in System32 starts in the inbox; the files its turn WRITES
    say where it works, with certainty: one project moves it, two decide nothing,
    and a project folder or a session already moved is never touched."""
    def scope(p):
        p = str(p).replace("\\", "/").lower()
        return "graymatter" if p.startswith("d:/gme") else "qwen" if p.startswith("x:/qwn") else "inbox"
    monkeypatch.setattr(srv, "_project_scope", scope)
    moves = []

    async def move(session, target, why=""):
        moves.append((session, target))
        srv._CTX_AUTO[session] = target
    monkeypatch.setattr(srv, "_ctx_move", move)
    srv._CTX_CHECK.clear(); srv._CTX_AUTO.clear()
    sys32 = "C:/Windows/System32"
    go = lambda s, cwd, paths: asyncio.run(srv._ctx_from_paths(s, cwd, paths))
    assert go("s2", sys32, ["D:/gme/a.py", "X:/qwn/b.py"]) == ""      # two projects: no certainty
    assert go("s3", "D:/gme", ["X:/qwn/b.py"]) == ""                  # a project folder decides
    assert go("s4", sys32, ["C:/Users/x/notes.txt"]) == ""           # nothing of a project
    assert go("s1", sys32, ["D:\\GME\\neuron\\x.py", "D:/gme/y.py"]) == "graymatter"
    assert srv._CTX_CHECK["s1"][2], "the word vote stops: the files already decided"
    assert go("s1", sys32, ["X:/qwn/b.py"]) == "", "moved once, then the session is where it is"
    assert moves == [("s1", "graymatter")]


def test_the_path_vote_resolves_a_file_through_its_folder(srv, monkeypatch, tmp_path):
    """Live 02/12 the first version voted nothing: projects.resolve takes only
    existing directories, and a written path is a file."""
    from gray_matter import projects as P
    proj = tmp_path / "gme"
    (proj / "work").mkdir(parents=True)
    pj = tmp_path / "projects.json"
    pj.write_text(json.dumps({"paths": {str(proj): "graymatter"}}), encoding="utf-8")
    monkeypatch.setattr(srv, "_project_scope", lambda cwd: P.session_context(cwd, pj))
    moved = []

    async def move(session, target, why=""):
        moved.append(target)
    monkeypatch.setattr(srv, "_ctx_move", move)
    srv._CTX_CHECK.clear(); srv._CTX_AUTO.clear()
    out = asyncio.run(srv._ctx_from_paths("s1", str(tmp_path), [str(proj / "work" / "new.txt")]))
    assert (out, moved) == ("graymatter", ["graymatter"])


def test_the_stop_hook_reads_only_the_files_the_last_turn_wrote():
    from gray_matter import memhook
    tool = lambda name, **inp: {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": name, "input": inp}]}}
    user = {"type": "user", "message": {"content": "next"}}
    entries = [tool("Write", file_path="D:/old.py"), user,
               tool("Read", file_path="D:/guide.md"), tool("Edit", file_path="D:/gme/a.py"),
               tool("NotebookEdit", notebook_path="D:/gme/n.ipynb"), tool("Edit", file_path="D:/gme/a.py")]
    assert memhook.written_paths(entries) == ["D:/gme/a.py", "D:/gme/n.ipynb"]


@pytest.mark.usefixtures("going")
def test_the_ctx_check_stops_after_the_first_turns(srv, monkeypatch):
    monkeypatch.setattr(srv, "CTX_CHECK_TURNS", 2)
    msgs = [f"messaggio numero {i} del tutto generico" for i in range(4)]
    seen = _voting(srv, monkeypatch, {msgs[1]: "arbor", msgs[3]: "arbor"})
    outs = [asyncio.run(srv._hook_recall(m, "s1")) for m in msgs]
    assert [bool(a.get("ctx_vote")) for a in seen] == [True, True, False, False]
    assert all("ctx check" not in o for o in outs)


def test_a_vote_for_the_session_own_project_is_no_proposal(srv, monkeypatch):
    monkeypatch.setattr(srv, "_project_scope", lambda cwd: "arbor" if cwd else "inbox")
    msgs = ["primo messaggio sul layer di rischio", "secondo messaggio sul rischio"]
    _voting(srv, monkeypatch, {m: "arbor" for m in msgs})
    outs = [asyncio.run(srv._hook_recall(m, "s1", cwd="D:/arbor")) for m in msgs]
    assert all("ctx check" not in o for o in outs)


def test_the_chosen_context_wins_over_the_folder(srv, monkeypatch):
    """A switch_context the hook saw is the user's choice: the recall follows
    it, not the folder, and there is nothing left to check."""
    monkeypatch.setattr(srv, "_project_scope", lambda cwd: "graymatter")
    seen = _voting(srv, monkeypatch, {})
    asyncio.run(srv._hook_recall("lavoriamo sui layer di arbor", "s1", cwd="D:/gm", context="Arbor"))
    assert seen[0]["_scope"] == "arbor" and not seen[0].get("ctx_vote"), seen[0]


def test_a_recall_the_hook_gave_up_on_does_not_count(srv, monkeypatch):
    """Workers cold (07/12): the hook waits 4 s, gets nothing, yet the daemon had
    marked the profile and the facts as shown, so a client without a readable
    transcript never got pendings, handoff or profile in that session."""
    inner, seen = srv._call_server_async, []
    slow = [True]

    async def timed(server, tool, args):
        if tool == "pre_turn":
            seen.append((args["profile"], list(args["exclude"])))
            if slow[0]:
                await asyncio.sleep(0.2)
            return "[neuron] CTX profile: [habit] h #aaaaaaaa\n[fix] f (c) #0a0b0c0d"
        return await inner(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", timed)
    monkeypatch.setattr(srv, "HOOK_DEADLINE", 0.1, raising=False)
    asyncio.run(srv._hook_recall("primo messaggio, worker freddi", "cold"))       # late
    slow[0] = False
    asyncio.run(srv._hook_recall("secondo messaggio", "cold"))                     # on time
    asyncio.run(srv._hook_recall("terzo messaggio", "cold"))
    assert seen[1] == (True, []), "the late answer neither served the profile nor showed the fact"
    assert seen[2][0] is False and "0a0b0c0d" in seen[2][1], "the on-time one did"


def test_the_turns_model_goes_to_neuron_for_self(srv, monkeypatch):
    """SELF: the hook's model reaches pre_turn and the gateway's calls of the
    turn; a session's first message (no answer yet) keeps the last model; a
    session that switched SELF off sends none."""
    seen, fake = [], srv._call_server_async

    async def spy(server, tool, args):
        if tool == "pre_turn":
            seen.append(args.get("_self"))
        return await fake(server, tool, args)
    monkeypatch.setattr(srv, "_call_server_async", spy)
    monkeypatch.setattr(srv, "_LAST_SEEN_MODEL", [""])
    monkeypatch.setattr(srv, "_LAST_HOOK_SELF", [""])
    asyncio.run(srv._hook_recall("first message long enough", "s1", model="claude-opus-5-5"))
    assert srv._turn_scoped("neuron", {"facts": []}, True)["_self"] == "claude-opus-5-5"
    assert "_self" not in srv._turn_scoped("neurag", {}, False)
    asyncio.run(srv._hook_recall("a new session's first message", "s2"))
    asyncio.run(srv._hook_recall("switched off in this session", "s2", model="claude-opus-5-5", self_off=True))
    assert seen == ["claude-opus-5-5", "claude-opus-5-5", None], seen
    assert "_self" not in srv._turn_scoped("neuron", {}, False)


def test_the_last_model_survives_a_daemon_restart(srv, monkeypatch):
    """2026-12-11: after a restart both were empty until the next hook message,
    so a turn's store_turn calls carried no `_self`."""
    monkeypatch.setattr(srv, "_LAST_SEEN_MODEL", [""])
    monkeypatch.setattr(srv, "_LAST_HOOK_SELF", [""])
    srv._model_file().parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(srv._hook_recall("a message long enough", "s1", model="claude-opus-5-5"))
    monkeypatch.setattr(srv, "_LAST_SEEN_MODEL", [""])      # the restart
    monkeypatch.setattr(srv, "_LAST_HOOK_SELF", [""])
    srv._restore_model()
    assert srv._turn_scoped("neuron", {"facts": []}, True)["_self"] == "claude-opus-5-5"
