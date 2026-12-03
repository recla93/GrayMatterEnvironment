"""Who speaks at session start, and with which tool names.

Two failures this pins, both of which shipped:

* **Double handshake.** Every installer deployed its own hook, so a full suite
  opened each session with two. The blunt fix was to empty the Cowork plugin's
  hooks.json — which killed the handshake for Cowork entirely. Now all three
  tools deploy the SAME file to the SAME path and the owner is resolved at
  RUNTIME, so deploying twice is a no-op instead of a duplicate.

* **Wrong tool prefix.** The prefix was hardcoded to `mcp__gray-matter__`, so a
  STANDALONE install told the model to call tools that do not exist in that
  session — the mirror of the old `mcp__neuron5__*` bug.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

ASSET_DIRS = {
    "neuron": ROOT / "neuron" / "src" / "neuron" / "clients",
    "neurag": ROOT / "neurag" / "clients",
}
SHARED = [
    "claude-code-hook/neuron_sessionstart_hook.py",
    # The reminder travels with the handshake: it imports the sessionstart
    # hook, and deploy_hooks.py (shared too) looks for it in this folder. If a
    # single tree ships it, the same copy of the deployer has a dead branch in
    # half of its homes.
    "claude-code-hook/neuron_reminder_hook.py",
    "opencode-plugin/neuron-handshake.mjs",
    "deploy_hooks.py",
    "cowork-plugin/neuron-guard/hooks/hooks.json",
    "cowork-plugin/neuron-guard/hooks/neuron_sessionstart_hook.py",
]


def _hook():
    path = ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py"
    spec = importlib.util.spec_from_file_location("_hs", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _present_tools() -> "list[str]":
    """I mirror per-suite (CI 'GM + Neuron senza NeuRAG') non contengono
    l'albero asset dei tool assenti: la parity si verifica su chi c'e'."""
    return [t for t, d in ASSET_DIRS.items() if d.exists()]


# --- the copies must never drift ---------------------------------------------

@pytest.mark.parametrize("asset", SHARED)
def test_every_tool_ships_the_same_asset(asset):
    """Byte-identical, so 'keep in sync' is enforced rather than hoped for."""
    tools = _present_tools()
    if len(tools) < 2:
        pytest.skip(f"un solo albero presente ({tools}): niente parity da fare")
    blobs = {}
    for tool in tools:
        p = ASSET_DIRS[tool] / asset
        assert p.is_file(), f"{tool} is missing {asset}"
        blobs[tool] = p.read_bytes()
    first = next(iter(blobs.values()))
    for tool, b in blobs.items():
        assert b == first, f"{tool}/{asset} has drifted from the other copies"


# --- ownership: exactly one speaker, decided at runtime ----------------------

OWNER_CASES = [
    ({"gray-matter", "neuron", "neurag"}, "gray-matter"),   # full suite
    ({"gray-matter", "neuron"},           "gray-matter"),   # GM + Neuron
    ({"gray-matter", "neurag"},           "gray-matter"),   # GM + NeuRAG
    ({"neuron"},                          "neuron"),        # standalone
    ({"neurag"},                          "neurag"),        # standalone
    (set(),                               None),            # nothing installed
]


@pytest.mark.parametrize("installed,expected", OWNER_CASES)
def test_exactly_one_owner(installed, expected):
    assert _hook().owner(installed) == expected


def test_the_hook_finds_the_registry_gray_matter_actually_writes(monkeypatch, tmp_path):
    """L'anello che mancava: ogni altro test passa `installed` a mano, quindi
    `installed_slugs()` non veniva mai confrontato con un registro VERO.

    Il hook rispecchia `gme.gme_root()` senza importarlo, e il mirror era rimasto
    al layout piatto `<base>/GrayMatterEnvironment/*.json` quando il registro e'
    sceso in `.../registry/`. Su una macchina reale con i tre tool installati
    `installed_slugs()` tornava vuoto, `owner()` None, e l'handshake non e' mai
    partito. Questo test lega le due implementazioni: chi sposta la regola in
    gme.py rompe qui, non in produzione."""
    from gray_matter import gme

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    gme.write_tool({"key": "neuron", "label": "Neuron", "module": "neuron",
                    "status": "installed"})

    assert gme.gme_root().is_dir(), "GM non ha scritto dove crede"
    assert _hook().installed_slugs() == {"neuron"}, (
        f"il hook guarda in {_hook()._gme_root()}, GM scrive in {gme.gme_root()}")


