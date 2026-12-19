# Configuration — environment variables, config knobs, and data paths

> Single source of truth for every tunable across Neuron, Gray Matter, and NeuRAG.
> Values are verified against source code at the time of writing. The retrieval thresholds of
> Neuron (`NEURON_FACT_*` and similar) are tuned on the benches and live in `neuron/src/neuron/server.py`:
> they are for experiments, not for daily use.

## Environment variables

### Neuron

| Variable | Default | Where read | Purpose |
|---|---|---|---|
| `NS_GRAPHS_DIR` | per-user (see Data paths) | `config.py` | Override graph store location |
| `NEURON_SLUG` | `"neuron"` | `config.py` | Sub-directory name of the graph store under the suite folder (old installs used `neuron5`; they are moved on start) |
| `NS_EMBED_MODEL` | `"ibm-granite/granite-embedding-97m-multilingual-r2"` | `models.py` | Embedding model name (384-dim: mpnet's useful facts with less noise at MiniLM's memory; MiniLM-L12 is the light choice, 384; mpnet, 768, is no longer offered but a memory built with it keeps it). The dimension follows the model, and so do the similarity thresholds (`models.sim`/`gap`/`tuned`; an explicit `NEURON_*` value is taken as is). RAM of the Neuron worker: about 1.7 GB with mpnet (2 GB at start), 0.65 GB with MiniLM or granite. The installers default to granite on every PC (2026-12-10). Changing requires a full re-embed (`scripts/reembed.py`); an install keeps the model its memory was built with |
| `NS_EMBED_DIM` | `"384"` | `models.py` | Embedding vector dimension. Must match `NS_EMBED_MODEL` |
| `NS_CONSOLIDATE_AUTO` | `""` (off) | `server.py` | Enable auto-consolidation every N turns (`"1"`, `"true"`, `"yes"`, `"on"` to enable) |
| `NEURON_CONSOLIDATE_EVERY` | `20` | `server.py` | Turns between auto-consolidation runs |
| `NEURON_CONSOLIDATE_PROTECT_SALIENCE` | `8` | `server.py` | Salience threshold: nodes at or above are never merged |
| `NEURON_AUTO_SWITCH` | off | `server.py` | `1` brings back the automatic context switch on a guessed domain (never inside a project session) |
| `NEURON_INBOX_CONTEXT` | `"inbox"` | `server.py` | Where a session of no project writes; it reads every graph |
| `NEURON_USER_CONTEXT` | `"user"` | `server.py` | Graph of the habits and facts about the user, read from every context |
| `NEURON_CROSS_FACT_SIM` | `0.60` | `server.py` | A project's recall adds the closest fact of another project when its cosine alone reaches this; `0` turns it off |
| `NEURON_DEJAVU_MIN` | `0.60` | `server.py` | "Already seen": the cosine of the message to a fact's situation that shows the fact, while the message store holds fewer than 100 messages; `0` turns the channel off |
| `NEURON_DEJAVU_TAU` | `-0.056` | `server.py` | With 100 or more stored messages, the situation fires if cosine − crowding (its 20 nearest past messages) − 0.25 × crowding (its 20 nearest situations) reaches this |
| `NEURON_DEJAVU_MSG_STORE` | `1` | `server.py` | Keep the user's past messages as vectors only (never text) in `msgvecs_<dim>.f16`, for the crowding gate; `0` turns the store off |
| `NEURON_SITUATION_MAX_CHARS` | `200` | `models.py` | Cut for a fact's situation |
| `NEURON_USE_REPLY_SIM` | `0.60` | `server.py` | A shown fact counts as used in the reply (`used_reply`) when a reply line or sentence reaches this cosine to it; `0` keeps the word match only |
| `NEURON_OUTDATED_AFTER` | `3` | `server.py` | A `progress` fact with this many newer progress facts on one of its concepts is labelled outdated and goes after the current facts; `0` turns it off |
| `NEURON_TANGENTIAL_EXPIRY_TURNS` | `5` | `models.py` | Inactive turns before tangential links are pruned |
| `NEURON_SALIENCE_DECAY_THRESHOLD` | `5` | `models.py` | Inactive turns before salience starts decaying |
| `NEURON_SALIENCE_DECAY_AMOUNT` | `1` | `models.py` | Salience points removed per decay tick |
| `NEURON_HEBBIAN_COOLDOWN` | `2` | `models.py` | Min turns between co-activation counts on the same link |
| `NEURON_HEBBIAN_UPGRADE_MEDIUM` | `3` | `models.py` | Co-activation count to promote tangential to medium |
| `NEURON_HEBBIAN_UPGRADE_STRONG` | `8` | `models.py` | Co-activation count to promote medium to strong |
| `NEURON_DRIFT_COOLDOWN` | `5` | `models.py` | Min turns between forming/reinforcing the same drift link |
| `NEURON_DRIFT_EXPIRY_TURNS` | `3` | `models.py` | Inactive turns before a drift link is pruned |
| `NEURON_SLEEP_IDLE_SECONDS` | `1800` (30 min) | `models.py` | Idle seconds before sleep-mode activates on next load |
| `NEURON_EPISODES_PER_NODE` | `5` | `models.py` | Fallback only (no embedder): how many recent facts per top concept `pre_turn` looks at. Facts are never evicted: this limits what is read, not what is kept |
| `NEURON_EPISODE_MAX_CHARS` | `400` | `models.py` | The length a fact should stay under (told to the model in the `store_turn` schema) |
| `NEURON_FACT_MAX_CHARS` | `2000` | `models.py` | Safety cut: a fact longer than this is truncated and `store_turn` reports `fact_truncated` |
| `NEURON_MAX_NODES` | `1000` | `config.py` (`KNOBS`) | Evict lowest-salience nodes beyond this cap (100-5000; `neuron config set max_nodes N` or the control center) |
| `NEURON_USER` | `""` | `server.py` | Provenance tag for refs (`by` field in shared DB) |
| `TURSO_DATABASE_URL` | `""` | `db.py` | Remote Turso Cloud database URL |
| `TURSO_AUTH_TOKEN` | `""` | `db.py` | Remote Turso Cloud auth token |

