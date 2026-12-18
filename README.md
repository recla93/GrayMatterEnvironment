# Gray Matter Environment

<div align="center">
<img src="neuron/assets/neuron-logo.png" alt="Neuron logo" width="360">
<br>
<a href="https://github.com/recla93/GrayMatterEnvironment/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/recla93/GrayMatterEnvironment/actions/workflows/ci.yml/badge.svg"></a>
<a href="https://github.com/recla93/GrayMatterEnvironment/actions/workflows/standalone.yml"><img alt="Standalone" src="https://github.com/recla93/GrayMatterEnvironment/actions/workflows/standalone.yml/badge.svg"></a>
<img alt="python" src="https://img.shields.io/badge/python-3.10+-green?style=flat-square">
<img alt="license" src="https://img.shields.io/badge/license-PolyForm%20NC%20or%20Internal%20Use-blue?style=flat-square">
</div>

The home of **Neuron**, persistent memory for anyone who works with AI, and of
**Gray Matter**, the orchestrator that serves it to your clients from one access point.

**This is the umbrella repo — the whole suite in one tree.** The three projects
also live on their own, and you can install any of them from there. What you
cannot do is develop them there: see [Where the code lives](#where-the-code-lives).

> **AI agent asked to install this?** Read [gray_matter/INSTALL-AI.md](gray_matter/INSTALL-AI.md)
> first. Ask the user which combination they want (Neuron + GM, the default, or
> Neuron alone) before running any installer. NeuRAG is paused for now.

---

## What is here?

**Neuron** is the product: a **Model Context Protocol (MCP)** memory that gives AI
agents **persistent memory** across conversations. **Gray Matter** is the orchestrator: one access
point that connects Neuron, and any module added later, to every client, with the memory
hooks and the control center. Installing Neuron installs Gray Matter by default.

| Component | Version | Role | Learns? |
|---|---|---|---|
| [**Neuron**](neuron/) | [![Neuron](https://img.shields.io/badge/v7.1.0-7c8cff?style=flat-square)](neuron/) | Semantic memory of typed facts (decisions, fixes, ideas, the user and their habits), indexed by a concept graph — salience, trust, decay | Yes |
| [**NeuRAG**](neurag/) | [![NeuRAG](https://img.shields.io/badge/v1.9.3-7c8cff?style=flat-square)](neurag/) | **Paused** (2026-12-02): not installed for now. Hierarchical knowledge base of your documents — dated chunks, auto-ingest, history archive | No — permanent vault |
| [**Gray Matter**](gray_matter/) | [![Gray Matter](https://img.shields.io/badge/v1.12.0-7c8cff?style=flat-square)](gray_matter/) | Gateway/orchestrator — routes, caches, bridges, memory hooks, control center | Bridges only |

**Model:** MCP clients register ONLY `gray-matter` (the gateway). Neuron runs
as a GM-managed worker, and can also run standalone. NeuRAG is paused: the
models did not use it and its worker cost ~700 MB; the code stays here, and the
installers neither offer nor install it until it earns its place again.

---

## Where the code lives

Four repositories, one source of truth.

| Repo | What it is | Write to it? |
|---|---|---|
| **GrayMatterEnvironment** (here) | The suite: the three projects, the docs, the pipelines | **Yes — this is where you commit** |
| [Neuron](https://github.com/recla93/Neuron) | Neuron alone, installable on its own | No — projection |
| [NeuRAG](https://github.com/recla93/NeuRAG) | NeuRAG alone, installable on its own | No — projection |
| [gray-matter](https://github.com/recla93/gray-matter) | The gateway alone | No — projection |

The three are not copies kept in step by hand: `git subtree split` extracts each
folder from this tree as its own history and pushes it there — a plain
fast-forward, same commits, same SHAs, same tags. A commit that touches two
projects splits itself, and only the relevant half reaches each one.

**So: install from wherever you like, but open pull requests here.** The three
mirrors run no CI of their own and their `main` accepts nothing but the mirror
job — a PR opened there would sit unbuilt.

Why an umbrella and not "Gray Matter with the others inside": Neuron and NeuRAG
must work with no gateway present, and a gateway that contains them makes that
contract impossible to keep honest. `standalone.yml` installs each peer alone,
in a venv where importing `gray_matter` is an error, and imports every product
module one by one. That job is the contract.

---

## Quickstart

> **Just installed?** Read **[GuidedUse.md](GuidedUse.md)** — it is the guide for
> the half hour after the install, written for someone who wants to know what to
> actually *do*.

### Option A — One-click installer (recommended)

Every project carries its own click-and-go installer, **inside its folder** —
there is no installer at the workspace root. Whichever one you start from, you
end up with the same result: Python bootstrapped if missing, one shared venv,
the gateway registered in your MCP clients, hooks deployed, and a **Gray Matter
GUI** shortcut on the Desktop.

| Platform | Action |
|---|---|
| **Windows** | Double-click **`gray_matter\install.cmd`** (or `.\install.ps1` from a terminal) |
| **macOS** | Double-click **`gray_matter/install.command`** (or `sh install.sh` from a terminal) |
| **Linux** | `sh gray_matter/install.sh` from a terminal |

Start from `gray_matter/` to get the whole suite: its installer picks up
`neuron/` sitting next to it and installs both into one venv. NeuRAG is paused:
it is left out unless you set `GM_WITH_NEURAG=1`.

No Python? The installer bootstraps it (winget on Windows, brew/apt on Linux/macOS).
Pre-built `pyturso` wheels are bundled — no C/Rust compiler needed.

### Option B — Starting from one project

Each project is also a standalone repo with the same installer:

| You start from | Double-click | You get |
|---|---|---|
| **gray_matter** | `install.cmd` / `install.command` | GM + Neuron; NeuRAG, the add-on for project documents, with `GM_WITH_NEURAG=1` |
| **neuron** | `install.cmd` / `install.command` | Mode selector → Full suite or Solo Neuron |
| **neurag** | — | Paused: its installer stops with a notice unless `GM_WITH_NEURAG=1` |

Neuron bootstraps Gray Matter itself when it isn't already there,
so the gateway is never the piece you have to remember to install. Every path:
Python bootstrapped if missing, **mode selector** (Enter = Full suite), one
shared venv, gateway registered, hooks deployed.

### Option C — pip (source checkout)

```bash
git clone https://github.com/recla93/GrayMatterEnvironment.git
cd GrayMatterEnvironment

# Gray Matter + Neuron:
pip install -e gray_matter -e neuron

# Or individually:
pip install -e neuron -e neuron"[dev]"          # Neuron only
pip install -e neurag -e neurag"[semantic,cloud]" # NeuRAG only
pip install -e gray_matter -e gray_matter"[dev,cloud,rag,gui]" # Gray Matter only
```

### Verify

```bash
gray-matter doctor    # health snapshot: wiring + servers, workers, cache, bridges
gray-matter status    # registered servers with tool lists
gray-matter stats     # cache hit rate, flashes, bridges, latency
```

---

## How it works

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Your AI Client                               │
│  (Claude Desktop, Cursor, OpenCode, Gemini CLI, Windsurf, etc.)    │
│                                                                     │
│  Sees:  pre_turn · store_turn · switch_context                      │
│  Hooks: recall before each message, save check after each reply     │
└─────────────────────────────┬───────────────────────────────────────┘
                              │ stdio / HTTP
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Gray Matter (Gateway)                             │
│                                                                     │
│  Passes the calls to Neuron's worker, which stays warm              │
│  Explicit use (GM_TOOLS=all): gray_matter_pulse joins memory,       │
│  knowledge, bridges and flashes in one call                         │
└───────────────┬─────────────────────────────┬───────────────────────┘
                │ managed worker              │ managed worker
                ▼                             ▼
┌───────────────────────┐       ┌───────────────────────────────────┐
│       Neuron          │       │           NeuRAG (paused)         │
│                       │       │                                   │
│  Memory of facts:     │       │  Knowledge base:                  │
│  • 384-dim vectors    │       │  • Hierarchical nodes             │
│  • Typed facts        │◄─────►│  • AST-aware chunking             │
│  • Concept graph      │       │  • Auto-ingest pipeline           │
│  • Semantic flashes   │       │  • Turso auto-provision           │
│                       │       │  • Cross-linking                  │
└───────────────────────┘       └───────────────────────────────────┘
        │                               │
        └───────────┬───────────────────┘
                    ▼
            ┌───────────────┐
            │  Turso (SQL)  │
            │  Native vectors│
            │  sqlite3 fallback│
            └───────────────┘
```

---

## Key features

### For users
- **One-click install** — no Python knowledge required
- **Gray Matter GUI** — wizard, Install/Repair, Test, Preferences, Turso, Folders
- **Persistent memory** — your AI remembers across conversations
- **Nothing to configure** — a local database in one folder; the cloud is optional

### For developers
- **Modular architecture** — Neuron alone, or behind the gateway
- **MCP protocol** — standard interface for AI clients
- **Rich CLI** — 25+ commands for management, diagnostics, and repair
- **Self-checks** — deterministic tests without model downloads
- **Cross-platform** — Windows, macOS, Linux with platform-specific bootstrapping

---

## Projects in depth

### [Neuron](neuron/) — Semantic Memory

Neuron is the **living memory** of the system. It tracks what you discuss, builds
a semantic graph, and injects the most relevant connections before each response.

- **384-dim vector embeddings** (FastEmbed/BERT) for semantic search
- **Typed facts** — recalled by meaning and by the concepts a message names; a newer fact replaces an older one
- **Salience, trust, decay** — for the concepts of the graph, not for the facts
- **Measured** — [benchmarks and their limits](neuron/README.md#-benchmarks), vector search alone included
- **Semantic flashes** — lateral associations that simulate analogical thinking
- **Hebbian links** — connections that strengthen when used together

### [NeuRAG](neurag/) — Knowledge Base

**Paused since 2026-12-02**, not installed by default. NeuRAG is the **permanent vault**. Unlike Neuron, facts never decay — it's a
reference library, not a living memory.

- **Hierarchical structure** — godnode → fundamental → specialization → chunks
- **AST-aware chunking** — understands code structure (Python, Kotlin, Java, TS/JS)
- **Auto-ingest** — scan a folder, auto-create nodes, chunk, embed, link
- **Turso auto-provision** — installs pyturso from bundled wheels if missing
- **Cross-linking** — tag-based and source-based links enrich search results
- **Cloud support** — separate Turso Cloud database via `NEURAG_TURSO_*` env vars

### [Gray Matter](gray_matter/) — Gateway/Orchestrator

Gray Matter is the **brain** that ties everything together. Clients see only GM;
it manages Neuron and NeuRAG as internal workers.

- **Unified pulse** — `gray_matter_pulse(topic)` merges memory + knowledge + flash
- **Context cache** — TTL + LRU with targeted invalidation
- **Cross-store bridges** — connects Neuron concepts to NeuRAG knowledge
- **Gateway model** — one entry point, evicts standalone registrations
- **GUI control center** — web-based wizard with Install/Repair/Test/Prefs
- **CLI** — 25+ commands for every operation

---

## Documentation

### Suite-level
| Doc | What's in it |
|---|---|
| **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** | How the three projects fit together |
| **[INSTALLER-UX.md](INSTALLER-UX.md)** | Full installer/uninstaller spec (SSOT) |
| **[ENVIRONMENT.md](ENVIRONMENT.md)** | Dev environment rules |

### User docs
| Where | What's in it |
|---|---|
| **[GuidedUse.md](GuidedUse.md)** | **Start here after installing.** "Wow, I've got a brain: now what?" — the first half hour: when the memory helps and when it does not, how to check it, how to correct it |
| **[docs/](docs/)** | Getting started, CLI, tools, configuration, data, troubleshooting |

### Working material
Audits, plans, design records and past handoffs live in **[work/](work/)** —
kept apart from the docs above because they describe a *moment*, not the current
state. Newest first in [work/history/](work/history/). See
[work/README.md](work/README.md) for what belongs where.

### Per-project
| Project | Docs |
|---|---|
| **Neuron** | [README](neuron/README.md) • [INSTALL-AI.md](neuron/INSTALL-AI.md) • [INSTALL.md](neuron/INSTALL.md) |
| **NeuRAG** | [README](neurag/README.md) • [INSTALL-AI.md](neurag/INSTALL-AI.md) • [DOCTOOLUPDATE.md](neurag/DOCTOOLUPDATE.md) • [DESIGN-CROSSLINKS.md](neurag/DESIGN-CROSSLINKS.md) |
| **Gray Matter** | [README](gray_matter/README.md) • [INSTALL-AI.md](gray_matter/INSTALL-AI.md) |

---

## Development

```bash
# Run all tests — one suite per process, and that is NOT optional:
# neuron/tests injects fake mcp/fastembed modules into sys.modules at import
# time, and neurag.db reads TURSO_AVAILABLE at ITS import time. Sharing one
# process leaks the fakes across repos (~25 spurious failures). See pytest.ini.
python -m pytest neuron/tests -q
python -m pytest gray_matter/tests -q
python -m pytest neurag/tests -q

# Isolated store for experiments
NEURON_NO_DOTENV=1 NS_GRAPHS_DIR=/tmp/neuron-test

# Self-checks (no install needed)
python neurag/selfcheck.py           # NeuRAG deterministics
python gray_matter/selfcheck.py      # Gray Matter deterministics
```

### The flow

1. Branch here, one branch for the whole change even when it spans two projects.
2. `ci.yml` runs the three suites, one job per project — separate processes, for
   the reason in `pytest.ini`. `standalone.yml` runs each peer without the
   gateway.
3. Merge into `main`. `mirror.yml` splits the tree and fast-forwards the three
   public repos.
4. Release by tagging **here**, with the prefix matching the subtree folder
   name: `neuron-v7.1.0`, `neurag-v1.9.3`, `gray_matter-v1.12.0`. A bare `v*`
   would fire all three at once, and a prefix that is not the folder name is
   how a tag gets published and never mirrored — `release-gm.yml` once fired on
   `gm-v*` while the mirror looked for `gray_matter-v*`. The mirror renames the
   tag on the way out, so `neuron-v7.1.0` lands on Neuron as `v7.1.0`, and
   then publishes the same Release there (wheels attached, notes generated
   from the mirror's history) — the tag alone left that repo's Releases page
   frozen on the last hand-made release while the tags moved on.

A version bump touches five files per project: `pyproject.toml`, `__init__.py`,
the README badge, `CHANGELOG.md`, and the vendored Gray Matter wheel in the
peers (`_gm_vendor/`) — plus `GM_VERSION` in the peers' installers, which the
release workflow refuses to let drift.

`block_gm.py` at the root makes `gray_matter` unimportable on any tree: it is
the local way to run what `standalone.yml` runs, without building a clean venv.

---

## Environment variables

Nothing has to be set. The full list, with defaults: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

---

## License

PolyForm Noncommercial License 1.0.0 **or** PolyForm Internal Use License 1.0.0, at
your choice. Noncommercial covers personal, educational and noncommercial use;
Internal Use covers your company's internal business operations. Under Noncommercial
you may also share copies and changes, for noncommercial purposes; Internal Use does
not allow distribution. Neither covers commercial products built on the suite: those
need a separate license.

See individual project `LICENSE` files for details.

---

## Support

- **Issues:** [GitHub Issues](https://github.com/recla93/GrayMatterEnvironment/issues) — here, not on the mirrors
- **Docs:** See per-project documentation above
- **AI agents:** Each project has `INSTALL-AI.md` for automated setup