@pytest.mark.parametrize("installed,expected", OWNER_CASES)
def test_the_prefix_is_the_owners(installed, expected):
    """A standalone Neuron must say mcp__neuron__, never mcp__gray-matter__."""
    m = _hook()
    if expected is None:
        return
    text = m.handshake(expected, installed)
    if not text:
        return
    assert f"mcp__{expected}__" in text
    for other in {"gray-matter", "neuron", "neurag"} - {expected}:
        assert f"mcp__{other}__" not in text, (
            f"handshake for {expected} names {other}'s tools")


# --- content follows the CAPABILITIES actually installed ---------------------

def test_gateway_without_neuron_does_not_announce_memory():
    """GM + NeuRAG has no memory loop behind it. Announcing pre_turn/store_turn
    there points the model at tools that are not running."""
    text = _hook().handshake("gray-matter", {"gray-matter", "neurag"})
    assert "pre_turn" not in text and "store_turn" not in text
    assert "knowledge_query" in text


def test_gateway_without_neurag_does_not_announce_knowledge():
    text = _hook().handshake("gray-matter", {"gray-matter", "neuron"})
    assert "pre_turn" in text
    assert "knowledge_query" not in text


def test_gateway_alone_says_nothing():
    """No peers = nothing to push. Silence beats a reminder about absent tools."""
    assert _hook().handshake("gray-matter", {"gray-matter"}) == ""


def test_full_suite_announces_both():
    text = _hook().handshake("gray-matter", {"gray-matter", "neuron", "neurag"})
    assert "pre_turn" in text and "knowledge_query" in text


@pytest.mark.parametrize("settings, wired", [
    ('{"hooks": {"UserPromptSubmit": [{"command": "py gm_memhook.py recall"}]}}', True),
    ('{"hooks": {}}', False),
    (None, False),                                          # no settings.json at all
])
def test_with_the_recall_hook_the_model_is_not_asked_for_pre_turn(monkeypatch, tmp_path, settings, wired):
    """2026-11-14: the hook injects each message's recall and the text still said
    'call pre_turn BEFORE replying': 7-12 duplicate recalls per session."""
    if settings is not None:
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "settings.json").write_text(settings, encoding="utf-8")
    m = _hook()
    monkeypatch.setattr(m.Path, "home", classmethod(lambda cls: tmp_path))
    assert m._recall_hook_wired() is wired
    text = m.handshake("gray-matter", {"gray-matter", "neuron"})
    assert ("already injected" in text) is wired
    assert ("BEFORE replying" in text) is not wired
    assert "store_turn" in text and "not what git" in text


@pytest.mark.parametrize("installed", [
    {"gray-matter", "neuron", "neurag"},        # memory block
    {"gray-matter", "neurag"},                  # knowledge block
])
def test_a_deferred_tool_is_not_an_absent_one(installed):
    """The escape clause used to fire on the wrong condition.

    Some clients defer MCP tool schemas: the tool is there, but calling it before
    the schema is loaded fails. The old closing line -- "if no mcp__*__ tools
    exist here, memory is not connected, ignore this silently" -- made that first
    failure and the permission to abandon the loop arrive on the same turn.

    So the block must (a) say to load and retry once, and (b) condition the
    give-up on the tool LIST being empty, never on a call having failed.
    """
    text = _hook().handshake("gray-matter", installed)
    assert "load its schema" in text, "no recovery offered for a deferred tool"
    assert "retry" in text
    assert "If no mcp__gray-matter__* tools exist here" not in text, (
        "the old unconditional escape clause is back")
    assert "no mcp__gray-matter__* entry" in text, (
        "giving up must be conditioned on the tool list, not on a failed call")