### Gray Matter

| Variable | Default | Where read | Purpose |
|---|---|---|---|
| `GM_HOME` | `%LOCALAPPDATA%\Programs\GrayMatterEnvironment` (Windows; a suite in a former place, `%USERPROFILE%` or `%LOCALAPPDATA%`, is kept), `~/.local/share/GrayMatterEnvironment` (Linux/macOS) | `paths.py` | The **suite** folder. Gray Matter's own data is in its `graymatter/` (see [Data](DATA.md)) |
| `GM_INSTANCE` | (unset) | `ipcauth.py` | Windows: names a second daemon of the same user (its own IPC pipe). Set by `tools/isolated.py`; leave unset otherwise |
| `GM_NO_UPDATE_CHECK` | (unset) | session-start hook | `"1"` stops the daily update notice: once a day the first session sends one anonymous GET to this repo's public GitHub releases and names the installed tools that are behind, with their release page. Never downloads or installs |
| `GM_SEEN_WINDOW` | `300000` | `memhook.py` | Tokens of context after which a fact the model has already seen in the session may be recalled again, in its short form (Claude Code) |
| `GM_WITH_NEURAG` | (unset) | `server.py`, installers, hooks | `"1"` brings back the paused NeuRAG: installed, served and announced (`knowledge_query`) |
| `GM_PREWARM` | `"1"` if `prewarm` is True | `server.py` | Disable worker pre-warming at startup (`"0"` to skip) |
| `GM_NEURON_CLIENTS` | (auto-detected) | `executor.py` | Override path to Neuron client assets directory |
| `GM_GUI_PORT` | `9877` | `webgui.py` | Port of the control center's local page. Fixed, so its settings (physics, graph positions) survive a restart; a second window takes any free port |
| `GM_GUI_BROWSER` | (unset) | `webgui.py` | If set, open the control center in the system browser instead of its own window |
| `GM_GUI_NOBROWSER` | (unset) | `webgui.py` | In browser mode, do not open the browser (print the URL only) |
| `GM_GUI_DEBUG` | (unset) | `webgui.py` | Open the window with developer tools |
| `GM_GUI_SELFTEST` | (unset) | `webgui.py` | Close the window as soon as the page has loaded (testing; `GM_GUI_SELFTEST_TIMEOUT`, default 45 s) |
| `GM_TURSO_DATABASE_URL` | (empty) | `bridges.py` | Cloud tier for GM bridges — its OWN Turso DB (`gm_bridges`), never Neuron's/NeuRAG's |
| `GM_TURSO_AUTH_TOKEN` | falls back to `TURSO_AUTH_TOKEN` | `bridges.py` | Auth token for the bridges DB (can be the shared group token) |
| `GRAY_MATTER_BRIDGES` | `<GM_HOME>/graymatter/bridges.db` | `bridges.py` | Local bridges store path override (a legacy `.json` value migrates once to its `.db` sibling) |
| `GM_ENV_FILE` | `<GM_HOME>/graymatter/.env` | `_env.py` | Explicit path to the GM-level `.env` |
| `GM_NO_DOTENV` | (unset) | `_env.py` | If set, skip loading the GM-level `.env` |
| `GM_BRIDGE_TOKEN` / `NEURON_BRIDGE_TOKEN` / `NEURAG_BRIDGE_TOKEN` | (unset: one minted per run, printed at start, never saved) | `http_transport.py` | Bearer token every `/mcp` request of that bridge must carry, on any host — loopback included, since a tunnel reaches it from loopback (ADR-012 F1) |
| `GM_BRIDGE_ALLOW_OPEN` / `NEURON_…` / `NEURAG_…` | (unset) | `http_transport.py` | `1` serves that bridge WITHOUT auth, for connectors that cannot send a header. An explicit risk, never a default |

