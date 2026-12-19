# ENVIRONMENT — working on the suite

> The rules for developing here that a new session would otherwise rediscover.
> Each one cost at least one wrong result before it was written down.

---

## 1. Tests

Three suites, three processes. From the root of this checkout:

```
python -m pytest neuron/tests -q
python -m pytest gray_matter/tests -q
python -m pytest neurag/tests -q
```

One process for all three fails: `neuron/tests/_mockdeps.py` injects fake
`mcp`/`fastembed` modules that leak into the other suites. The root
`conftest.py` refuses a cross-suite run and prints the three lines above.

**The interpreter must import this checkout.** The three projects are installed
editable (`pip install -e`) into the interpreter that runs the tests. Check it:

```
python -c "import neuron, neurag, gray_matter; print(neuron.__file__)"
```

It must print a path inside this checkout. The MCP server's own venv does not
qualify: it holds a copy of the last install, and it has no pytest.

**A subprocess imports the installed package, not the tree.** A test that
starts `python -c ...` must pass `PYTHONPATH` pointing at the source under
test. Without it, in a worktree, it tests whatever the editable install points
at (`neuron/tests/test_embedding_normalized.py` does it right).

## 2. Line endings

LF everywhere, CRLF for `.ps1`, `.cmd` and `.bat`. `.gitattributes` enforces it
at `git add`, and `test_installer_parity.py` checks the installers on disk.

- On Windows, Python's `write_text` writes CRLF. Pass `newline="\n"`.
- A working copy can turn LF without git noticing: the normalized content is
  identical, so `git status` is clean while the test fails. Delete the file and
  `git checkout -- <file>` to get it back with the right endings.

## 3. Manual checks that do not touch your real setup

| Guard | Why |
|---|---|
| `NEURON_NO_DOTENV=1` | A `.env` with `TURSO_DATABASE_URL` sends any ad-hoc `import neuron` to the shared cloud DB. pytest already skips it; scripts do not. |
| `NS_GRAPHS_DIR=<tmp dir>` | Neuron's graphs go there instead of your memory. |
| `NEURAG_HOME=<tmp dir>` | Same for the NeuRAG vault. |
| `GM_NO_CLIENT_REGISTER=1` | Installers do everything except write the MCP client configs. Isolating `LOCALAPPDATA` is not enough: the configs live in `%APPDATA%`, `~/.claude.json` and `~/.codex`. |

`installer.py`, `uninstaller.py` and `executor.py` touch live processes, client
configs and the disk. Their tests use temp dirs; a real run happens only
locally, with the guards above.

## 4. A code change does not reach the server you are using

The MCP server runs from the suite's venv, a copy made at install time. After a
change, reinstall — the GUI "Ripara" button, or `install.ps1 -Force` — and
restart the client: the workers keep the old code in memory until they restart.

### Reinstalling the live suite from a terminal

Since 2026-12-19 the default suite is `%LOCALAPPDATA%\Programs\GrayMatterEnvironment`:
no `GM_HOME` is needed, and the installer runs from inside Claude Desktop too. What
still matters:

- **A suite in a former default place** (`%USERPROFILE%`, then `%LOCALAPPDATA%`) is used
  while the new place does not exist (a venv cannot move).
- **Claude Desktop is an MSIX app.** A new folder made directly in `%LOCALAPPDATA%` by
  anything it launches lands in `Packages\Claude_...\LocalCache`, where nobody else sees
  it. A folder inside `Programs`, or one that really exists, is written for real (probed
  2026-12-19). The installer checks the suite folder on the disk, has a process outside
  the app make it when it was diverted, and stops if that did not help.
- **`GM_YES=1`**, so nothing waits on a prompt nobody can answer.
- **No `-EmbedModel`** on a reinstall: without it the installer keeps the model
  the memory was built with; an explicit one wins and switches the vector space.

```powershell
$suite = "<suite folder>"     # new installs: $env:LOCALAPPDATA\Programs\GrayMatterEnvironment
$repo  = "<this repo>"
$log   = "$suite\install-$(Get-Date -Format yyyy-MM-dd).log"
$cmd   = "powershell -NoProfile -ExecutionPolicy Bypass -Command `"" +
         "`$env:GM_HOME='$suite'; `$env:GM_YES='1'; " +
         "& '$repo\gray_matter\install.ps1' -Force -Client detected " +
         "*> '$log'`""
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd }
```

The process runs detached: the install succeeded only when the log ends with
`INSTALL COMPLETE`. The install stops the clients' memory connection, so
restart them afterwards. Never run tests with `GM_HOME`, `NS_GRAPHS_DIR` or
`NEURAG_HOME` pointing at the live suite.

### Integrity around every live update (mandatory)

Before installing, copy the graphs; after, check against the copy. Run both with
the suite's python from outside the repo (`-I`), so the installed code is what runs:

```powershell
$suite = "<suite folder>"
& "$suite\graymatter\.venv\Scripts\python.exe" -I tools\integrity.py snapshot
# ... install, stop the workers ...
& "$suite\graymatter\.venv\Scripts\python.exe" -I tools\integrity.py check
```

`check` is read-only on the live suite. It fails on: an installed file that
differs from the repo, a Neuron worker older than the install (old code in
memory), a graph whose quick_check fails or that LOST a fact since the
snapshot, a torn message-store record, a traceback or "skipped" warning in
`daemon.log`, a deployed hook copy that differs from the repo. A failure after
an install: restore the snapshot folder into `neuron\graphs` with the workers
stopped. A code review of the change stays a separate step.

## 5. Who depends on what you change

Before renaming, removing or hiding a tool, an option, an env var or a shipped
file, ask the repo who uses it:

```
python tools/deps.py <name> [<name> ...]
```

It reads the tree every time (nothing stored to go stale) and groups the hits
by code, hooks, tests, scripts, docs and history. Strings, docs and copies are
what the tests cannot see: on 2026-11-14 a removed tool was still described in
three docs and one hook text existed in six copies. `python tools/deps.py
--check` runs in the gate: twin files of `neurag/clients` and
`neuron/src/neuron/clients` must be identical, guidance the model reads may
only name the four tools of the I/O contract, and names removed on purpose
(`work/design/PARCHEGGIO.md`, list `GONE` in the script) must not come back.

## 6. Where to commit, how to release

Commit here, never on the three mirrors: they receive only `mirror.yml`. The
flow and the release tags are in the README, section "Development";
the per-release checklist for Neuron is in `neuron/docs/RELEASING.md`.