# --- it can never break a session -------------------------------------------

def test_registry_failures_are_silent(monkeypatch, tmp_path):
    """A missing/garbage registry costs a no-op, never an exception at start."""
    m = _hook()
    monkeypatch.setattr(m, "_gme_root", lambda: tmp_path / "nope")
    assert m.installed_slugs() == set()

    real = tmp_path / "reg"
    real.mkdir()
    (real / "broken.json").write_text("{not json", encoding="utf-8")
    (real / "ok.json").write_text('{"key":"neuron","status":"installed"}', encoding="utf-8")
    monkeypatch.setattr(m, "_gme_root", lambda: real)
    assert m.installed_slugs() == {"neuron"}, "a broken file must not hide a good one"


def test_a_paused_neurag_is_not_announced(monkeypatch, tmp_path, capsys):
    """Paused since 2026-12-02: still in the registry, but the gateway does not
    serve it, so the hook must not send the model to knowledge_query."""
    m = _hook()
    reg = tmp_path / "reg"
    reg.mkdir()
    for k in ("gray-matter", "neuron", "neurag"):
        (reg / (k + ".json")).write_text(
            '{"key":"%s","status":"installed","version":"1.0.0"}' % k, encoding="utf-8")
    monkeypatch.setattr(m, "_gme_root", lambda: reg)
    monkeypatch.setattr(m, "_session_id", lambda: "")
    monkeypatch.setenv("GM_NO_UPDATE_CHECK", "1")
    monkeypatch.delenv("GM_WITH_NEURAG", raising=False)
    with pytest.raises(SystemExit):
        m.main()
    out = capsys.readouterr().out
    assert "store_turn" in out and "knowledge_query" not in out, out
    monkeypatch.setenv("GM_WITH_NEURAG", "1")
    with pytest.raises(SystemExit):
        m.main()
    assert "knowledge_query" in capsys.readouterr().out


# --- the update notice --------------------------------------------------------

_RELEASES = [
    {"tag_name": "neuron-v7.1.0", "html_url": "https://x/neuron-v7.1.0"},
    {"tag_name": "neuron-v7.0.10", "html_url": "https://x/neuron-v7.0.10"},
    {"tag_name": "neuron-v8.0.0", "prerelease": True, "html_url": "https://x/pre"},
    {"tag_name": "gray_matter-v1.11.0", "html_url": "https://x/gm"},
    {"tag_name": "neurag-v9.9.9", "html_url": "https://x/neurag"},
]


def test_the_notice_names_only_the_installed_tools_that_are_behind(monkeypatch, tmp_path):
    monkeypatch.delenv("GM_NO_UPDATE_CHECK", raising=False)
    m = _hook()
    out = m.update_notice({"neuron": "7.0.0", "gray-matter": "1.11.0"},
                          fetch=lambda: _RELEASES, stamp=tmp_path / "s", today="2026-12-03")
    assert "neuron 7.1.0 (installed 7.0.0): https://x/neuron-v7.1.0" in out, out
    assert "gray-matter" not in out, "an up-to-date tool is not named"
    assert "neurag" not in out, "a tool that is not installed is not named"
    assert "8.0.0" not in out, "a prerelease is not offered"