The GM daemon loads `<GM_HOME>/graymatter/.env` at startup (real env always wins; disabled
under pytest). Spawned workers inherit the daemon's environment, so this one
file can carry the whole trio's cloud credentials: `TURSO_*` (Neuron),
`NEURAG_TURSO_*` (NeuRAG), `GM_TURSO_*` (bridges) — three SEPARATE databases,
one optional shared group token. Two ways to fill it, both idempotent:
`gray-matter cloud setup` auto-provisions group/DBs/token — if the `turso` CLI
is missing it offers to install it (official installer; opt out with `--no-cli-install` / `GM_TURSO_CLI_INSTALL=0`,
manual guide printed on decline) — while `gray-matter cloud wire --neuron-url … --neurag-url …
--gm-url …` needs NO turso CLI — paste the URLs (and one token) from the Turso
dashboard; partial wiring is fine. The "Cloud group…" GUI panel exposes both.
`cloud status` reports each component's tier; `cloud teardown` unwires the env
vars without touching the cloud DBs.

### NeuRAG

| Variable | Default | Where read | Purpose |
|---|---|---|---|
| `NEURAG_EMBEDDER` | `"auto"` | `embedder.py` | Embedder selection: `auto` (fastembed if available), `fastembed` (strict), `null` (lexical only) |
| `NEURAG_EMBED_MODEL` | `"sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"` | `embedder.py` | Overrides FastEmbed model name |
| `NEURAG_TURSO_DATABASE_URL` | (empty) | `db.py` | Remote Turso Cloud database URL — NeuRAG's OWN DB (never Neuron's: they collide on `nodes`) |
| `NEURAG_TURSO_AUTH_TOKEN` | falls back to `TURSO_AUTH_TOKEN` | `db.py` | Auth token (can be the shared group token) |

## Gray Matter config knobs

Managed via `gray-matter config get|set|list`. Stored in `<suite>/graymatter/config.json`.

