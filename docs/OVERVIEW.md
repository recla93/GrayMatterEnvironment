# Gray Matter Environment — overview

> Persistent memory for AI assistants, behind one MCP connector: Neuron remembers, Gray
> Matter connects it to your clients. NeuRAG, the knowledge base, is paused since 2026-12-02.

## What it is

Gray Matter is a **gateway/proxy** that sits between your AI client (Claude Desktop, Cursor, VS Code, OpenCode, Gemini CLI, Windsurf, etc.) and the memory:

- **Neuron** — persistent semantic memory. Typed facts (decisions, fixes, procedures, the user and their habits) indexed by a graph of concepts. A newer fact replaces an older one; unused concepts fade, facts do not.
- **NeuRAG** (paused: installed and served only with `GM_WITH_NEURAG=1`) — hierarchical knowledge base. A structured vault of chunked documents with vector search, organized in a godnode/fundamental/specialization tree. Features auto-ingest, AST-aware chunking, Turso auto-provision, and cross-linking.

The client connects to **one MCP server** (Gray Matter). GM discovers, manages, and proxies to Neuron and NeuRAG as worker subprocesses. You configure one entry.

## The goal

**The user never has to say the same thing twice.**

In a new chat or deep into a long one, the model gets what the user would otherwise repeat: the scope of the work,
bugs already met and how they were cured, procedures, technical notes, decisions and their reasons.

- **Keep it in the memory, not in the context.** A context full of everything costs tokens and blurs the model. The memory
  holds it all and hands over only what serves now.
- **What it hands over must be true today.** A fact that was replaced leads to the one in force.
- **It settles with use.** What proved useful in real work tunes what is shown next.
- **Usage data is the user's.** It is kept on their machine. Sharing it is their choice, never a default.

An infallible memory is the direction, not a promise. The measure is simple: how often the user had to repeat something
the memory already knew.

## When to use it

- You want your AI assistant to **remember** across sessions (not start cold every time)
- You work on the **same projects for days or weeks**, in many separate chats
- You use **more than one client** and want them to share what they learned

When it is not worth it: [Guided use](../GuidedUse.md#when-it-helps-and-when-it-does-not).

## How it fits together

```
AI Client (Claude Desktop, Cursor, VS Code, OpenCode, ...)
    |
    | stdio (MCP protocol)
    v
Gray Matter (gateway/orchestrator)
    |
    +-- Neuron (semantic memory)     -- persistent worker subprocess
    +-- NeuRAG (knowledge base)      -- persistent worker subprocess
```

The gateway pattern means:
- One MCP server entry in your client config
- One process to launch
- Automatic sub-server discovery (Neuron and NeuRAG are detected via `importlib`)
- Persistent workers keep expensive models (fastembed) warm
- **Cross-store bridges** link Neuron concepts to NeuRAG nodes (Hebbian promotion/decay)
- **Context cache** (TTL + LRU) with targeted invalidation speeds up repeated queries
- **Semantic flashes** surface lateral associations every N turns
- **Catalog** introspects argparse from each tool — new CLI commands appear in the GUI automatically
- **GME registry** tracks health across multiple venvs for multi-tool installs
- **Desktop shortcuts** (cross-platform: .lnk/.command/.desktop) for one-click access

## Quick start

### One-click installer (recommended)

**Windows** — double-click `install.cmd`:
```powershell
.\install.ps1
```

**macOS / Linux**:
```sh
sh install.sh
```

### Verify

```bash
gray-matter doctor                              # health snapshot
gray-matter status                              # registered servers with tool lists
```

### Use from your AI client

```
pre_turn(topic="your topic")                    # what the memory holds; the hooks do it at every message
```

### Or standalone

```bash
# Neuron only, from a checkout of its repository
sh install.sh --no-gm       # Windows: .\install.ps1 --no-gm
```

## Projects

| Project | Role | Version | License |
|---|---|---|---|
| Gray Matter | Gateway/orchestrator | 1.12.0 | PolyForm NC 1.0.0 or Internal Use 1.0.0 |
| Neuron | Semantic memory | 7.1.0 | PolyForm NC 1.0.0 or Internal Use 1.0.0 |
| NeuRAG | Knowledge base (paused) | 1.9.3 | PolyForm NC 1.0.0 or Internal Use 1.0.0 |

## Documentation map

### Suite-level
| Document | What it covers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the three projects fit together |
| [INSTALL.md](INSTALL.md) | Installation for humans and AI agents |
| [GETTING-STARTED.md](GETTING-STARTED.md) | End-to-end tutorial (10 min) |
| [TOOLS.md](TOOLS.md) | Complete MCP tool reference |
| [CLI.md](CLI.md) | All command-line commands |
| [CONFIGURATION.md](CONFIGURATION.md) | Environment variables and config knobs |
| [DATA.md](DATA.md) | Database schemas and storage paths |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Common issues and fixes |
| [TECHNOLOGY.md](TECHNOLOGY.md) | Technology choices: why each tool was picked |
| [EVOLUTION.md](EVOLUTION.md) | How the project got here, era by era |
| [PROCESS.md](PROCESS.md) | How the team works, lessons learned |

### Per-project
| Project | Docs |
|---|---|
| Neuron | [README](../neuron/README.md) • [INSTALL-AI](../neuron/INSTALL-AI.md) |
| NeuRAG | [README](../neurag/README.md) • [INSTALL-AI](../neurag/INSTALL-AI.md) • [DOCTOOLUPDATE](../neurag/DOCTOOLUPDATE.md) |
| Gray Matter | [README](../gray_matter/README.md) • [INSTALL-AI](../gray_matter/INSTALL-AI.md) |

---

## Next steps

- [Installation](INSTALL.md) — get it running
- [Getting started](GETTING-STARTED.md) — end-to-end tutorial (10 min)
- [Architecture](ARCHITECTURE.md) — understand the internals
- [Technology choices](TECHNOLOGY.md) — why each tool was picked