def test_the_notice_asks_at_most_once_a_day_and_fails_silently(monkeypatch, tmp_path):
    monkeypatch.delenv("GM_NO_UPDATE_CHECK", raising=False)
    m = _hook()
    calls = []

    def down():
        calls.append(1)
        raise OSError("offline")

    v = {"neuron": "7.0.0"}
    assert m.update_notice(v, fetch=down, stamp=tmp_path / "s", today="2026-12-03") == ""
    assert m.update_notice(v, fetch=down, stamp=tmp_path / "s", today="2026-12-03") == ""
    assert len(calls) == 1, "an offline day costs one request, not one per session"
    m.update_notice(v, fetch=down, stamp=tmp_path / "s", today="2026-12-04")
    assert len(calls) == 2, "the next day asks again"

    monkeypatch.setenv("GM_NO_UPDATE_CHECK", "1")
    assert m.update_notice(v, fetch=down, stamp=tmp_path / "t", today="2026-12-05") == ""
    assert len(calls) == 2, "the opt-out sends nothing"


def test_only_one_hook_speaks_per_session(tmp_path):
    """Il bug del 2026-08-03: la sessione si apriva con lo STESSO blocco due
    volte, perché il plugin Cowork registra questo script da CLAUDE_PLUGIN_ROOT
    e l'installer da ~/.claude/hooks — due percorsi, due esecuzioni, e la
    risoluzione del proprietario non può accorgersene perché ogni processo vede
    solo sé stesso. Il primo che rivendica la sessione parla."""
    m = _hook()
    assert m.claim("sess-abc", tmp_path) is True, "il primo deve parlare"
    assert m.claim("sess-abc", tmp_path) is False, "il secondo deve tacere"
    # sessioni diverse non si rubano il turno
    assert m.claim("sess-xyz", tmp_path) is True
    # fail-open: senza session_id si parla, meglio due volte che mai
    assert m.claim("", tmp_path) is True
    assert m.claim("", tmp_path) is True
    # temp non scrivibile: si parla lo stesso, mai un'eccezione all'avvio
    assert m.claim("sess-abc", tmp_path / "non" / "esiste") is True


def test_an_updated_hook_speaks_again_in_a_session_already_open(tmp_path, monkeypatch):
    """Il rovescio del test sopra, e costa piu' caro del doppio handshake.

    Il marker sopravvive alla sessione che lo ha creato, quindi una sessione
    lunga restava congelata sull'handshake con cui era nata. Osservato
    2026-09-09: sessione aperta il 4, `active_context` deployato il 7, ripresa
    il 9 — il marker del 4 era ancora li', l'hook e' uscito muto, e il blocco in
    contesto non ha mai avuto la riga che nomina il grafo attivo. Che e'
    esattamente la riga scritta per evitare un salvataggio nel contesto
    sbagliato, ed e' poi quello che e' successo.

    L'impronta dell'hook entra nel nome del marker: stesso file = un solo
    parlante (il guard sul duplicato regge), file aggiornato = una voce sola in
    piu', una volta.
    """
    m = _hook()
    assert m.claim("sess-lunga", tmp_path) is True
    assert m.claim("sess-lunga", tmp_path) is False, "stesso hook: il duplicato tace"

    monkeypatch.setattr(m, "_fingerprint", lambda: "deadbeef")
    assert m.claim("sess-lunga", tmp_path) is True, "hook aggiornato: deve riparlare"
    assert m.claim("sess-lunga", tmp_path) is False, "ma una volta sola"


def test_fingerprint_is_stable_and_short():
    """Se cambiasse a ogni chiamata, ogni avvio sarebbe un hook 'nuovo' e il
    guard sul doppio handshake non varrebbe piu' niente."""
    m = _hook()
    fp = m._fingerprint()
    assert fp == m._fingerprint(), "deve dipendere dal file, non dal momento"
    assert len(fp) == 8 and fp.isalnum(), fp


def test_hook_imports_no_tool_package():
    """stdlib only: importing neuron/gray_matter here would make a broken venv
    able to slow down or fail every session start."""
    body = (ASSET_DIRS["neuron"] / "claude-code-hook"
            / "neuron_sessionstart_hook.py").read_text(encoding="utf-8")
    code = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#"))
    for forbidden in ("import neuron", "import neurag", "import gray_matter",
                      "from neuron", "from neurag", "from gray_matter"):
        assert forbidden not in code, f"hook must not {forbidden}"