| Key | Default | Type | Purpose |
|---|---|---|---|
| `flash_min_gap` | `3` | int | Min pulses between flash events (anti-spam) |
| `cache_ttl_seconds` | `60` | float | Base TTL for the context cache |
| `cache_max_size` | `100` | int | LRU cap for the context cache |
| `prewarm` | `true` | bool | Pre-warm persistent workers at start |
| `heartbeat_interval` | `5.0` | float | Server liveness ping interval (seconds) |
| `idle_sleep_timeout` | `600.0` | float | Seconds of idle before servers are marked sleeping |

## NeuRAG config knobs

Managed via `neurag config get|set|list` (and, when Gray Matter is installed, from the control center — a dedicated **Settings card** renders each knob as a toggle/picker that saves on change; knobs self-describe via `settings.HELP`/`SUGGEST`). Stored in `~/.local/share/neurag/config.json`, a file **separate from `knowledge.db`** so a DB rebuild never touches settings. Works for every install, including NeuRAG standalone.

| Key | Default | Type | Purpose |
|---|---|---|---|

The cross-encoder rerank stage was removed in 2026-07: measured on the benchmark it left recall@5 unchanged, made the *concept* half of MRR worse (0.780 → 0.741) and cost 17x latency (397ms → 6815ms per query). The rule worth keeping: `recall@50 − recall@5` is the ceiling of any reranker, since it reorders and never retrieves — measure that before adding one back.

## Data paths

Everything lives under one suite folder: `%LOCALAPPDATA%\Programs\GrayMatterEnvironment\` on
Windows, the documented place of a program installed for one user (a suite in a former
place, `%USERPROFILE%` or `%LOCALAPPDATA%`, is kept), `~/.local/share/GrayMatterEnvironment/`
on Linux and macOS (`$XDG_DATA_HOME` if set).

| What | Where | Override |
|---|---|---|
| Neuron graphs | `<suite>/neuron/graphs/graph_<context>.db` | `NS_GRAPHS_DIR` |
| NeuRAG knowledge base | `<suite>/neurag/knowledge.db` (+ `config.json`) | — |
| Gray Matter (bridges, settings, manifest) | `<suite>/graymatter/` | `GM_HOME` |
| Daily backups | `<suite>/backups/` | `GM_BACKUP_KEEP` (days kept, `0` disables) |
| Projects → contexts | `<suite>/graymatter/projects.json`: `{"remotes": {"github.com/owner/repo": "ctx"}, "paths": {"X:/folder": "ctx"}, "no_project": "inbox"}`; or a `.neuron-project` file in the project root | — |

The full file list and the table schemas are in [Data](DATA.md).

## Storage tiers (degradation)

### Neuron

| Tier | Engine | Vector search | When |
|---|---|---|---|
| Remote Turso (cloud) | libsql-client | SQL `vector_distance_cos()` | `TURSO_DATABASE_URL` + `TURSO_AUTH_TOKEN` set, `libsql-client` installed |
| Local pyturso | pyturso | SQL `vector_distance_cos()` | pyturso installed, no cloud creds |
| SQLite fallback | sqlite3 | Python brute-force cosine | Neither pyturso nor cloud available |

Check current tier: `gray-matter gm-neuron status` shows `Engine: Turso (cloud)`, `Turso (local)`, or `SQLite`.

### NeuRAG

| Tier | Engine | Vector search | When |
|---|---|---|---|
| Local pyturso | pyturso | SQL `vector_distance_cos()` | pyturso installed |
| SQLite fallback | sqlite3 | Python brute-force cosine or TF-IDF | pyturso not available |

Check current tier: `gray-matter doctor` shows `NeuRAG vector tier DEGRADED` when on sqlite3.

## Version reference

At the time of writing (December 2026):

| Component | Version | Source |
|---|---|---|
| Neuron | 7.1.0 | `pyproject.toml` |
| Gray Matter | 1.12.0 | `__version__.py` |
| NeuRAG | 1.9.3 | `pyproject.toml` |
| MCP protocol | >=1.28.0,<2.0 | Neuron `pyproject.toml` |
| pyturso | ==0.8.3 | Neuron `pyproject.toml` (pinned) |
| fastembed | >=0.5.0,<1.0 | Neuron `pyproject.toml` |
