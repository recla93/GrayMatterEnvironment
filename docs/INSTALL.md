# Installation

> How to install Gray Matter + Neuron: one installer, one MCP connector.
> NeuRAG is **paused** since 2026-12-02 and is not installed unless you set
> `GM_WITH_NEURAG=1`. For per-project detail see
> [`neuron/INSTALL.md`](../neuron/INSTALL.md).

## Prerequisites

- **Python 3.10+** (3.12 recommended). The installer can bootstrap it for you on
  Windows (winget), macOS (Homebrew), Debian/Ubuntu (apt) and Fedora (dnf) with
  your consent.
- An MCP client: Claude Desktop, Cursor, VS Code, OpenCode, Gemini CLI, Windsurf.
- **RAM:** about **1 GB** with the default model (Granite R2): Neuron's worker 0.86 GB
  (0.90 at its peak), the daemon 0.07, each connected AI client 0.06. Measured 2026-12-18 on
  Windows 11, on a live memory of about 2,000 facts. The
  paused NeuRAG adds 0.70 (measured 2026-11-28).
- **Disk:** 370 MB for the default model, downloaded once; 220 MB for MiniLM.
- **Latency per message**, default model, CPU, about 2,000 facts: the recall takes **~290 ms** median,
  **~420 ms** p95, 1.4 s at worst (2,092 real messages, warm, `tools/replay.py`, 2026-12-18), plus
  **~120 ms** to start the hook process (2026-12-06). Windows 11, 12 threads.
- No compiler needed: `pyturso` installs from prebuilt wheels vendored in
  `neuron/vendor/` (`--find-links`), so nothing builds from source.

## 1. One-click installer (recommended)

The full-suite installer lives in the `gray_matter` folder and installs Gray
Matter plus Neuron into **one shared
venv**, registers them in your MCP clients, and opens the control center.

| Where you got it | Windows | macOS / Linux |
|---|---|---|
| The `gray-matter` release download | double-click `install.cmd` | double-click `install.command`, or `sh install.sh` |
| This repository (`GrayMatterEnvironment`) | double-click `gray_matter\install.cmd` | `sh gray_matter/install.sh` |

From a terminal in this repository:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\gray_matter\install.ps1
```

```sh
sh gray_matter/install.sh          # add --yes for CI / scripted installs
```

What it does:
1. Finds/bootstraps Python 3.10+ (winget on Windows, brew/apt on Linux/macOS)
2. Creates one shared venv
3. Installs GM + bundled Neuron, and NeuRAG only with `GM_WITH_NEURAG=1` (pyturso wheels from `neuron/vendor/`, fastembed best-effort)
4. `gray-matter install` — registers ONLY the gateway in every detected MCP client
   with `.bak` backups, deploys session hooks, writes manifest
5. Desktop GUI shortcut → opens the control center

## 2. Verify

```sh
gray-matter doctor                              # health snapshot
gray-matter status                              # registered servers with tool lists
gray-matter stats                               # cache hit rate, flashes, bridges, latency
```

Then check the memory itself:

```sh
gray-matter gm-neuron status                    # the engine, the concepts, the active context
```

Your AI client sees three tools: `pre_turn`, `store_turn`, `switch_context`.

## 3. Individual repos (standalone mode)

Each project is also available as a standalone repo with its own installer:

| You downloaded | Double-click | You get |
|---|---|---|
| **gray_matter** (full suite) | `install.cmd` / `install.command` | GM + bundled Neuron; NeuRAG with `GM_WITH_NEURAG=1` |
| **Neuron** | `install.cmd` / `install.command` | Mode selector → Full suite or Solo Neuron |
| **neurag** | — | Paused: its installer stops with a notice unless `GM_WITH_NEURAG=1` |

Running a standalone installer shows a **mode selector**:

```
  Installation mode:
    [F] Full suite — GM + Neuron (recommended; NeuRAG: GM_WITH_NEURAG=1)
    [N] Solo Neuron — standalone (registers directly in clients)
    [D] Details — what you lose without GM

  Choice [F]:
```

Press **Enter** for the default (Full suite). Choose **N** for standalone mode —
the tool installs in its own venv and registers itself directly in MCP clients.
Without GM you lose only the cross-store links (bridges) and the neighbor
auto-surface; you keep memory, knowledge and every native stimulus.

Headless / CI: pass `--no-gm` or set `GM_OPTIN=0` to skip the selector and
install standalone. If GM cannot be obtained (offline), the installer degrades
to standalone instead of exiting.

## 4. pip (source checkout)

```sh
git clone https://github.com/recla93/GrayMatterEnvironment.git
cd GrayMatterEnvironment

# Gray Matter + Neuron:
pip install -e gray_matter -e neuron

# Or individually:
pip install -e neuron                            # Neuron only
pip install -e neurag                            # NeuRAG only
pip install -e neurag"[semantic,cloud]"          # NeuRAG with optional deps
pip install -e gray_matter -e gray_matter"[dev,cloud,rag,gui]"  # Gray Matter only
```

### Windows (pyturso)

On Windows, point pip at the vendored pyturso wheels:

```sh
pip install --find-links neuron/vendor -e gray_matter -e neuron
```

### Register the gateway

```sh
gray-matter install --dry-run                    # preview: what would happen
gray-matter install                             # idempotent, .bak backups, manifest
```

`install` registers only `gray-matter` in your MCP clients and evicts standalone
Neuron/NeuRAG entries (backups saved as `.bak`).

## 5. Upgrade

Close your AI clients first: the installer stops every process of the shared
venv before pip writes (a loaded `.pyd` cannot be replaced on Windows). That
includes the control center: if it was open, it shows a banner saying it lost its
server — close it and open it again after the install. Then
re-run the one-click installer (step 1). What happens depends on what it finds:

| Installed | Behaviour |
|---|---|
| nothing | first install: asks embedding model and clients |
| a different version | **upgrade**: plain `pip install`, no questions, one line "X is installed; this source is Y - upgrading" |
| the same version | menu — `[R]einstall` `[D]eps` `[C]lean` `[W]ipe` `[S]kip`; each entry shows the flag that reproduces it (`-Force`, `-Clear`) and the pip command it runs |

Data, settings and client registrations are kept in every branch. The
embedding model is asked only when none is saved yet (override: `-EmbedModel` on
Windows, `GM_EMBED_MODEL` on macOS and Linux). `install.ps1 -Force` is `[R]` without the menu.

Then `gray-matter doctor`: the `versions` line must be green (label and code
agree for all three packages) and `processes` too (daemon newer than the code).

## 6. Uninstall

```sh
gray-matter uninstall                            # app only: venv, deps, client de-registration
gray-matter uninstall --dry-run                  # preview a full wipe, change nothing
gray-matter uninstall --purge-data --yes         # also memory graph + NeuRAG vault + .env secrets
```

Interactive mode: asks BEFORE touching memory. Memory (graph, vault, bridges) is
never deleted without `--purge-data`.

## 7. Troubleshooting

- **`pip` tries to compile pyturso / "Microsoft Visual C++ required" (Windows):**
  you skipped the vendored wheels. Re-run with `--find-links neuron/vendor`.
- **`pyturso` wheel doesn't match my Python:** the vendored abi3 wheel covers
  Python 3.10–3.14 on `win_amd64`. Use one of those, or install on Linux/macOS
  where PyPI serves matching wheels.
- **`ModuleNotFoundError: fastembed` / `mcp`:** the venv is incomplete — re-run
  the installer, or `pip install -e .` in each repo.
- **The client doesn't see the tools:** confirm the daemon is up
  (`gray-matter status`) and that the client was restarted after registration.
- **Turso auto-install fails:** NeuRAG tries to install pyturso automatically from
  bundled wheels. If it fails, it degrades to sqlite3. Check `knowledge_status`
  for engine info. Set `NEURAG_REQUIRE_TURSO=0` to skip auto-install.

## 8. Environment variables

Nothing has to be set. Every variable, with its default: [Configuration](CONFIGURATION.md).

---

## Next steps

- [Getting started](GETTING-STARTED.md) — end-to-end tutorial (10 min)
- [Guided use](../GuidedUse.md) — when Neuron helps, and when it does not
- [Configuration](CONFIGURATION.md) — environment variables and tiers
- [Troubleshooting](TROUBLESHOOTING.md) — symptom → diagnosis → fix