def test_cowork_hook_is_wired_again():
    """It was emptied to stop the double handshake; runtime ownership replaced
    that workaround, so the hook must be live."""
    import json
    body = json.loads((ASSET_DIRS["neuron"] / "cowork-plugin" / "neuron-guard"
                       / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    starts = body.get("hooks", {}).get("SessionStart") or []
    assert starts, "Cowork SessionStart hook is still disabled"
    cmds = [h.get("command", "") for e in starts for h in (e.get("hooks") or [])]
    assert any("neuron_sessionstart_hook.py" in c for c in cmds), cmds
    assert not any("neuron_handshake.py" in c for c in cmds), (
        "still points at the removed script that named mcp__neuron5__ tools")


# --- deploying twice must never produce two handshakes ----------------------

def _deployer():
    path = ASSET_DIRS["neuron"] / "deploy_hooks.py"
    spec = importlib.util.spec_from_file_location("_dh", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_deploy_is_idempotent_across_different_command_spellings(monkeypatch, tmp_path):
    r"""Gray Matter registers the hook as `"<venv>\python.exe" "<hook>"`; the
    standalone deployer uses `python "<hook>"`. Comparing whole command strings
    treated those as different and appended a SECOND SessionStart entry — the
    double handshake, reintroduced by the code meant to prevent it. Seen live.
    """
    import json
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home))

    hook_path = home / ".claude" / "hooks" / "neuron_sessionstart_hook.py"
    settings = home / ".claude" / "settings.json"
    # pre-existing entry, GM's spelling
    settings.write_text(json.dumps({"hooks": {"SessionStart": [
        {"matcher": "startup", "hooks": [
            {"type": "command", "command": '"C:/venv/python.exe" "%s"' % hook_path}]}]}}),
        encoding="utf-8")

    d = _deployer()
    d.deploy_claude_code(ASSET_DIRS["neuron"], dry_run=False)

    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    cmds = [h.get("command", "") for e in body["hooks"]["SessionStart"]
            for h in (e.get("hooks") or [])]
    ours = [c for c in cmds if "neuron_sessionstart_hook" in c]
    assert len(ours) == 1, f"deploy added a duplicate handshake: {ours}"


def _fake_home(monkeypatch, tmp_path):
    """I due deployer risolvono la home in modi diversi (`Path.home()` lo
    standalone, `os.path.expanduser` GM): vanno mockati entrambi i canali."""
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    for var in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(home))
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home))
    return home


