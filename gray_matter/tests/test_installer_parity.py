"""The three projects ship the same four launchers each. This asserts they stay
the same shape, so a fix applied to one and forgotten on the others fails here
instead of on a user's machine.

Every rule below exists because that exact drift already happened in this repo:

* the GME registry was hand-written in six shell copies, and the PowerShell BOM
  plus the macOS path divergence lived only in some of them;
* `install.command` never forwarded "$@", so every flag was silently dropped on
  macOS while the Windows `.cmd` forwarded `%*` fine;
* `pause` / `read` swallowed the installer's exit code, so a failed install
  reported success to whatever called the launcher — fixed in `.cmd` first and
  in `.command` only after a test caught the asymmetry;
* writing the POSIX scripts from Windows turned them CRLF, which on Linux is
  `bad interpreter: /usr/bin/env sh^M`.

Rules that are deliberately NOT symmetric are asserted as such, with the reason,
so "it differs" is always either a failure or a documented decision.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = ("gray_matter", "neuron", "neurag")
# I mirror ridotti (CI 'GM + Neuron senza NeuRAG') spediscono solo parte degli
# alberi: le regole di parity sul progetto assente non hanno soggetto. Si
# parametrizza su chi c'e' davvero — un hook di collection qui non verrebbe
# chiamato (vale solo per conftest/plugin).
PRESENT = tuple(p for p in PROJECTS if (ROOT / p).is_dir())

WINDOWS = (".cmd", ".ps1")          # CRLF, native Windows tooling
POSIX = (".sh", ".command")         # LF, or `sh` chokes on the CR


def pytest_collection_modifyitems(config, items):
    """I mirror ridotti (CI 'GM + Neuron senza NeuRAG') non contengono tutti i
    progetti: una regola di parity sul progetto assente non ha soggetto.
    Matcha sull'ID dell'item ([neurag-.cmd]...) e non su callspec: l'attributo
    è privato e si è mosso tra le major di pytest."""
    absent = [p for p in PROJECTS if not (ROOT / p).is_dir()]
    if not absent:
        return
    for item in items:
        if any(f"[{p}-" in item.name or f"[{p}]" in item.name for p in absent):
            item.add_marker(pytest.mark.skip(
                reason=f"progetto assente in questo albero ridotto ({item.name})"))


def _read(project: str, suffix: str) -> str:
    return (ROOT / project / f"install{suffix}").read_text(encoding="utf-8")


def _bytes(project: str, suffix: str) -> bytes:
    return (ROOT / project / f"install{suffix}").read_bytes()


@pytest.mark.parametrize("project", PRESENT)
@pytest.mark.parametrize("suffix", WINDOWS + POSIX)
def test_every_project_ships_every_launcher(project, suffix):
    assert (ROOT / project / f"install{suffix}").is_file()


@pytest.mark.parametrize("project", PRESENT)
@pytest.mark.parametrize("suffix", WINDOWS + POSIX)
def test_line_endings(project, suffix):
    raw = _bytes(project, suffix)
    crlf = raw.count(b"\r\n")
    lf_only = raw.count(b"\n") - crlf
    if suffix in WINDOWS:
        assert crlf and not lf_only, f"install{suffix} must be CRLF"
    else:
        assert lf_only and not crlf, (
            f"install{suffix} must be LF — CRLF gives 'bad interpreter: ^M' on Linux")


@pytest.mark.parametrize("project", PRESENT)
def test_cmd_has_no_bom_and_is_pure_ascii(project):
    r"""cmd.exe does not understand a UTF-8 BOM: it becomes part of the first
    token, so `@echo off` turns into an unknown command and every later `rem`
    echoes to the screen. It also reads the file in the OEM codepage, so a
    UTF-8 em dash renders as mojibake (`ÔÇö`). Really happened — a line-ending
    normalisation wrote these with utf-8-sig and broke all three launchers.

    .ps1 is the OPPOSITE (see the next test): PowerShell 5.1 needs the BOM."""
    raw = _bytes(project, ".cmd")
    assert not raw.startswith(b"\xef\xbb\xbf"), (
        "install.cmd must NOT start with a UTF-8 BOM — cmd.exe chokes on it")
    try:
        raw.decode("ascii")
    except UnicodeDecodeError as e:
        raise AssertionError(
            f"install.cmd must be pure ASCII (cmd.exe reads it in the OEM "
            f"codepage, so anything else is mojibake): {e}") from None


@pytest.mark.parametrize("project", PRESENT)
def test_ps1_keeps_its_bom(project):
    """The mirror rule. Windows PowerShell 5.1 decodes a BOM-less script as
    ANSI, so the accented comments and box-drawing output come out wrong."""
    assert _bytes(project, ".ps1").startswith(b"\xef\xbb\xbf"), (
        "install.ps1 must keep its UTF-8 BOM for PowerShell 5.1")


@pytest.mark.parametrize("project", PRESENT)
@pytest.mark.parametrize("suffix", POSIX)
def test_posix_launchers_have_no_bom(project, suffix):
    """`sh` would try to execute the BOM as part of the shebang line."""
    assert not _bytes(project, suffix).startswith(b"\xef\xbb\xbf"), (
        f"install{suffix} must not have a BOM")


@pytest.mark.parametrize("project", PRESENT)
def test_cmd_forwards_args_and_exit_code(project):
    body = _read(project, ".cmd")
    assert "%*" in body, "must forward its arguments to install.ps1"
    assert "%ERRORLEVEL%" in body and "exit /b" in body, (
        "pause alone returns 0 — a failed install must not report success")


@pytest.mark.parametrize("project", PRESENT)
def test_command_forwards_args_and_exit_code(project):
    body = _read(project, ".command")
    assert '"$@"' in body, "must forward its arguments to install.sh"
    assert "exit $RC" in body, "read alone returns its own status, not the installer's"


@pytest.mark.parametrize("project", PRESENT)
def test_both_launchers_document_the_same_flags(project):
    cmd, command = _read(project, ".cmd"), _read(project, ".command")
    assert "-Force" in cmd and "-Clear" in cmd
    assert "--force" in command and "--clear" in command


@pytest.mark.parametrize("project", PRESENT)
def test_ps1_accepts_clear_and_clear_implies_force(project):
    body = _read(project, ".ps1")
    assert "[switch]$Clear" in body
    assert "$Force = $true" in body, "-Clear must imply -Force"


@pytest.mark.parametrize("project", PRESENT)
def test_sh_accepts_clear_and_clear_implies_force(project):
    body = _read(project, ".sh")
    assert "-c|--clear)" in body
    assert "CLEAR=1; FORCE=1" in body, "--clear must imply --force"


@pytest.mark.parametrize("project", PRESENT)
def test_clear_never_touches_user_data(project):
    """-Clear removes the venv. It must not reach a graph store or a DB."""
    for suffix in (".ps1", ".sh"):
        body = _read(project, suffix)
        for forbidden in ("graphs", "knowledge.db", "bridges.json", "GrayMatterEnvironment"):
            wipes = [ln for ln in body.splitlines()
                     if forbidden in ln and ("rm -rf" in ln or "Remove-Item" in ln)]
            assert not wipes, f"install{suffix} deletes user data: {wipes}"


@pytest.mark.parametrize("project", PRESENT)
def test_processes_are_stopped_before_pip_writes(project):
    """INSTALLER-UX §5.3. On Windows a loaded .pyd cannot be replaced, so pip
    fails with WinError 5 when a server is still running from the venv."""
    ps1 = _read(project, ".ps1")
    assert "Win32_Process" in ps1, (
        "Get-Process leaves .Path null for processes it cannot open — it found "
        "9 of 18 on a real machine, and the survivors still hold the lock")
    assert "Stop-Process" in ps1
    sh = _read(project, ".sh")
    assert "pkill" in sh


def test_gm_stops_processes_again_after_every_prompt():
    """GM is the only installer that prompts BETWEEN the stop and the writes:
    while the user reads the menu, the MCP client respawns the server it just
    lost. The peers stop after their own prompt, so one call is enough there —
    a documented asymmetry, not an oversight."""
    for suffix, token in ((".ps1", "Stop-VenvProcesses"), (".sh", "stop_venv_procs")):
        body = _read("gray_matter", suffix)
        calls = [ln for ln in body.splitlines()
                 if token in ln and not ln.lstrip().startswith(("#", "function"))
                 and "()" not in ln]
        assert len(calls) >= 3, f"gray_matter/install{suffix}: only {len(calls)} stop call(s)"

    for project in ("neuron", "neurag"):
        if not (ROOT / project).is_dir():
            continue          # albero ridotto: il progetto non e' qui
        ps1 = _read(project, ".ps1").splitlines()
        stop = next(i for i, l in enumerate(ps1) if "VenvPids" in l)
        prompt = max(i for i, l in enumerate(ps1) if "Read-Host" in l)
        first_pip = next(i for i, l in enumerate(ps1[stop:], stop) if "pip install" in l)
        assert prompt < stop < first_pip, (
            f"{project}: a prompt slipped between the stop and the first pip")


# --- feature parity: no installer may fall behind the others ----------------
#
# Gray Matter's installer is the one most users run (it bundles the suite), and
# it was the one missing every hardening the peers grew: the prompt gate, the
# embedding-model question, the client picker, the completion banner. Drift in
# the direction of "the main entry point is the stale one" is exactly what this
# file exists to catch, so the features are asserted, not just the shapes.

PS1_FEATURES = {
    "a prompt gate so no Read-Host can hang a console-less caller": "$Ask",
    "the embedding-model question": "EmbedModel",
    "a client picker (WHERE to register)": "--client",
    "an affirmative completion banner": "INSTALL COMPLETE",
}
SH_FEATURES = {
    "a tty check so no prompt blocks a piped run": "-t 0",
    "the embedding-model question": "EMBED_MODEL",
    "a client picker (WHERE to register)": "--client",
    "an affirmative completion banner": "INSTALL COMPLETE",
}


@pytest.mark.parametrize("project", PRESENT)
def test_no_prompt_can_end_an_agent_install(project):
    """An AI agent runs PowerShell -NonInteractive: a bare Read-Host throws
    there, and under EAP=Stop the whole install died at the mode question.
    $Ask must see that (Test-CanPrompt), and every Read-Host must be caught."""
    ps1 = _read(project, ".ps1")
    assert "$Ask = ((Test-CanPrompt)" in ps1, f"{project}: $Ask ignores a console-less host"
    bare = [ln.strip() for ln in ps1.splitlines()
             if "Read-Host" in ln and not ln.lstrip().startswith("#") and "try {" not in ln]
    assert not bare, f"{project}/install.ps1: uncaught prompt(s): {bare}"


@pytest.mark.parametrize("project", PRESENT)
@pytest.mark.parametrize("why,token", sorted(PS1_FEATURES.items()))
def test_every_ps1_has_every_feature(project, why, token):
    assert token in _read(project, ".ps1"), f"{project}/install.ps1 is missing {why}"


@pytest.mark.parametrize("project", PRESENT)
@pytest.mark.parametrize("why,token", sorted(SH_FEATURES.items()))
def test_every_sh_has_every_feature(project, why, token):
    assert token in _read(project, ".sh"), f"{project}/install.sh is missing {why}"


@pytest.mark.parametrize("suffix", (".ps1", ".sh"))
def test_gm_keeps_a_saved_embedding_model(suffix):
    """La domanda sul modello tornava a OGNI run interattivo: un [2] battuto al
    posto di [1] su un reinstall cambia lo spazio vettoriale del grafo. Si
    chiede solo se non c'e' gia' un modello: salvato, o quello dei vettori di
    una memoria esistente (config.saved_embed_model, 2026-11-27)."""
    src = _read("gray_matter", suffix)
    assert "saved_embed_model" in src and "keeping" in src, (
        f"gray_matter/install{suffix}: the embedding question is not gated on a saved model")


@pytest.mark.parametrize("project", ["gray_matter", "neuron"])
@pytest.mark.parametrize("suffix", [".ps1", ".sh"])
def test_a_reinstall_keeps_the_memorys_model(project, suffix):
    """A reinstall that saved the menu's default without asking would re-space a
    memory built with another model (mpnet's, off the menu since 2026-12-18)."""
    src = _read(project, suffix)
    assert "saved_embed_model" in src, f"{project}/install{suffix}: a reinstall can switch the model"


@pytest.mark.parametrize("project", ["gray_matter", "neuron"])
@pytest.mark.parametrize("suffix", [".ps1", ".sh"])
def test_granite_is_the_default_on_every_pc(project, suffix):
    """2026-12-10: granite's working set stayed under MiniLM's on 200 live facts,
    so no RAM rule picks MiniLM. The default is the menu's first entry, granite;
    mpnet is not offered (2026-12-18: no better recall, three times the size)."""
    src = _read(project, suffix)
    assert "lt 12" not in src and "RamGB" not in src and "RAM_GB" not in src, f"{project}/install{suffix}: a RAM rule is back"
    first = ("$EmbedDefault = 0" if suffix == ".ps1" else 'EM_DEF="$' + ("GM_" if project == "gray_matter" else "") + 'EM_1"')
    assert first in src, f"{project}/install{suffix}: granite is not the default"
    entries = [l for l in src.splitlines() if "multilingual (EN+IT)" in l and ("@{ name" in l or "EM_" in l)]
    assert len(entries) == 2 and "granite-embedding-97m-multilingual-r2" in entries[0], entries
    assert not any("mpnet" in m for m in _offered_models(project, suffix))


@pytest.mark.parametrize("suffix", [".ps1", ".sh"])
def test_gm_installs_neurag_only_when_a_developer_asks(suffix):
    """NeuRAG is paused since 2026-12-02 (the models did not use it, ~700 MB a
    worker): no choice, no install, not even on an upgrade of a venv that has
    it. GM_WITH_NEURAG=1 is the developer's switch; GM_NO_NEURAG still wins."""
    src = _read("gray_matter", suffix)
    want = "$WantNeurag" if suffix == ".ps1" else '"$WANT_NEURAG" = "1"'
    for token in ("GM_WITH_NEURAG", "GM_NO_NEURAG", want, "PAUSED"):
        assert token in src, f"gray_matter/install{suffix}: missing {token!r}"
    venv_probe = "neurag.exe" if suffix == ".ps1" else "$VENV/bin/neurag"
    assert venv_probe not in src, f"gray_matter/install{suffix}: an upgrade still keeps NeuRAG"


@pytest.mark.skipif("neurag" not in PRESENT, reason="NeuRAG absent in this reduced tree")
@pytest.mark.parametrize("suffix", [".ps1", ".sh"])
def test_neurag_own_installer_stops_while_paused(suffix):
    src = _read("neurag", suffix)
    gate = src.index("NeuRAG is paused")
    assert "GM_WITH_NEURAG" in src[:gate + 200] and "exit 0" in src[gate:gate + 400], suffix


def test_gm_ps1_upgrades_a_different_version_without_the_interview():
    """Sorgente 1.5.3 sopra un dist-info 1.4.1 finiva nel ramo "prima
    installazione": interview completa, niente menu. Ora "installato" e' un
    dist-info a qualunque versione, e versione diversa = "upgrade"."""
    src = _read("gray_matter", ".ps1")
    assert 'return "upgrade"' in src
    assert '-eq $src) { return $inst.Trim() }' not in src, "installed == same version again"


def _offered_models(project: str, suffix: str) -> list[str]:
    """The model names a picker offers. `""` is a real entry — NeuRAG's "follow
    Neuron" — so absence and empty string are different answers here."""
    body = _read(project, suffix)
    if suffix == ".ps1":
        block = re.search(r"\$EmbedModels\s*=\s*@\((.*?)\n\)", body, re.S)
        return re.findall(r'name\s*=\s*"([^"]*)"', block.group(1)) if block else []
    return [ln.split("=", 1)[1].strip('"').split("|")[0]
            for ln in body.splitlines() if re.match(r'^(GM_)?EM_\d+="', ln)]


@pytest.mark.parametrize("project", PRESENT)
@pytest.mark.parametrize("suffix", (".ps1", ".sh"))
def test_no_installer_offers_to_skip_the_embedder(project, suffix):
    """Embedding is mandatory in all three: fastembed and pyturso are hard
    dependencies, so an install either has them or fails.

    NeuRAG's picker kept a `"none" — lexical only, no model download` entry from
    the days when fastembed was an optional extra. It contradicted the
    dependency — NeuRAG's own numbers are recall@5 67% vector-only vs 94% hybrid
    — and it lied twice over: the branch wrote `embed_model = ''`, which means
    "follow Neuron / the multilingual default", so it announced that no model
    would be downloaded and then configured one. Nothing ever wrote the literal
    "none" that `lexical_only_requested()` looks for.

    Lexical-only is still reachable through `neurag config set embed_model none`.
    The rule is about the INSTALLER: it must not offer the degraded half of the
    tool as a menu entry.
    """
    offered = _offered_models(project, suffix)
    assert offered, f"{project}/install{suffix}: no embedding picker found at all"
    bad = [m for m in offered if m.strip().lower() in ("none", "null")]
    assert not bad, f"{project}/install{suffix} offers to skip embedding: {bad}"
    assert "Lexical only" not in _read(project, suffix), (
        f"{project}/install{suffix} still advertises a lexical-only install")


@pytest.mark.parametrize("project", PRESENT)
def test_the_two_pickers_of_a_project_offer_the_same_models(project):
    """The `.ps1` list and the `.sh` list are hand-maintained copies of each
    other — the comment says "keep in sync" and nothing checked it. Renumbering
    one of them (removing an entry shifts every `EM_n` and every `case` arm) is
    exactly how the two drift apart."""
    assert _offered_models(project, ".ps1") == _offered_models(project, ".sh"), (
        f"{project}: install.ps1 and install.sh offer different models")


@pytest.mark.parametrize("project", PRESENT)
def test_every_installer_agrees_on_one_vector_space(project):
    """Vectors from different models are not comparable, so the three tools must
    land in ONE space. Two legitimate ways to say that:

    * name the 384-dim multilingual default (Neuron, and Gray Matter which
      installs Neuron in the full-suite path);
    * defer to Neuron explicitly (NeuRAG — its picker's first option is
      "follow Neuron", and its embedder reads NS_EMBED_MODEL).

    What must never appear is a THIRD answer: a different default of its own.
    """
    # Each store has its own default, measured on its bench: granite for Neuron
    # (and GM, which installs it) since 2026-12-10, MiniLM-L12 for NeuRAG.
    default = "paraphrase-multilingual-MiniLM-L12-v2" if project == "neurag" else "granite-embedding-97m-multilingual-r2"
    for suffix in (".ps1", ".sh"):
        body = _read(project, suffix)
        assert default in body, f"{project}/install{suffix}: does not name its default ({default})"


@pytest.mark.parametrize("project", PRESENT)
def test_no_installer_defaults_to_the_retired_neuron5_slug(project):
    for suffix in (".ps1", ".sh", ".cmd", ".command"):
        body = _read(project, suffix)
        assert "neuron5" not in body, (
            f"install{suffix}: the slug is 'neuron'; 'neuron5' only survives in "
            "the code paths that recognise it as legacy")


@pytest.mark.parametrize("project", PRESENT)
def test_gme_registry_is_written_by_the_single_python_writer(project):
    """The 40-line hand-written JSON is gone from all six shell scripts; the BOM
    and the macOS path bug were only possible because it existed six times."""
    for suffix in (".ps1", ".sh"):
        body = _read(project, suffix)
        assert "gray_matter.gme register" in body
        assert '"installed_at"' not in body and "installed_at =" not in body, (
            "a hand-written GME JSON is back in the shell")


# --- cross-project: clients / bridges / tunnels ----------------------------

CLIENT_MODULES = {
    "gray_matter": ROOT / "gray_matter" / "clients.py",
    "neuron": ROOT / "neuron" / "src" / "neuron" / "clients.py",
    "neurag": ROOT / "neurag" / "clients.py",
}


@pytest.mark.parametrize("project", PRESENT)
def test_no_client_config_is_created_for_an_app_that_is_not_installed(project):
    """Registration must never invent a config file. Neuron created one for
    Cursor, Codex and OpenCode, NeuRAG for Cursor and OpenCode — on a machine
    where Cursor and OpenCode were not installed, the installer wrote
    ~/.cursor/mcp.json and ~/.config/opencode/opencode.json anyway. Worse, once
    the file exists executor.detect_state() counts that client as present
    forever and keeps deploying hooks into it."""
    body = CLIENT_MODULES[project].read_text(encoding="utf-8")
    assert '"create_if_missing": True' not in body


def test_the_three_projects_agree_on_the_creation_flag():
    """gray_matter checked `create`, the peers `create_if_missing`. Nothing
    defines `create`, so the opt-in was dead on one side and live on the other —
    the exact shape of drift this file exists to catch."""
    for project, path in CLIENT_MODULES.items():
        if not path.exists():
            continue          # albero ridotto: il progetto non e' qui
        body = path.read_text(encoding="utf-8")
        assert "create_if_missing" in body, f"{project} uses a different key"
        assert 'spec.get("create")' not in body, f"{project} still reads the dead key"


# --- cross-project: nessuna API deprecata a sorgente -----------------------

SOURCE_DIRS = {
    "gray_matter": ROOT / "gray_matter",
    "neuron": ROOT / "neuron" / "src" / "neuron",
    "neurag": ROOT / "neurag",
}

# (pattern, perché) — tutte deprecate o rimosse entro Python 3.14
DEPRECATED_APIS = [
    ("asyncio.get_event_loop()", "deprecato con un loop attivo; usa get_running_loop()"),
    ("datetime.utcnow(", "deprecato in 3.12; usa datetime.now(timezone.utc)"),
    ("datetime.utcfromtimestamp(", "deprecato in 3.12"),
    ("pkg_resources", "rimosso da setuptools recenti; usa importlib.metadata"),
    ("locale.getdefaultlocale(", "deprecato in 3.11"),
    ('.metadata["Name"]', "Message.__getitem__ implicit None deprecato in 3.14"),
]


def _code_only(body: str) -> str:
    """Drop comment lines. A rule about an API has to name that API in the
    comment that explains why it is banned — without this, every fix documented
    in place would trip its own guard."""
    return "\n".join(ln for ln in body.splitlines()
                     if not ln.lstrip().startswith("#"))


@pytest.mark.parametrize("project", PRESENT)
def test_no_deprecated_stdlib_api_in_source(project):
    """Trovato per davvero: install.ps1 leggeva d.metadata["Name"] e su 3.14
    l'installer stampava un DeprecationWarning a ogni run."""
    root = SOURCE_DIRS[project]
    bad = []
    for f in root.rglob("*.py"):
        if "build" in f.parts or ".venv" in f.parts or "tests" in f.parts:
            continue
        body = _code_only(f.read_text(encoding="utf-8", errors="ignore"))
        for pat, why in DEPRECATED_APIS:
            if pat in body:
                bad.append(f"{f.relative_to(ROOT)}: {pat} — {why}")
    assert not bad, "API deprecate a sorgente:\n" + "\n".join(bad)


@pytest.mark.parametrize("project", PRESENT)
def test_no_deprecated_api_in_the_installers(project):
    for suffix in (".ps1", ".sh"):
        body = _code_only(_read(project, suffix))
        assert '.metadata["Name"]' not in body, (
            f"install{suffix}: emette un DeprecationWarning su Python 3.14")


# --- cross-project: robustezza degli installer --------------------------------

@pytest.mark.parametrize("project", PRESENT)
def test_venv_is_validated_not_just_present(project):
    r"""`Test-Path $Venv` / `[ -d $VENV ]` non è un test di salute. Una rimozione
    interrotta (processo che tiene un .pyd) lascia Lib\ e Scripts\ senza
    pyvenv.cfg: la cartella esiste, la creazione viene saltata, e il primo pip
    muore con `python.exe : failed to locate pyvenv.cfg`. Successo reale."""
    ps1 = _code_only(_read(project, ".ps1"))
    assert "Test-VenvHealthy" in ps1, "manca il controllo di salute del venv"
    assert "pyvenv.cfg" in ps1
    sh = _code_only(_read(project, ".sh"))
    assert "venv_healthy" in sh and "pyvenv.cfg" in sh


@pytest.mark.parametrize("project", PRESENT)
def test_a_damaged_venv_is_rebuilt_not_inherited(project):
    for suffix, token in ((".ps1", "Test-VenvHealthy $Venv"), (".sh", "venv_healthy")):
        body = _code_only(_read(project, suffix))
        assert "Damaged venv detected" in body, (
            f"install{suffix}: un mezzo-venv viene ereditato invece che ricostruito")


@pytest.mark.parametrize("project", PRESENT)
def test_no_native_stderr_redirect_in_powershell(project):
    """In PowerShell 5.1 redirigere lo stderr di un ESEGUIBILE avvolge ogni riga
    in un ErrorRecord (NativeCommandError): sotto ErrorActionPreference=Stop
    diventa fatale anche con exit code 0. È così che un warning di pip ha ucciso
    l'installer con un traceback PowerShell. La redirezione È il problema."""
    import re
    offenders = []
    for n, line in enumerate(_read(project, ".ps1").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if re.search(r"&\s+[\$\(]", line) and "2>$null" in line:
            offenders.append(f"riga {n}: {line.strip()[:70]}")
    assert not offenders, "redirezioni native fatali:\n" + "\n".join(offenders)


@pytest.mark.parametrize("project", PRESENT)
def test_interpreter_output_is_never_cast_unguarded(project):
    """Il probe di versione non deve poter UCCIDERE l'installer.

    `[int]$v` sull'output di un candidato Python era senza rete: sotto
    ErrorActionPreference=Stop un cast fallito è FATALE, e su una macchina
    pulita — l'unica per cui quel ramo esiste — basta che il candidato stampi
    qualcosa di non numerico (l'App Execution Alias dello Store, un banner
    conda/pyenv, un wrapper che saluta prima di rispondere) per far morire
    l'installer con un errore .NET grezzo invece di "Python non trovato, lo
    installo io". neuron/neurag validavano già con una regex; gray_matter, cioè
    il punto d'ingresso che un utente nuovo lancia davvero, no.
    """
    lines = _read(project, ".ps1").splitlines()
    offenders = []
    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith("#"):
            continue
        # Un cast a [int]/[Version] di una VARIABILE va protetto da un controllo
        # di forma: sulla riga stessa o nelle 3 sopra (il guard tipico è
        # `if ($x -notmatch '^\d+$') { return 0 }`). `Sort-Object { [Version]$_ }`
        # su una lista già filtrata da una regex passa per la stessa regola.
        if not re.search(r"\[(int|Version)\]\s*[(\"']?\$", line):
            continue
        window = "\n".join(lines[max(0, n - 4):n])
        if "-match" in window or "-notmatch" in window:
            continue
        offenders.append(f"riga {n}: {line.strip()[:70]}")
    assert not offenders, (
        "cast non protetto sull'output dell'interprete:\n" + "\n".join(offenders))


def test_gm_never_declares_success_when_the_interpreter_is_dead():
    """Il terminatore affermativo deve saper distinguere riuscito da morto.

    Un log dal campo mostrava "[OK] INSTALL COMPLETE - Gray Matter ?" sopra
    quattro "failed to locate pyvenv.cfg": il venv non partiva, quindi NIENTE
    era installato, e l'installer usciva 0 dicendo il contrario.
    """
    src = _read("gray_matter", ".ps1")
    assert "INSTALL FALLITA" in src, "manca il ramo di fallimento"
    fail_i = src.index("INSTALL FALLITA")
    # rindex: "INSTALL COMPLETE" compare anche nei commenti in testa al file,
    # quello che conta e' il banner vero, in fondo.
    ok_i = src.rindex("INSTALL COMPLETE")
    assert fail_i < ok_i, "il controllo deve precedere il banner di successo"
    # e deve uscire non-zero, o chi lo chiama non se ne accorge
    assert "exit 1" in src[fail_i:ok_i]


def test_only_a_healthy_venv_is_inherited():
    """Bastava che la cartella .venv esistesse: un residuo senza pyvenv.cfg
    veniva preferito alla creazione di uno nuovo."""
    src = _read("gray_matter", ".ps1")
    assert "function Test-VenvUsable" in src
    i = src.index("foreach ($old in")
    assert "Test-VenvUsable $old" in src[i:i + 300], \
        "il fallback sceglie ancora su Test-Path invece che sulla salute"


def _ps1_function(tool: str, name: str) -> str:
    m = re.search(rf"^function {name}\b.*?^}}", _read(tool, ".ps1").replace("\r\n", "\n"), re.S | re.M)
    assert m, f"{tool}/install.ps1: {name} is missing"
    return m.group(0)


@pytest.mark.parametrize("name", ["Get-DefaultSuite", "Initialize-SuiteFolder"])
def test_the_installers_share_the_suite_folder_rule(name):
    """Three files, one rule: a copy that drifts installs a tool in another
    folder, or without the check that the folder is not an MSIX app's copy."""
    bodies = {t: _ps1_function(t, name) for t in PRESENT}
    assert len(set(bodies.values())) == 1, f"{name} differs among {sorted(bodies)}"


def test_the_suite_folder_is_checked_before_anything_is_installed():
    for tool in PRESENT:
        src = _read(tool, ".ps1")
        call = re.search(r"^.*(?<!function )Initialize-SuiteFolder \$(?!Dir).*$", src, re.M)
        assert call, f"{tool}/install.ps1 never checks the suite folder"
        assert call.start() < src.rindex("pip install"), tool


@pytest.mark.skipif(sys.platform != "win32", reason="PowerShell binding")
@pytest.mark.parametrize("flags", ["--no-gm", "--no-gm -EmbedModel m", "--force --no-gm"])
def test_no_gm_is_a_flag_and_not_the_model_name(tmp_path, flags):
    """A lone --no-gm was bound to -EmbedModel and installed the whole suite."""
    for tool in (t for t in PRESENT if t != "gray_matter"):
        src = _read(tool, ".ps1").replace("\r\n", "\n")
        param = re.search(r"^param\(.*?\)$", src, re.S | re.M).group(0)
        parse = src[src.index("$WantGm = $true"):src.index("# Args da inoltrare")]
        f = tmp_path / f"{tool}.ps1"
        f.write_text(param + "\n" + parse + '\n"$Mode|$EmbedModel"', encoding="utf-8-sig")
        out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", f"& '{f}' {flags}"],
                             capture_output=True, text=True, timeout=60).stdout.strip()
        assert out == "standalone|" + ("m" if "EmbedModel" in flags else ""), f"{tool}: {out}"