def test_opencode_entry_is_not_duplicated_by_the_other_installer(monkeypatch, tmp_path):
    """Stesso bug del doppio handshake, sull'altro client.

    GM scriveva `plugins/x.mjs` e lo standalone `./plugins/x.mjs`, e lo
    standalone confrontava la stringa INTERA: installato GM e poi un peer,
    `opencode.json` si ritrovava due entry per lo stesso file."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    asset = ASSET_DIRS["neuron"] / "opencode-plugin" / "neuron-handshake.mjs"

    executor._deploy_opencode(asset, dry_run=False)          # prima GM
    _deployer().deploy_opencode(ASSET_DIRS["neuron"], dry_run=False)   # poi lo standalone

    cfgp = home / ".config" / "opencode" / "opencode.json"
    plugins = json.loads(cfgp.read_text(encoding="utf-8-sig"))["plugin"]
    ours = [p for p in plugins if "neuron-handshake" in p]
    assert len(ours) == 1, f"i due installer hanno duplicato l'entry: {plugins}"


def test_standalone_enables_the_plugin_in_codex_config(monkeypatch, tmp_path):
    """Il mirror da solo e' inerte: Codex carica un plugin cowork solo se
    elencato come abilitato. Lo standalone copiava e basta, quindi deployava un
    plugin che non sarebbe mai stato caricato."""
    home = _fake_home(monkeypatch, tmp_path)
    (home / ".codex").mkdir(parents=True)          # Codex presente, cache no

    msg = _deployer().deploy_cowork(ASSET_DIRS["neuron"], dry_run=False)

    assert "SKIPPED" not in msg, msg          # la cache mancante non e' un motivo per saltare
    cfg = (home / ".codex" / "config.toml").read_text(encoding="utf-8")
    assert '[plugins."neuron-guard@claude-cowork"]' in cfg, cfg
    assert "enabled = true" in cfg, cfg
    # idempotente: la seconda passata non duplica la sezione
    _deployer().deploy_cowork(ASSET_DIRS["neuron"], dry_run=False)
    cfg2 = (home / ".codex" / "config.toml").read_text(encoding="utf-8")
    assert cfg2.count('[plugins."neuron-guard@claude-cowork"]') == 1, cfg2


@pytest.mark.parametrize("who", ["gm", "standalone"])
def test_a_hook_entry_pointing_at_a_dead_interpreter_gets_rewritten(monkeypatch, tmp_path, who):
    """Il terzo caso di "gia' presente = non toccare" (dopo `claude mcp add` e il
    mirror del registro).

    Quando l'install e' passato alla radice GME il venv ha cambiato posto, ma il
    comando registrato in settings.json continuava a puntare al vecchio
    interprete. Entrambi i deployer vedevano "c'e' gia'" e non aggiornavano
    nulla: l'handshake era morto e nessun reinstall lo resuscitava. Verificato
    su installazione reale."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    settings = home / ".claude" / "settings.json"
    dead_py = str(tmp_path / "vecchio" / "venv" / "python.exe")   # non esiste
    hook = home / ".claude" / "hooks" / "neuron_sessionstart_hook.py"
    settings.write_text(json.dumps({"hooks": {"SessionStart": [
        {"matchers": ["startup"], "hooks": [
            {"type": "command", "command": f'"{dead_py}" "{hook}"'}]}]}}),
        encoding="utf-8")

    if who == "gm":
        executor._deploy_claude_code(
            ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py",
            dry_run=False)
    else:
        _deployer().deploy_claude_code(ASSET_DIRS["neuron"], dry_run=False)

    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    cmds = [h.get("command", "") for e in body["hooks"]["SessionStart"]
            for h in (e.get("hooks") or [])]
    ours = [c for c in cmds if "neuron_sessionstart_hook" in c]
    assert len(ours) == 1, f"riscrittura duplicata: {ours}"
    assert dead_py not in ours[0], f"l'interprete morto e' rimasto: {ours[0]}"


def test_a_working_entry_is_left_alone(monkeypatch, tmp_path):
    """L'altro verso: una entry che gira non si tocca, o due deployer si
    riscriverebbero a vicenda a ogni installazione."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    settings = home / ".claude" / "settings.json"
    hook = home / ".claude" / "hooks" / "neuron_sessionstart_hook.py"
    good = f'"{sys.executable}" "{hook}"'          # interprete che esiste davvero
    settings.write_text(json.dumps({"hooks": {"SessionStart": [
        {"matcher": "startup", "hooks": [{"type": "command", "command": good}]}]}}),
        encoding="utf-8")

    executor._deploy_claude_code(
        ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py",
        dry_run=False)
    _deployer().deploy_claude_code(ASSET_DIRS["neuron"], dry_run=False)

    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    cmds = [h.get("command", "") for e in body["hooks"]["SessionStart"]
            for h in (e.get("hooks") or [])]
    assert [c for c in cmds if "neuron_sessionstart_hook" in c] == [good]


def test_deploy_never_rewrites_an_unparseable_settings_file(monkeypatch, tmp_path):
    """A JSONC/broken settings.json is reported, never clobbered."""
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home))
    settings = home / ".claude" / "settings.json"
    original = '{ // a comment\n "hooks": {} }'
    settings.write_text(original, encoding="utf-8")

    msg = _deployer().deploy_claude_code(ASSET_DIRS["neuron"], dry_run=False)
    assert "SKIPPED" in msg
    assert settings.read_text(encoding="utf-8") == original, "clobbered a config it could not parse"


# --- the two hooks travel together --------------------------------------------

def _cmds(body: dict, event: str) -> "list[str]":
    return [h.get("command", "") for e in (body.get("hooks", {}).get(event) or [])
            for h in (e.get("hooks") or [])]


@pytest.mark.parametrize("who", ["standalone"])
def test_the_reminder_hook_is_deployed_too(monkeypatch, tmp_path, who):
    """The external reminder had been in the repo since 6.4.4, with its own
    test, and NEITHER deployer copied it: shipped and never once on a real
    machine. The memory loop is self-referential, so UserPromptSubmit is the
    only trigger outside the cycle — without this hook, skipping one link also
    skips the reminder for the next one, and the loop never restarts."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)

    if who == "gm":
        executor._deploy_claude_code(
            ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py",
            dry_run=False)
    else:
        _deployer().deploy_claude_code(ASSET_DIRS["neuron"], dry_run=False)

    # 1. The file sits NEXT TO the other one: it imports
    #    neuron_sessionstart_hook, so deploying it elsewhere breaks the import.
    hooks_dir = home / ".claude" / "hooks"
    assert (hooks_dir / "neuron_reminder_hook.py").exists(), sorted(p.name for p in hooks_dir.iterdir())
    assert (hooks_dir / "neuron_sessionstart_hook.py").exists()

    # 2. Registered on BOTH events the hook knows how to handle.
    body = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8-sig"))
    for event in ("UserPromptSubmit", "PreCompact"):
        ours = [c for c in _cmds(body, event) if "neuron_reminder_hook" in c]
        assert len(ours) == 1, f"{event}: {ours}"
    assert [c for c in _cmds(body, "SessionStart") if "neuron_sessionstart_hook" in c]


def test_deploying_twice_does_not_duplicate_the_reminder(monkeypatch, tmp_path):
    """Same rule as the handshake: a deployer run twice must not append two
    entries for the same hook. (Standalone: GM no longer deploys it.)"""
    import json

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        _deployer().deploy_claude_code(ASSET_DIRS["neuron"], dry_run=False)

    body = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8-sig"))
    for event in ("UserPromptSubmit", "PreCompact"):
        assert len([c for c in _cmds(body, event) if "neuron_reminder_hook" in c]) == 1


def test_the_gm_install_removes_the_old_reminder(monkeypatch, tmp_path):
    """ADR-016 D7: with the memhook the Stop check replaces the reminder, which
    also counted a store_turn with keywords only as a save. A standalone
    install left it registered: GM's install takes it out, and leaves a hook
    of the user's own alone."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    _deployer().deploy_claude_code(ASSET_DIRS["neuron"], dry_run=False)
    settings = home / ".claude" / "settings.json"
    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    body["hooks"]["UserPromptSubmit"].append({"hooks": [{"type": "command", "command": "echo mio"}]})
    settings.write_text(json.dumps(body), encoding="utf-8")

    src = ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py"
    deployed, note = executor._deploy_claude_code(src, dry_run=False)

    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    for event in ("UserPromptSubmit", "PreCompact"):
        assert not [c for c in _cmds(body, event) if "neuron_reminder_hook" in c], event
    assert "echo mio" in _cmds(body, "UserPromptSubmit")
    assert [c for c in _cmds(body, "Stop") if "gm_memhook" in c], "the Stop check is what replaces it"
    assert not any("neuron_reminder_hook" in d for d in deployed)
    assert "old reminder" in note, note


def test_the_install_wires_the_memory_hook(monkeypatch, tmp_path):
    """ADR-014 phase 2: the memhook was only wired by hand, and by hand it never
    was — the loop was left to the model, which skips it. recall on
    UserPromptSubmit, save on Stop, with -I because from the repo root the
    venv's python would import the source. Two deploys, one entry."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    src = ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py"
    executor._deploy_claude_code(src, dry_run=False)
    deployed, _ = executor._deploy_claude_code(src, dry_run=False)

    hook = home / ".claude" / "hooks" / "gm_memhook.py"
    assert hook.exists() and str(hook) in deployed     # the uninstall deletes it
    body = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8-sig"))
    for event, mode in (("UserPromptSubmit", "recall"), ("Stop", "save"),
                        ("PostToolUseFailure", "failure")):       # P3.11
        ours = [c for c in _cmds(body, event) if "gm_memhook" in c]
        assert len(ours) == 1, f"{event}: {ours}"
        assert f' -I "{hook}" {mode}' in ours[0], ours[0]
    # 03/12: one entry per action, each behind its own `if`, never on every Bash call
    pre = [h for g in body["hooks"]["PreToolUse"] for h in g["hooks"] if "gm_memhook" in h["command"]]
    assert sorted((h["command"].rsplit(" ", 1)[1], h["if"]) for h in pre) == [
        ("commit", "Bash(git commit*)"), ("push", "Bash(git push*)")], pre


def test_uninstall_scrubs_every_event_we_registered(monkeypatch, tmp_path):
    """Cleaning one event out of three leaves two commands pointing at a file
    just deleted: an error on every user prompt, forever."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    settings = home / ".claude" / "settings.json"
    executor._deploy_claude_code(
        ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py",
        dry_run=False)

    # A hook of the user's own, which uninstall must not touch.
    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    body["hooks"].setdefault("UserPromptSubmit", []).append(
        {"hooks": [{"type": "command", "command": "echo mio"}]})
    settings.write_text(json.dumps(body), encoding="utf-8")

    executor._scrub_claude_settings(dry_run=False)

    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    for event in ("SessionStart", "UserPromptSubmit", "PreCompact", "Stop", "PostToolUseFailure",
                  "PreToolUse"):
        left = [c for c in _cmds(body, event)
                if any(m in c for m in ("neuron_sessionstart_hook",
                                        "neuron_reminder_hook", "gm_memhook"))]
        assert left == [], f"{event}: {left}"
    assert "echo mio" in _cmds(body, "UserPromptSubmit"), "deleted a user's own hook"


def test_a_hook_entry_of_another_live_gm_venv_gets_rewritten(monkeypatch, tmp_path):
    """Moving the suite leaves the old venv ON DISK: its interpreter is alive,
    so the dead-interpreter rule never fired and the hooks kept running the old
    code against the old data root (seen 2026-11-10, suite moved out of AppData).
    An entry of ours on ANOTHER <x>/graymatter/.venv is ours to move."""
    import json
    from gray_matter import executor

    home = _fake_home(monkeypatch, tmp_path)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    old_py = tmp_path / "old" / "GrayMatterEnvironment" / "graymatter" / ".venv" / "Scripts" / "python.exe"
    old_py.parent.mkdir(parents=True)
    old_py.write_text("", encoding="utf-8")                     # alive
    hook = home / ".claude" / "hooks" / "neuron_sessionstart_hook.py"
    settings = home / ".claude" / "settings.json"
    settings.write_text(json.dumps({"hooks": {"SessionStart": [
        {"matcher": "startup", "hooks": [
            {"type": "command", "command": f'"{old_py}" "{hook}"'}]}]}}), encoding="utf-8")

    executor._deploy_claude_code(
        ASSET_DIRS["neuron"] / "claude-code-hook" / "neuron_sessionstart_hook.py", dry_run=False)

    body = json.loads(settings.read_text(encoding="utf-8-sig"))
    ours = [h["command"] for e in body["hooks"]["SessionStart"] for h in e["hooks"]
            if "neuron_sessionstart_hook" in h.get("command", "")]
    assert len(ours) == 1 and str(old_py) not in ours[0], ours
