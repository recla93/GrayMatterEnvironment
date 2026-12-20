# Changelog — Gray Matter

## Unreleased
- Removed dead code: the negative-shadow judge `bench/negshadow.py` (V8 closed), the worker's
  `GM_WORKER_FRESH_TTL` (read by nothing), `clients._pick`, `Manifest.remove_component`.
- **Fixed: a daily backup written with errors no longer counts as done.** The day folder carries
  `_INCOMPLETE.txt` with the errors, and the daemon retries it at most once an hour. A forced
  backup (`gray-matter backup --force`) with errors keeps the complete copy of the day.
- **Fixed: removing data answers "not done" when a file stayed on disk**, a locked one, with how
  many are left. Before, it answered ok.
- **Fixed: the `.bak` of a client's config is its original**, written once. A second install
  overwrote it with a config that already had our entries. A failed write is rolled back to the
  file as it was a moment before. The same holds for the hooks' configs and the cloud `.env`.
- **Fixed: unused bridges fade by elapsed time**, one weight a week after a week unused. They
  lost one weight at every idle period of the daemon: a weight-5 bridge was gone in five.
- **New control center.** A dark, steel-like look with the tools in the top bar: a click on one
  opens the menu of its commands. The commands are cards with a name and an icon, grouped by
  what they are for; one opens in a panel at the side, with its exact line. The console stays
  closed until a command runs. Every colour sits in one block of `webgui.html`.
- **The graph has its own engine**, written in the page: 2,600 nodes move at about 13 ms a step
  and it stops when the layout is at rest. It opens on the active context, the knowledge base
  and the bridges; the rest is one click away and the choice is remembered. The side menu
  closes. `vis-network.min.js` (689 KB) left the package.
- **The graph data went from 5.8 MB to 0.5 MB**: the facts' text stays in the server, and a node
  asks for its own when you open it (`node_facts`).
- **Fixed**: a bridge shows on every context that has its concept, not on the active one only;
  a link's width follows its weight; a tool switched off by choice reads "paused", without a
  Start button; the guide is translated into English in full.
- **On Windows a new install goes to `%LOCALAPPDATA%\Programs\GrayMatterEnvironment`**, the
  documented place of a program installed for one user. A suite already in `%USERPROFILE%` or
  `%LOCALAPPDATA%` stays where it is and is still found.
- The Windows installer checks on the disk that the suite folder did not land in the private copy
  of an MSIX app (Claude Desktop), repairs it when it can, and stops before installing otherwise.
- The installers offer two embedding models, Granite R2 (default) and MiniLM: mpnet left the menu.
  A memory built with it keeps it.
- **The recall hides what the model still has in front of it, and only that.** The hook
  excludes the facts it showed, those the model saved in the session and those its own
  `pre_turn` returned, when they came less than 300,000 tokens ago (`GM_SEEN_WINDOW`) and
  after the last compaction. Farther back, a fact may return as a short line with its
  `#id`, to refresh the model. Before, a shown fact stayed hidden for the whole session, and
  a fact just saved came back. Claude Code only: it needs a readable transcript.
- **A message of fewer than four plain words gets no recalled facts** ("yes, install it"):
  they ask for nothing a guess can find. A number, a path, an id or an
  error still asks; the state at the start of a session still comes.
- **A session's first message gets the state, not guesses.** With no previous exchange
  there is nothing to compare it with: pendings, handoff and profile still come; recalled
  facts, flash, KB pointer and the proposal of another context start with the second message.
- **A fact only cited in a handoff is no longer hidden for the session** (50 of 62 real
  sessions hid some, 187 facts): one rule, `memhook.SHOWN_ID`, says what was shown.
- `tools/mutants.py`: breaks the code on purpose and checks that a test notices; a step of
  the gate, with the new mock bench (8 invented projects).
- **The use counter sees every recalled fact.** `measure`, `limit`, `surprise` and
  outdated progress were never counted as shown or used; an id cited inside a fact was
  counted in place of the fact; a fact the model opened by its id now counts as used. On
  the real turns since 1/12: used 83 -> 107. Use rates before and after are not
  comparable.
- **The hook recall gives Neuron its real room** (about 1,060 characters instead of the
  800 of `pre_turn`'s default), and where it must cut for the flash or the KB pointer it
  drops whole facts, never part of one. A fact that did not fit is no longer marked as
  shown.
- **An id dated with its year counts as shown**: Neuron writes the year of a fact that is
  not this year's, so from 1 January the old ones would have come back at every message.
- **`gray-matter pending [context]`**: the open pendings of a memory context,
  all of them, whenever you want, not only at a session's first message. In
  the control center it is under Commands, with the context as its field.
- **The Stop reminder makes "nothing to keep" the normal answer.** Facts
  saved right after the old "Worth keeping?" were reused 11% of the time,
  unprompted ones 32% (117 vs 1016, same weeks and kinds); it now asks only
  for what another session would reuse. The prefix stays, so
  `bench/reminders.py` keeps counting.
- **A handoff-only `store_turn` is a save**: the Stop hook no longer reminds
  a turn whose only memory call wrote the handoff.
- **SELF keeps the model across a daemon restart** (`graymatter/last_model`):
  the calls of a turn begun before an install carried no model until the
  next message.
- **SELF reaches Neuron.** The memory hook reads the model of the session's
  latest answer from the transcript and the daemon passes it to Neuron with
  each call of the turn (the last model seen on a session's first message);
  Neuron decides whether SELF is on for it. The `git commit` / `git push` hook
  also shows the model's own episodes that name the action.
- **The memory block, a switchable mode (off by default).** With
  `memory-block.flag` next to the suite, the recall asks Claude Code to end the
  answer with one line `[memory]: <[facts]>`, and the Stop hook stores it: no
  store_turn call alone in its own step (47 of 67 were, 11/12), about 7% of the
  context a turn reads. An empty list carries its reason (none, ack, dup #id);
  a fact can supersede an older one; when the daemon does not answer, the block
  waits in a local spool. The line stays visible in the desktop app.
- **`bench/ledger.py --weekly --graph DB`: the scale view.** Per week, the steps
  per turn and the context each step reads, beside the facts the graph held.
- **The gateway starts in 1 s, not 3.** Checking whether a process is alive
  no longer launches `tasklist` once per PID: it asks Windows directly. In
  OpenCode the first model call left before the memory tools were ready, and
  the late tools cost a whole extra call.
- **A context compaction no longer splits the turn.** The hook read the
  compaction summary, a user entry written inside the turn, as a new message:
  the facts recalled for the real message were dropped and the shadow log
  missed that turn.
- **Granite is the default embedder on every PC.** The installers no longer
  pick MiniLM below 12 GB of RAM: embedding 200 live facts in one process,
  granite's working set stayed under MiniLM's (1.81 against 1.94 GB), and on
  08/12 it kept mpnet's useful facts. A reinstall keeps the model a memory was
  built with.
- **The ADR-021 arm is gone.** The recall no longer draws a bonus or control
  arm per turn, `pre_turn` gets no `arm`, and `bench/ledger.py --experiment`
  is removed: the use bonus was measured and never adopted. The per-turn log
  stays, without the `arm` field, for the V8 shadow judge.
- **The answer at the end of a long turn is read.** The Stop hook sent Neuron the
  first 8000 characters of the turn, and the answer to the user is at its end. It
  now sends the head and the tail, 8000 each: on 96 real turns over 8000
  characters the uses seen went from 33 to 53 of the 57 the whole turn shows.
- **The per-turn log keeps the message its facts were shown for.** Each line
  of `logs/use_experiment.jsonl` now carries the user's message (1200
  characters) and the end of the previous exchange, beside the facts shown
  and used. It stays on this machine. It feeds the V8 shadow judge
  (`python -m gray_matter.bench.negshadow`, a dev tool): a local Ollama model
  grades each (message, fact) pair, and the report says what the rule "skip
  a fact never useful, after one useless showing" would have cut. Nothing in
  the recall changes yet.
- **The recall sees what a short reply refers to.** The memory hook reads the
  previous exchange from Claude Code's transcript and sends it to Neuron as
  `around`, which then checks whether a fact's concepts were named there as
  well: after a short "yes, go" a fact about what was agreed is not
  penalized as off-topic.
- **Turns the host writes get no recall and no project vote.** Claude Code
  sends side-session notes, task notifications and CI events as user turns,
  and puts its `<system-reminder>` blocks before the user's own words. The
  memory hook now cuts those blocks and judges what is left: a turn with no
  words of the user gets nothing, and the recall and the ctx check see only
  the user's text. On 03/12 side-session notes voted `arbor` in a graymatter
  session.
- **A shorter save reminder.** The Stop hook's note after a turn with no fact
  says the same in 236 characters instead of 433. When there is nothing to
  save it asks for one line instead of silence: the Claude desktop app takes
  an empty reply as an error and asks again.

## 1.12.0 (2026-12-03)
- **A daily update notice.** Once a day the first session asks the public
  releases of this repo which installed tools are behind, and names them with
  their release page. One anonymous GET to GitHub (no id, nothing of yours),
  2 s timeout, silent offline; it never downloads or installs anything.
  `GM_NO_UPDATE_CHECK=1` turns it off.
- **A paused NeuRAG is not announced.** The registry still lists it, so the
  gateway's MCP instructions, the session-start hook and the OpenCode
  handshake told the model to call `knowledge_query`, a tool the gateway does
  not serve. All three now follow the gateway's rule: NeuRAG counts only with
  `GM_WITH_NEURAG=1`.
- **A stale `build/` no longer ships deleted modules.** setuptools reuses
  `<src>/build/lib` and never drops a file deleted from the source, so a local
  install put `state.py` back into the venv after it was removed. The
  installers now remove the source's `build/` before pip builds it.
- **The registry no longer reads a tool's version from the folder the
  installer started in.** Run from the repo, `python -m` imported `neurag/`
  there (the new source) instead of the installed package (the paused, older
  one), and the registry claimed a version the venv did not have. The
  installers set `PYTHONSAFEPATH=1` (Python 3.11+).
- **The lessons come before a commit or a push.** On 03/12 the lessons
  were in memory and still not applied: the recall starts from the user's
  message, and "go on" names no topic. The one lesson shown right before
  its action was the one followed. A PreToolUse hook (Claude Code) now asks
  memory on `git commit` and `git push`: the first one of a session is
  refused once, with at most two lessons that name the action as the
  reason; the same command again goes through. No lesson, no refusal. The
  hook starts only on those two commands (the settings' `if` filter): a
  start costs ~185 ms, and a session runs hundreds of shell commands.
- **A failed `store_turn` no longer silences the reminder.** The Stop hook
  counted the call; now it counts a save only when the answer says at least
  one fact was kept. A call rejected by the client's schema, or timed out,
  left the turn with nothing and no reminder.
- **One clock for a tool call.** The daemon's 60 s now include the wait for
  the worker, and a caller waits 75 s. Before, the caller's clock started
  first: it could report an error for a call still queued, whose write
  landed after. A call that waits 60 s for the worker is not run, and says so.
- **A failed checkpoint is logged.** The worker's periodic save swallowed
  its errors; it now writes them to the daemon log.
- **A refused `switch_context` moves nothing.** Neuron now refuses an unknown
  context without `new_context`; the gateway keeps the session where it was,
  and the memory hook counts only a switch whose result says it happened.
- **A session moved by the ctx check says so in the daemon log**, with the
  reason (message votes or files written) and how many inbox facts follow.
- **The memory instructions no longer promise a near-duplicate note.** Neuron
  dropped it (shown 54 times, followed 0); the server instructions and the
  session-start hooks of every client say so no more.
- **The session's context is the user's choice; the folder only starts it.**
  People who do not write code open a client anywhere, so a folder says little.
  - *Ctx check.* In a session's first 7 messages (`GM_CTX_CHECK_TURNS`) the
    recall asks Neuron which project each message matches (its closest fact,
    cosine >= 0.55). Two votes for one project other than the session's:
    from the inbox, with no vote for any other project, the daemon switches
    the session itself (the header shows the project, one line asks the model
    to tell the user, who can undo it) and the facts the session already wrote
    in the inbox move there (Neuron's `move_facts`, the inbox copy superseded,
    never deleted). Votes split between projects, or a session in a project
    folder: low confidence, so the model asks the user once instead. Why not
    always ask: live, qwen9b ignored the proposal on 4 turns. Measured on the
    first 7 messages of 61 real sessions and 15 non-coding questions: a vote
    is right 48 times in 55, the non-coding questions never vote, 18 sessions
    reach a decision and 16 are right; the 2 wrong ones scored like the right
    ones, so the score cannot gate the switch.
  - *A switch sticks for the hooks.* `switch_context` moved the gateway's saves
    but the recall kept the folder's context for the whole session. The memory
    hook now sends the context the session switched to (Claude Code: from the
    transcript; OpenCode: from its plugin), and the daemon lets it win over the
    folder for the recall, the failure lookup and the save check.
  - *Files written decide.* A CLI opened in `System32` starts in the inbox.
    At the end of each turn the save hook sends the files the turn WROTE
    (Claude Code: Write/Edit/NotebookEdit in the transcript; OpenCode: its
    plugin), and from the inbox the files of exactly one project move the
    session there with its inbox facts, no word vote needed. Reads never
    count (a guide opened in another project), files of two projects decide
    nothing, a project folder or a chosen context is never touched. Live: a
    session that wrote a GME file went inbox -> graymatter on its next
    recall, one that only read stayed; the moving turn's Stop took ~80 ms
    more (median 220 vs 137 ms over 5 runs), zero model tokens.
- **OpenCode sessions get their project** (the 1.11.0 known limitation): the
  plugin now passes the session's folder.
- **NeuRAG is paused.** The models did not use the knowledge base and its
  worker cost ~700 MB. The installers neither offer nor install it (no more
  "kept on upgrade"), NeuRAG's own installer stops with a notice, and the
  gateway neither manages nor spawns an installed one. The code stays in the
  repo; `GM_WITH_NEURAG=1` brings it back for development.
- **The memory hook waits 4 s for the daemon** (was 2.5; OpenCode's plugin 6 s
  with Python's start). A recall with a flash took ~2.3 s (each Neuron call ~1 s
  on turso-local, the flash queued behind pre_turn), and an OpenCode turn with
  Ollama busy got nothing at 2.7 s. A dead daemon is still refused at once.
- **Codex CLI**: the install registers the gateway and the recall/save hooks;
  Codex asks to trust them once (`/hooks`).
- **A daemon's error is the answer, never a reason to go local.** The gateway
  took any IPC error for "daemon down" and spawned its own Neuron/NeuRAG
  workers: a tool error (a paused NeuRAG) put a second writer, with its own
  in-memory graph, on the same DB, and a fact stored there was "missing" to
  the daemon. Now an error the daemon sent, or a timeout after connecting,
  goes to the client; only a refused connection falls back.

## 1.11.0 (2026-11-27)
- **Known limitations.**
  - *OpenCode sessions work in the inbox.* Its plugin runs the memory hook
    without the session's folder, so the project cannot be resolved: recall
    reads every graph (labelled), writes go to the inbox, and
    `scripts/triage_inbox.py` proposes their homes. Passing the folder needs
    the V2 plugin context, to be checked on a real OpenCode turn.
  - *Parallel Claude Desktop sessions share one gateway.* A Neuron call with
    no explicit context takes the project of the newest message the memory
    hook saw, which may be another session's. The model is told to pass
    `store_turn(context=<the ctx= of its recall header>)`, and every save
    answers `saved in '<context>'`.
- **The workers find the embedding model when the client strips the
  environment.** Claude Desktop starts MCP servers with a reduced environment,
  without the user's `FASTEMBED_CACHE_PATH`; a daemon it started looked for
  mpnet in `%TEMP%\fastembed_cache`, re-downloaded 1.1 GB on every call, was
  killed at the 60 s timeout and left a partial file each time: every recall
  and save timed out, and the gateway missed the client's 30 s connect window.
  The worker now sets the cache when the variable is unset: the installers'
  `%LOCALAPPDATA%\gray-matter\fastembed_cache` if it exists, else a folder of
  the suite. The installers download into that same folder, NeuRAG's model
  included: fastembed's default is the temp folder, where a worker would not
  have found them on a new PC.
- **The handshake does not wait for the model.** The daemon asks the
  sub-servers for their tool lists before it pre-warms the model, and keeps
  them; a gateway's handshake used to queue behind the warm-up (up to 44 s on
  a cold cache). A `list_tools` that times out now drops its worker, whose
  pipe reader would otherwise take the next call's answer.
- **A fact cited in another fact's text is not "already shown".** The hook
  marked every `#id` of a recall as shown for the session, the ones a fact's
  text only cites included: a handoff citing the inbox definition hid it for
  the whole session, never shown. Only the id that closes a shown fact counts
  now (the flash's duplicate check too).
- **The model passes its project when it saves.** Instructions, the
  `store_turn` schema and the playbook say: `context=` the `ctx=` of the
  latest recall header. An explicit context already wins over the turn's
  project, so a fact lands in its own session's project.
- **The flash looks in the session's project.** The recall had the project
  and the flash did not: Neuron's `forgotten` read its global active context,
  so a session of any project got `graymatter`'s dormant facts. All three
  flash paths (memory hook, gateway `pre_turn`, `pulse`) now pass the
  session's project.
- **A flash never repeats a fact of the recall it travels with.** Recall and
  flash run in parallel, so the flash cannot exclude what the recall picks;
  on a live probe it repeated a fact of the same message. It is dropped when
  its fact is already shown.
- **The Graphs panel shows every Neuron context, and stays fluid.** It read
  the active context only (1030 of 1591 concepts). Now each context is a
  cluster of its own colour, with a legend to switch contexts on and off
  (a click on a name: that context alone) and the open pendings as nodes on
  their concepts. Core Concepts, the five most-linked nodes of each context,
  are larger, outlined and always labelled; other labels only from N links
  (a slider), since text is what the canvas redraws every frame. Dragging a
  node no longer wakes the physics of the whole graph, and hiding a context
  never re-runs the layout. Each context starts in its own disc, so the
  first layout takes about 4 s instead of 15; the positions are kept, and the
  next opening draws at once.
- **The graph's physics stops, and every force has a slider.** Moving a force
  slider switched the physics on for good, "keep moving" or not, and nothing
  had a stopping speed: the nodes glided for ever and drifted off. A slider
  now moves the sky to its new balance and stops it (on `stabilized`, or 5 s
  after the last move: on ~1700 nodes a few never fall under the stopping
  speed). New sliders: friction, the border (central gravity, stronger by
  default), how close a Core Concept keeps what links to it (Core Concepts
  are also heavier, so clusters stay apart), link width and brightness, to
  read the links on the whole map, and label size.
- **The KB no longer shakes.** Its 100 nodes hold ~1300 similarity links:
  as springs they could never all be at rest, and the nodes fought. All
  are drawn; each node's two strongest pull.
- **The control center keeps its settings across restarts.** It took a random
  port, so its page had a new origin and an empty localStorage every time:
  physics and positions were lost. It now uses port 9877 (`GM_GUI_PORT`), any
  free port when that one is busy, and never shares it: on Windows
  `SO_REUSEADDR` let a second window bind the same port and answer the first
  one's calls with the wrong token (403).
- **A respawned worker is no longer killed.** A worker error marked its server
  dead, and nothing set a GM-managed server alive again: every 10 s the reaper
  killed the current worker, the freshly spawned one too, mid-call. A `status`
  answered in time; a `pre_turn` that loads the model never did ("worker gave no
  response"), and the memory hook injected nothing for a whole session. A new
  worker now marks its server alive.
- **A gateway's Neuron calls take the project of the turn.** Claude Desktop
  shares one gateway among its sessions, and the gateway chose its project once
  per process: a Gray Matter session's facts went to another session's
  project. The daemon now gives a gateway's call the project of the newest
  message the memory hook saw with a folder; a `switch_context` pins the
  gateway's own. A hook that sends no folder (OpenCode's plugin) sets nothing.
- **The session's first message has room for the pendings**: 3800 characters on
  top of the 1200 (was 2600).
- **The installers offer mpnet first, MiniLM-L12 second, and keep a memory's
  model.** A reinstall used to save the menu's first entry; with mpnet first it
  would have re-spaced every MiniLM memory, so the model already saved (or the
  one a graph was built with) stays unless `-EmbedModel` says otherwise.
- **The gateway asks the client which folder it works in (MCP roots)** before
  using its own: a Claude Desktop session's gateway did not start in the
  project, and the model's facts went to the inbox.
- **A session in a folder of no project works in Neuron's inbox** once
  `projects.json` exists (`no_project` renames it): it never writes in a
  project's graph. Without `projects.json`, the shared context as before.
- **Each session works in its project's memory.** `gray_matter/projects.py`
  finds the project of the session's folder by identity, not path: a
  `.neuron-project` file (first line = context), a known path, or the git origin
  remote, at the nearest root above the folder, mapped to a Neuron context in
  `projects.json` in the GM home. The memory hook resolves it from each
  message's `cwd`, the stdio gateway from its own folder, and both pass it to
  Neuron as `_scope`. No `projects.json`, or a folder of no project (83% of the
  OpenCode history came from `C:\Windows\System32`): the shared context, as
  before. Never a guess.
- **The installer offers two embedding models, not four.** `all-MiniLM-L6-v2`
  is English only, for a memory written in Italian; `multilingual-e5-large`
  needs `query: `/`passage: ` prefixes that Neuron never adds, so it gave worse
  recall than the default. Either still works by name (`-EmbedModel`).
- **The use-bonus experiment draws its arm per turn and keeps its own log.**
  Per session it had 4 sessions against 7 after five days, and it read the
  transcripts, of which 08-20/11 were lost. The daemon now draws the arm at
  each recall and, when the Stop hook reports the facts the turn used, writes
  arm, shown and used to `logs/use_experiment.jsonl`;
  `bench/ledger.py --experiment` reads it per arm with a two-proportion z.
- **`gray-matter status` no longer reads "sleeping" on a busy daemon.** An
  idle sleep marked every server sleeping and the wake reset only the flag;
  status now also shows the worker's pid instead of the client's 0.
- **The default suite is Gray Matter + Neuron; NeuRAG is an add-on.** NeuRAG
  helps with one thing, measured in ADR-023: project documents kept outside
  the repository being worked on. Everyone else paid its embedding download,
  a worker and an installer step for nothing. The GM installers install it
  only with `GM_WITH_NEURAG=1`, when the venv already has it (an upgrade never
  drops it) or when NeuRAG's own installer calls; `GM_NO_NEURAG` still wins.
  `INSTALL-AI.md` makes Neuron + Gray Matter choice 1. The CI job
  `gateway-without-neurag` already proves GM runs without it.
- **The installer installs dependencies added without a version bump.** A
  refresh at the same version runs pip with `--no-deps`, so `python-docx`
  (new in NeuRAG) never arrived: `pip check` said "requires python-docx, which
  is not installed" and the banner still said INSTALL COMPLETE. Both installers
  now install what `pip check` reports missing, then check again.
- **The test suite no longer deletes the real Desktop shortcut.** The Desktop
  folder comes from the registry, so every `execute_uninstall` in
  `test_executor.py` removed `Gray Matter.lnk` from the user's Desktop: present
  before the suite, gone after it. A user saw it missing after an install and
  blamed the installer, which had created it correctly. The tests' autouse
  fixture now points `shortcut._windows_desktop` at a temporary folder.
- **The KB pointer skips the project you are working in (ADR-023).** A
  document inside the client's working directory is already on disk: in this
  repo the pointer was followed 0 times in 17, while on project documents kept
  elsewhere it named the right section 10 times in 11. The memory hook now
  passes `cwd`, and the pointer takes the first hit outside it, same 0.55
  threshold (kept: on 33 judged pairs a higher one did not raise precision
  consistently). No `cwd` (OpenCode): the first hit, as before. The pointer's
  label also drops the chunk index when a date follows it ("(2/5) [date]").
- **On Windows the suite lives in `%USERPROFILE%\GrayMatterEnvironment`
  (option A).** Under `%LOCALAPPDATA%` an MSIX client (Claude Desktop and all
  it launches) redirects writes into its private LocalCache, so the installer
  refused to run there and every reinstall of a suite outside AppData needed
  `GM_HOME` by hand, which nothing makes persistent. `default_suite()` (paths,
  gme, Neuron's config, NeuRAG's paths, the hooks, the three `install.ps1`)
  picks the home; an existing suite under `%LOCALAPPDATA%` keeps winning while
  the new place does not exist. The MSIX probe runs only for such a suite.
  Linux and macOS unchanged. Proven by a reinstall from inside Claude Desktop
  with no `GM_HOME`.
- **No test can touch the real suite.** Tests isolated `LOCALAPPDATA` only, and
  with the default in the home a first run wrote fake values into the real
  `neuron/.env` (an embedding model `from-user`, fake Turso credentials) and
  `registry/neuron.json` (restored the same day). An autouse fixture in the
  three suites' `conftest.py` points `USERPROFILE`, `HOME`, `LOCALAPPDATA`,
  `APPDATA` and `XDG_DATA_HOME` at a temporary folder for every test.
- **An AI agent asks the user what to install.** The installers ask with
  `Read-Host`, which an agent's non-interactive PowerShell cannot answer: the
  prompt fails, or the default is taken without the user seeing the choice.
  `INSTALL-AI.md` is now the single entry point for agents: it lists the five
  combinations (full suite, Neuron + GM, NeuRAG + GM, Neuron alone, NeuRAG
  alone), the embedding model and the repair choices as questions for the
  user, then the matching `GM_YES=1` command for Windows and macOS/Linux, and
  how to launch from outside an MSIX container. The root README points agents
  to it.
- **No prompt can end an install run by an agent.** `$Ask` asked only
  `UserInteractive`, which stays true in an agent's `-NonInteractive`
  PowerShell: there `Read-Host` throws, and under `EAP=Stop` Neuron's and
  NeuRAG's installers died at the mode question. `Test-CanPrompt` (same in the
  three `install.ps1`) also checks a redirected stdin and `-NonInteractive`,
  and `Read-Answer` catches the prompt that still fails (a console-less GUI
  launch). The existing-install menu now honours `-Yes`/`GM_YES` too. In
  `install.sh`, coupled mode ignored `GM_NO_NEURON`/`GM_NO_NEURAG` and its
  `Include?` read ended the run under `set -e` without a tty. Proven by a live
  reinstall with `-NonInteractive`, no `-Yes`, no `-Force`: GM and NeuRAG
  refreshed, Neuron kept, `INSTALL COMPLETE`.
- **Idle workers no longer read "stopped" in the control center.** The daemon
  puts Neuron and NeuRAG to sleep when unused; the overview showed them
  stopped, with a Start button that would launch a second server outside the
  gateway. They now read "idle", managed by the gateway, with no button.
- **A failed tool brings what memory knows about the error (P3.11).** The
  recall ran once per user message, so a stored fix arrived a message late: on
  2026-11-17 OpenCode's web search returned 402 and the model gave up with the
  DuckDuckGo procedure in memory. `memhook failure` now runs on Claude Code's
  `PostToolUseFailure` (registered by the install, removed by the uninstall) and,
  in the OpenCode plugin, on `session.tool.failed`, shown at the next model call
  of the same turn. It searches the tool, the error and the command, and injects
  at most two fixes, procedures or decisions that share with the error a
  distinctive word, a code counting twice, paths not counting. Replayed on the
  63 real tool errors of this PC since 2026-11-01: the ten `Select-Object -First`
  exit-255 cases get their fix, one BOM traceback the BOM fix, the other 52
  nothing; the 402 gets the DuckDuckGo procedure. Codex and Kimi have no such
  event.
- **The installer refuses to run inside an app container.** Started from
  Claude Desktop (an MSIX app), `install.ps1` put the suite in the app's
  private `LocalCache`: invisible to every other client, and deleted with the
  app. It now writes a probe file to AppData; if the file shows up in a
  package's `LocalCache`, it stops and says to run it from a normal PowerShell
  or to set `GM_HOME` outside AppData. Checked on 2026-11-20 from inside and
  from outside the container.
- **A quiet daemon log.** Each call to a tool the clients are not shown
  (forgotten, confirm, export: the tool diet) wrote "Tool 'x' not listed, no
  validation will be performed": 476 lines by 2026-11-19. The worker now drops
  that one notice of the MCP library, and the daemon no longer prints a
  traceback for the accept its own `stop` cancels (WinError 995). Every other
  warning and error still reaches the log.
- **The Graphs panel shows Neuron again.** The IPC client refused any
  response over 1 MB as "invalid response length", and Neuron's export passed
  it as the memory grew (1.40 MB on 2026-11-19, 527 facts): the panel showed
  NeuRAG's graph (96 KB) and never Neuron's. The cap is now 64 MB, still a
  guard against a junk header.
- **The daemon warms its workers at start.** Only the stdio gateway ran the
  prewarm, and it skips it when a daemon exists: nobody warmed the shared
  workers, so the first recall of a session paid the model load (2.59 s on a
  daemon idle 90 s) against the hook's 2.5 s timeout and the session opener
  arrived empty: 4 of 11 real Claude Code openers since 2026-11-09 had no
  memory at all. After: 0.95 s cold, 1.04 s right after start.
- The hook no longer injects Neuron's `cache:` line (warm concepts with ↑/·):
  on the same seven failure scenarios a fresh model acted the same without it
  (14/14), and it took ~56 characters on 160 of 191 real recalls. A recall
  that held only that line injects nothing of it.
- The use signal (Stop hook) and the ledger count Neuron's new `procedure`
  facts: a recalled procedure that the reply uses is reported as used.

## 1.10.0 (2026-11-16)
With Neuron 6.12.0 and NeuRAG 1.9.1.
- **A redirected install no longer dies in silence.** A pip warning on stderr
  (PS 5.1 turns it into a fatal error) closed `install.ps1` after NeuRAG's
  wheel, with no message in the log. Every pip call goes through `Invoke-Pip`;
  proven with a real install on 2026-11-16.
- **The Stop hook reports which recalled facts the turn used.** A fact is used
  when the reply (text and tool inputs, memory tools excluded) reuses two of
  its distinctive words that neither the user's message nor the session before
  the recall already held. On the real sessions it reports 17% of the facts
  shown, against the 21% the ledger measures offline; the ledger now imports
  the same rule. Claude Code only: the other hosts have no readable transcript.
- **The Stop hook judges a gist on its full text, and reports what was shown.**
  A fact shown in its short form never counted as used (0 of 14 on the real
  sessions): the hook now asks Neuron for the text it stands for. With the used
  facts it sends the shown ones, for each fact's own use rate.
- **Half of the sessions are marked for experiments** (`memhook.arm`, from the
  session id): the hook passes it to Neuron's recall and the ledger reports
  the use rate of each half. Inert until an experiment is switched on in
  Neuron; today the halves read 20.9% and 20.8%.
- **The gateway tells Neuron which client is writing** (`by` on `store_turn`):
  every fact records its author.

## 1.9.0 (2026-11-15)
Con Neuron 6.11.0 e NeuRAG 1.9.0.
- **Il ciclo della memoria su OpenCode, Kimi Code e Codex**: richiamo prima
  della risposta e controllo di salvataggio a fine turno. Il daemon sa se una
  sessione ha salvato un fatto dal suo ultimo messaggio (azione IPC `saved`),
  per i client senza trascrizione leggibile.
- **Il richiamo dell'hook porta i fatti, non il contorno**: via le righe "→",
  le statistiche, i metadati dei link e le note "no relevant context". Sui 10
  richiami veri catturati: 0 fatti persi, −7% di caratteri.
- **Niente richiamo doppio, niente salvataggi di ciò che git registra.** Dove
  l'hook inietta già il richiamo, le istruzioni non chiedono più `pre_turn`; il
  promemoria di salvataggio esclude commit, test e contenuto dei file.
- **Contratto di I/O**: il modello vede 4 tool (`pre_turn`, `store_turn`,
  `switch_context`, `knowledge_query`), schemi −51%; `GM_TOOLS=all` annuncia
  anche quelli di GM.
- **Tolti** (in `work/design/PARCHEGGIO.md`, con la condizione per tornare):
  `gray_matter_brainstorm` e il suo hint (1 chiamata vera in 53 sessioni), il
  blackboard `state_*` (0 chiavi) e l'iniezione della modalità.
- **Istanza isolata**: con `GM_INSTANCE` il daemon ha una pipe IPC sua, così
  una copia di prova non prende il token del daemon vero.
- **Misura**: `bench/ledger.py` (costo e uso della memoria dalle sessioni vere)
  e `bench/ab.py` (stesso agente con e senza suite; primo pilota: −43% di
  chiamate di esplorazione, −26 s per compito, correttezza e token in pari).

## 1.8.1 (2026-11-10)
- **La suite si trova dalla sua venv.** Chi parte da `<suite>/graymatter/.venv`
  (server MCP, hook, GUI) usa i dati accanto alla venv, senza variabili
  d'ambiente: i client MCP avviano il server con un ambiente ridotto, e Claude
  Desktop (app MSIX) dirotta le scritture sotto AppData nella sua cartella
  privata, che sparisce se l'app si reinstalla. Ora la suite può stare fuori da
  AppData (`GM_HOME=<cartella>` all'install) e ogni client la trova da solo.
  Vale per GM, registro dei tool, Neuron, NeuRAG e hook di inizio sessione.
- **Kimi Code è un client.** Registrazione MCP in `~/.kimi-code/mcp.json` e hook
  nativi in `~/.kimi-code/config.toml`: `SessionStart` (handshake) e
  `UserPromptSubmit` (richiamo, con `gm_memhook.py recall --plain`, perché Kimi
  accoda al contesto l'output testuale). Disinstallare toglie solo i nostri.
- **I test non possono più toccare la memoria vera.** Il `conftest.py` comune
  toglie `GM_HOME`, `NS_GRAPHS_DIR`, `NEURAG_HOME` e le credenziali Turso prima
  di ogni suite: con `NS_GRAPHS_DIR`/`NEURAG_HOME` impostati sulla macchina, un
  test di disinstallazione con `purge_data` aveva cancellato grafi e
  knowledge.db reali (ripristinati dal backup giornaliero).

## 1.8.0 (2026-11-09)
- **Control center riorganizzato per attività e per tool.** Barra laterale per
  sezioni (Panoramica, Grafi, Comandi operativi, Manutenzione grafo,
  Manutenzione tool, Impostazioni, Bridge, Guida e legenda), un blocco per tool
  in ogni sezione, ogni argomento spiegato in italiano e inglese, la riga di
  comando esatta copiabile. Lo stato dei tool dentro il gateway lo dà il daemon.
- **Vista Grafi.** Concetti e fatti di Neuron, nodi di NeuRAG e bridge in un
  grafo interattivo (vis-network vendorizzato, funziona offline); bridge creati
  trascinando, nodi KB archiviati, ripristinati, rinominati coi comandi di NeuRAG.
- **Bridge: i nodi disponibili sempre in vista.** Sotto i due campi l'elenco dei
  concetti di Neuron e dei nodi di NeuRAG che esistono: si filtra scrivendo, si
  sceglie con un clic. Prima c'erano solo suggerimenti nascosti mentre si scrive.
- **«Failed to fetch» sostituito da un avviso chiaro.** Una reinstallazione
  ferma ogni processo del venv, anche il server della GUI: la pagina restava
  aperta e ogni pannello mostrava `TypeError: Failed to fetch`. Ora la GUI
  riprova una volta e, se il server non c'è più, lo dice in un banner unico.
- **Grafi e vault vecchi migrati all'avvio**, non al primo uso del contesto.
- **I client avviano i server con `-I`.** Un client avvia il server MCP nella
  cartella del progetto aperto, e `-m` mette quella cartella in testa a
  `sys.path`: aperto nella radice del repo, GM importava `gray_matter` e
  `neurag` dal sorgente invece che dal venv. Le registrazioni ora sono
  `python -I -m …`; si aggiornano al prossimo install.
- **Il daemon scalda modello e vettori di Neuron all'avvio (ADR-016, fase 4).**
  Il riscaldamento chiamava `status`, che carica solo il grafo: modello e
  vettori del richiamo arrivavano al primo messaggio. Ora chiama
  `forgotten(facts=true)`, senza effetti collaterali.
- **L'install riavvia il daemon e dice quali app riavviare.** Per sostituire i
  file l'install chiude ogni processo del venv, compresi il daemon e i server
  MCP dei client aperti: finiva con hook senza daemon e con un generico
  «Restart your AI apps». Ora a fine install riparte il daemon
  (`gray_matter.cli start`, con `-I`), così il richiamo risponde al messaggio
  dopo, e il messaggio nomina le app che avevano il collegamento aperto.
  `GM_NO_DAEMON_START=1` lo salta. Stesso riavvio in `install.sh`.
- **Il daemon parte nella cartella di GM, non in quella di chi lo lancia.**
  `-m` mette la cartella corrente in testa a `sys.path`: un daemon avviato dalla
  radice del repo importava `gray_matter` e `neurag` dal sorgente, e i worker
  la ereditavano.
- **L'install di GM toglie il vecchio promemoria** («N turni dall'ultimo
  store_turn»): lo sostituisce il controllo su `Stop` del memhook, e contava
  come salvataggio anche uno `store_turn` con sole keyword (ADR-016 D7).
  Neuron standalone, che il memhook non ce l'ha, lo installa ancora.
- **Il flash è un fatto, o niente (ADR-016, fase 1).** Era il nome di un nodo
  dormiente, preso da una fascia di somiglianza che parte sotto il rumore del
  modello e, se vuota, dal nodo più vecchio: la carbonara prendeva un flash.
  Ora è `⚡ Flash: [tipo] testo (concetto) #id`, un'idea, decisione o fix
  dormiente vicina al topic sopra una soglia assoluta, una volta per fatto per
  sessione. Sul bench: zero flash sui fuori tema. I fatti migrati (`[fact]`)
  passano; `user` e `habit` mai.
- **Il flash e il puntatore KB non vengono più tagliati dall'hook.** Il recall
  taglia a 1200 caratteri dalla fine, e tre fatti lunghi riempivano tutto: il
  flash arrivava come «…ARCHITETTURA.…», senza id. Ora lo spazio per KB,
  brainstorm e flash è riservato prima, e si taglia il contesto di memoria.
- **Via la rete di sicurezza 🧠.** Rilanciava `forgotten` ogni pochi turni
  senza stimoli, quindi lo stesso rumore. Con l'hook il richiamo è costante.
  Tolte `stimulus_safety_net` e `stimulus_safety_gap`: un `config.json` che le
  contiene ancora si carica senza errori.
- **Il gateway chiede fatti, non parole (ADR-015).** Le istruzioni MCP del
  gateway dicevano `store_turn(topic, keywords, links)`; ora dicono
  `store_turn(facts=[{kind, text, concepts}])` e cosa vale la pena salvare
  (avanzamenti, decisioni, fix, dettagli, idee, l'utente e le sue abitudini),
  come gli hook e Neuron stesso.
- **L'hook `Stop` controlla che il turno abbia salvato un fatto (ADR-015,
  fase 3).** `memhook.py save` non estrae più parole dal messaggio (la prova
  dell'ADR-014 teneva solo quelle già nodi, e 4 messaggi su 5 non salvavano
  niente). Legge il transcript: se il turno ha lavorato o ha risposto a lungo e
  nessun `store_turn` porta `facts`, rimanda il modello una volta con
  `decision: block`; al secondo `Stop` (`stop_hook_active`) lascia chiudere.
  Funziona anche a daemon spento.
- **Il richiamo dell'hook manda il messaggio intero.** `_hook_recall` passava
  a `pre_turn` le parole di `neuron extract`, una lista chiusa di stopword che
  lasciava passare `ciao`, `visto`, `dovremmo`. Ora passa il messaggio come
  topic, e toglie una chiamata IPC. Con la lettura per fatti di Neuron (ADR-015
  fase 2) sul bench: fatti trovati 52% contro 39%, zero fatti sui fuori tema
  contro 4. La lista di parole somigliava al fatto che parla di stopword.
- **L'install aggancia il memhook (ADR-014, fase 2).** Il deploy degli hook di
  Claude Code copia `memhook.py` in `~/.claude/hooks/gm_memhook.py` e lo
  registra: `recall` su `UserPromptSubmit`, `save` (ancora dry-run) su `Stop`,
  con `-I`. L'uninstall toglie file ed entry, `Stop` compreso. Prima andava
  aggiunto a mano, e a mano non era mai stato aggiunto.

## 1.7.0 (2026-11-06)
- **Il loop di memoria come hook (ADR-014, prima fase).** `memhook.py recall`,
  per l'hook `UserPromptSubmit` di Claude Code, porta contesto, puntatore KB e
  flash prima che il modello legga il messaggio, con UNA richiesta al daemon
  (azione IPC `recall`). `memhook.py save` registra in dry-run cosa salverebbe
  a fine turno (`logs/memhook-save.jsonl`). Non si aggancia da solo: va messo
  negli hook di `~/.claude/settings.json`.
- **Il flash arriva anche su `pre_turn`.** Nasceva solo dentro `pulse`, che il
  modello non chiama quasi mai. E la sua pausa "una volta per concetto" usava
  come chiave il testo con dentro il topic: lo stesso concetto tornava a ogni
  cambio d'argomento. Ora la chiave è il concetto.
- **Il puntatore alla KB indica una sezione, non una cartella.** Era una ricerca
  per nome in SQL: su cinque messaggi veri indicava sempre una cartella intera
  e coniava bridge falsi. Ora è vettoriale, sopra cos 0,55, una volta per
  sessione, e non conia bridge. Su `pre_turn` e nel richiamo dell'hook.
- **La config dell'app desktop fuori dal pacchetto.** L'app MSIX con i dati in
  `%LOCALAPPDATA%\Claude-Data\claude_<id>` legge quel file: registrazione e
  doctor non lo conoscevano, e un venv spostato dava il popup "comando non
  trovato" con il doctor verde. Il doctor ora guarda ogni config del client,
  non solo la più recente.
- **Il doctor non dichiara rotta un'installazione sana.** Senza Claude Code non
  segnala più gli hook mancanti; con il daemon spento dice che è normale e come
  avviarlo, invece di un `WinError 10061`.
- **La disinstallazione toglie il collegamento sul Desktop** e l'icona copiata
  dall'installer. Il collegamento ora si cerca nel Desktop vero di Windows, che
  può essere spostato (`D:\Desktop`, OneDrive).
- **Hook e GUI non aspettano 2 secondi un daemon spento.** Su Windows una
  connessione rifiutata a localhost viene ritentata per ~2 s. `_send_ipc` ha un
  `connect_timeout` opzionale, usato dall'hook e dai pannelli della GUI; non dal
  gateway, che in timeout ripiegherebbe sui worker locali.
- **Installer.** Con i path lunghi di Windows spenti, un pip fallito dice la
  causa vera invece di "Check network/Python". La licenza è in formato SPDX:
  pip 26.3 mostrava a chi installa 20 avvisi di setuptools, e la tabella smette
  di buildare dal 2027-02-18.
- **Il pannello delle impostazioni di Neuron nel control center.** Neuron ha
  ora un comando `config` (il tetto dei concetti per grafo), e la GUI lo mostra
  come fa con gray-matter e neurag; nel catalogo c'è la sua descrizione.
- **Il doctor riconosce il codice preso dalla cartella corrente.** `python -m`
  mette la cartella corrente in testa a `sys.path`, e la radice del repo ha
  `gray_matter/` e `neurag/`. Lanciato da lì, il python del venv importava il
  sorgente, e `versions` confrontava l'etichetta del venv col codice del repo:
  un'installazione sana risultava "dist-info 1.5.3, codice 1.6.0", con una
  reinstallazione inutile come rimedio. Ora dice da dove arriva il codice e
  chiede di rilanciare da fuori. Le installazioni editable restano escluse.

## 1.6.0 (2026-10-25)
- **Identità interna dell'IPC, fase 2 dell'ADR-012** (`gray_matter/ipcauth.py`,
  solo libreria standard). Prima: un segreto permanente in `ipc-token`, mandato
  a chiunque rispondesse sulla porta (un altro utente che la occupava lo
  raccoglieva). Ora:
  - *chiave* di firma: 32 byte casuali quando il daemon apre l'IPC, solo in
    RAM, azzerati all'uscita; ogni riavvio e' una rotazione;
  - *canale per utente*: Windows `\\.\pipe\gray-matter-<SID>` con DACL solo
    per il SID dell'utente, `FILE_FLAG_FIRST_PIPE_INSTANCE` (nessuno tiene il
    nome prima) e `PIPE_REJECT_REMOTE_CLIENTS`; POSIX un socket Unix `0600` in
    una cartella `0700`, con `SO_PEERCRED` su Linux;
  - *verifica in entrambi i sensi*: il client controlla che il server del
    canale giri col suo utente prima di mandare qualsiasi cosa, il server
    controlla l'utente del client;
  - *token* JWT HS256 (`sub`, `sid`, `aud`, `iat`, `exp` a 15 minuti), portato da
    ogni messaggio TCP tranne `ping`; header fisso, `alg: none` e scambi di
    algoritmo rifiutati. `_send_ipc` rinnova il token una volta se il daemon si
    e' riavviato. Il file `ipc-token` viene cancellato.
  Provato su Windows (pipe) e su Linux in WSL (socket Unix).
- **Sicurezza, fase 1 dell'ADR-012.**
  - *F1, critica:* `gray-matter bridge` usava `mcp-proxy`, senza nessuna
    autenticazione: con `--tunnel` metteva tutti i tool, anche quelli
    distruttivi, su un URL pubblico. Ora serve `gray_matter.server.app` con il
    trasporto MCP di Neuron/NeuRAG e un Bearer obbligatorio: `GM_BRIDGE_TOKEN`,
    o un token nuovo a ogni avvio, stampato e mai salvato. Aperto solo con
    `GM_BRIDGE_ALLOW_OPEN=1`. Tolti `--proxy` e `--print-cmd`.
  - *F2, alta:* la GUI consegnava la pagina col token a qualunque `Host`, quindi
    a un sito che fa DNS rebinding (provato con `curl -H "Host:
    attacker.example"`). Ora accetta solo `127.0.0.1:<porta>` e
    `localhost:<porta>`, su GET e POST.
- **Pulizia dello store dei bridge:** tolti 42 bridge lasciati dai test prima
  del 18 ottobre (`café_N`, `weight_N`, `thread N`...), dopo un backup. Restano
  i 2 veri.
- **Il lavoro in idle gira una volta per macchina.** `_sleep_monitor` parte nel
  daemon e in ogni gateway stdio, ciascuno con il suo orologio di idle. Il backup
  era protetto da `_IS_DAEMON`, `decay()` no: i bridge decadevano una volta per
  client aperto. Ora `decay()` gira solo nel daemon. E l'orologio del daemon si
  muove: lo aggiornava solo `call_tool` (stdio), che il daemon non ha, quindi il
  daemon andava in sleep 600 s dopo l'avvio e non si svegliava più — il doctor
  leggeva «sleeping» su server occupati. Ora lo aggiorna anche la `call` IPC dei
  gateway. Test: `test_idle_decay.py`, che fallisce senza le due correzioni.
  ADR-010, fase F0.
- **pyturso 0.8.3, una wheel sola.** Da 0.7 pyturso esce `abi3-py310`: in
  `vendor/` c'e' `pyturso-0.8.3-cp310-abi3-win_amd64.whl` al posto delle
  cinque `cp310`…`cp314`, e il job `build-pyturso-win` della CI fa un solo
  build. Compilabile in locale con i soli Build Tools (~3 GB).
- **I bridge su Windows con WAL multiprocesso.** `bridges.py` apre con
  `TURSO_OPEN_KW` (backend IOCP + `multiprocess_wal`, come Neuron e NeuRAG) e
  `PRAGMA busy_timeout=5000`: Turso ha 0 di default, e `test_concurrent_bridge_writes`
  passava solo perche' 9 thread su 10 degradavano a sqlite3.
- **L'installer applica sempre il pin di pyturso.** Lo installava solo se
  mancava: sopra una 0.6.1 un `-Force` lasciava la versione vecchia, che
  rifiuta i flag nuovi → ogni store `degraded`. Gia' a posto = no-op di pip.
- **doctor: il tier dei bridge e' il motore vero.** Era l'etichetta fissa
  `SQLite (local)` anche con i bridge su Turso locale; ora `ENGINE_NAME`.
- **L'installer riconosce un upgrade.** «Installato» era solo «installato
  alla stessa versione»: un bump del sorgente (1.4.1 → 1.5.3) finiva nel ramo
  *prima installazione* — interview completa, niente menu, niente
  «upgrading». Il caso più comune era l'unico a non passare dal menu. Ora
  versione diversa = upgrade: `pip install` liscio (la versione nuova può
  portare dipendenze nuove, `--no-deps` le perderebbe), nessuna domanda, una
  riga che dice da cosa a cosa. Il menu resta per «stessa versione», e sotto
  ogni voce mostra il flag equivalente (`-Force`, `-Clear`) e il comando pip
  che parte davvero. Il modello di embedding si chiede solo se non c'è già un
  `NS_EMBED_MODEL` salvato: prima tornava a ogni run interattivo, e un `[2]`
  al posto di `[1]` su un reinstall cambiava lo spazio vettoriale del grafo.
- **Il doctor `versions` guarda la discordanza, non il conteggio.** Un
  layout `src/` editable (Neuron) mette `src` in `sys.path` via `.pth`, e lì
  vive `neuron.egg-info`: due distribuzioni a install sano. Il check si
  fermava a «2 dist-info» senza mai confrontare etichetta e codice — dopo un
  `-Force` sarebbe restato rosso. Ora segnala etichette che discordano fra
  loro (il caso vero: 6.4.0 sotto 6.4.1) o dal codice. La card GUI di `doctor`
  nomina anche il blocco Wiring.
- **Il doctor vede un daemon più vecchio del codice.** Riavviare il client
  AI rilancia gli stdio, che si riagganciano al daemon già vivo: dopo un
  cambio di codice `promote` dava 0 candidati con le regole nuove stampate
  dalla CLI (14 settembre, mezz'ora persa). Check `processes`: l'istante di
  avvio nel registro PID contro l'mtime dei `.py` del sorgente — se un file è
  più nuovo del processo che dovrebbe eseguirlo, «gray-matter stop && start».
  E un daemon lanciato da `gray-matter start` non è più un orfano finché serve
  uno stdio vivo: il suo genitore è una CLI che esce subito, per costruzione.
- **`promote` porta la memoria, non solo il nome.** Scriveva in NeuRAG un
  nodo con nome e trigger e zero chunk: niente testo, niente embedding,
  `knowledge_query` non lo trovava mai. Ora ogni concetto promosso arriva con
  le ragioni dei suoi link (un *perché* in una frase, per costruzione) e i suoi
  episodi come chunk (`source=neuron:<kw>`, `section=link|turn N`), sotto un
  godnode `memoria promossa` — un `fundamental` senza genitore NeuRAG lo
  rifiuta, quindi il vecchio `--apply` non ha mai scritto un nodo. Niente
  bridge: il nodo porta il nome del concetto e `_kb_lookup` lo risolve per
  nome. Un secondo `--apply` salta i già promossi (i chunk non hanno dedup).
  Sul vivo: 19 nodi, 62 chunk; `knowledge_query` sul testo di un fatto li
  trova al primo posto, accanto al documento del repo che racconta lo stesso
  guasto. E il cancello e' cambiato: misurato sul grafo `ai`
  (380 nodi, 140 turni), salienza e trust non stavano mai sullo stesso nodo —
  la salienza decade, il trust resta — e l'AND fra i due dava 0 candidati.
  Ora: eta' ≥ 50 turni **e** un segnale che non decade (trust, ≥2 link forti,
  o co-attivazione ≥3). 19 candidati, 62 chunk, letti a occhio: due righe di
  log su `mirror-workflow`, il resto conoscenza. Il dry-run resta il default e
  il report mostra ogni riga che verrebbe scritta.

## 1.5.3 (2026-09-14)
- **Un tool ricorda l'altro: `pre_turn` su un problema suggerisce
  `brainstorm`.** `around`/`brainstorm` sono letture che nessun loop chiama da
  solo: hook, handshake e playbook non li nominavano, e il modello doveva
  dedurre da sé che il turno era un dilemma. Ora la risposta di `pre_turn`
  porta una riga in più quando topic o keywords parlano di bug, errori,
  dilemmi o decisioni — stesso `+` di `_knowledge_hint` e della rete di
  sicurezza. Knob `brainstorm_hint` (default on): CLI, GUI e `config set`.
  L'hook di sessione porta la stessa regola in forma statica, solo dietro il
  gateway; il playbook ha il passo `[THINK]`.
- **GUI: comandi in lista, sezioni che si mettono da parte.** 27 comandi in
  una griglia a colonne erano un mosaico senza ordine di lettura: ora una card
  per riga (nome | descrizione) e ogni gruppo si ripiega dal titolo, come le
  infra-card, stato in localStorage. Anche il pannello Client MCP si ripiega.
  Trovato per strada: il filtro nascondeva sempre il pannello «Processi dei
  comandi» (nessuna `.cmd` dentro → gruppo vuoto → `display:none`).
- **Il doctor consiglia `repair --reinstall`, non `repair`.** Sette hint di
  `check_wiring` (registro, entry SessionStart, hook deployato) promettevano
  «ri-deploya l'hook» da `gray-matter repair`, che da solo pulisce i dati e si
  ferma. Chi riscrive registro, entry e hook e' l'installer, e lo lancia solo
  `--reinstall`. Trovato sul vivo: hook indietro di una riga
  (`skill` → `knowledge_skill`), `repair` eseguito, doctor ancora rosso. Le
  descrizioni di `repair` e `config` nel catalogo GUI dicevano lo stesso.
- **README della suite: le tabelle dei tool dai nomi reali.** Neuron
  documentava `neuron_pre_turn` — un prefisso che nel codice non esiste — e
  mancavano `around`, `recall`, `dismiss`, `help`, `skill`; NeuRAG ne
  ometteva otto su diciannove; GM non citava `brainstorm`, `state_*`, il
  backup giornaliero. Ora le liste sono estratte dal codice, e c'e' un test
  che se ne accorge quando divergono di nuovo (`test_readme_tools`).
- **`brainstorm` fa quello che promette: il vicinato di un problema, con la
  sua storia.** Prendeva la coda di una `knowledge_query` e chiamava il rank
  distanza (l'ottavo chunk più vicino su seimila usciva come «1.0»), e da
  Neuron i 20 nodi più vicini — `vector_search` tronca lì — presentati come i
  più lontani. Ora compone Neuron `around` (banda media 0.30–0.75, dormienti o
  no, ognuno coi suoi fatti e le ragioni intere sui link; prima chi porta
  qualcosa) e i 3 chunk NeuRAG più vicini, senza inventare misure. Sul vivo,
  seed «il daemon non si riavvia»: primo spunto un nodo dormiente da 71 turni
  con la spiegazione esatta del problema di quella sera. I dormienti sono
  marcati: `confirm` li rialza, `recall` riporta gli archiviati.
- **Backup della suite: una cartella al giorno, tre sottocartelle.** Neuron
  faceva le sue 5 copie in `_backups/`, NeuRAG e i bridge GM nessuna. Ora il
  daemon copia i tre store in `<suite>/backups/gm-graph-backup_<data>/`
  (`gray-matter/`, `neuron/`, `neurag/`), una volta al giorno, e tiene gli
  ultimi 7 giorni. Le sorgenti sono `paths.data_paths()`, l'inventario che
  legge già l'uninstaller: uno store aggiunto lì entra nel backup senza una
  seconda lista. I `.db` passano dalla backup API su `mode=ro` — l'unico modo
  sancito di aprire un grafo bloccato da un altro processo (WAL ripiegato
  nella copia, WAL vivo intatto). `gray_matter backup [--force]` lo fa a mano,
  senza daemon. `GM_BACKUP_KEEP=0` lo spegne. Una copia a metà non è mai una
  copia: tutto nasce in `.tmp` e diventa la cartella del giorno con un solo
  `rename`, `--force` scambia invece di cancellare prima, e `stop` aspetta la
  copia in corso (al più 120 s) prima di uscire.
- **`promote` non poteva promuovere niente, mai.** Misurava l'età da
  `Node.turn`, che è l'ultimo tocco (il motore lo riscrive a ogni rinforzo), e
  la salienza decade dopo 5 turni fermi: "vecchio 50 turni" implicava
  "salienza 0". Verificato su un grafo reale: 347 nodi, 0 che passassero
  entrambe. L'età ora è il `created_turn` del link più vecchio che tocca il
  nodo; un nodo senza link non ha età e non è eleggibile.

## 1.5.2 (2026-09-13)
- **I contatori per tool vivono nel daemon.** `stats` li leggeva dal daemon
  ma l'incremento stava nel gateway stdio, e `cli stats` diceva zero. Ora
  conta l'azione IPC `call`, dove passano le chiamate ai worker di ogni
  gateway. `kb_hints` tolto da `stats` per la stessa ragione: i puntatori
  nascono nel gateway; le lookup del gate sono `knowledge_neighbors`.

## 1.5.1 (2026-09-13)
- **La radice del vault non e' un puntatore.** Visto sul vivo subito dopo la
  1.5.0: il topic "verifica live del puntatore" risolveva, tramite "del", il
  nodo radice — i suoi trigger sono il vocabolario dell'intero corpus,
  stopword comprese — e ogni topic nuovo produceva un `📚 KB knows
  "GrayMatterEnvironment"`. Un nodo a un solo segmento di path e' un miss.
  I tag per i bridge viaggiano solo col puntatore che li ha prodotti.

## 1.5.0 (2026-09-13)
- **I tool non annunciati si instradano per nome.** Con la dieta dei tool di
  Neuron e NeuRAG il registro conosce solo quelli pubblicati; una chiamata a
  un tool nascosto cade su `knowledge_*` -> neurag, altrimenti neuron, e il
  worker risponde da solo se il tool non esiste davvero. Trio: 8601 -> 5117
  token di schema, 51 -> 27 tool.
- **Contatori per tool.** `stats` riporta `kb_hints` e `tool_calls` della
  sessione: quante `knowledge_query` provoca un puntatore era una sensazione.
- **Il puntatore KB una volta per keyword.** Si ripeteva a ogni turno in cui la
  keyword ricompariva: ~25 token che invitano a una `knowledge_query` da ~1000,
  per una scelta gia' fatta. Ora una volta per sessione; i bridge accanto al
  puntatore da 2 a 1; nel puntatore solo il segmento padre del path
  (`(in db)`), non l'elenco degli antenati che finiva col nome del nodo.

## 1.4.5 (2026-09-12)
- **La knowledge base viaggia su `pre_turn`.** Su un vault grosso NeuRAG era
  stato consultato zero volte in una sessione intera: tutto cio' che chiede
  l'iniziativa del modello oltre pre_turn/store_turn non succede. Nel
  passthrough di `pre_turn` GM prova keyword e topic con `knowledge_neighbors`
  (trigger/nome, SQL puro) e al primo hit appende una riga — `📚 KB knows
  "Turso" (db/turso) · near: … → knowledge_query("Turso")` — piu' i bridge del
  topic (max 2), dentro `proactive_budget_chars`. Mai una ricerca vettoriale su
  questa strada; hit e miss in cache per keyword; nessun match = nessun token.
  Una keyword risolta per trigger con un nodo di nome diverso diventa un
  bridge al primo avvistamento. `_bridge_blocks` e' condiviso con la pulse.
- Wheel vendored di Gray Matter 1.4.5 in Neuron e NeuRAG, pin `GM_VERSION`
  allineati.

## 1.4.4 (2026-09-10)
- **`-Clear` dichiarava fallita una rimozione riuscita.** `Remove-Venv`
  chiudeva su `Test-Path`, ma una cartella VUOTA sopravvive alla propria
  cancellazione finche' un processo la tiene come working directory: il
  controllo restava vero, l'installer stampava "could not fully remove" ed
  usciva 1 senza reinstallare niente. Da qui il sintomo con cui e' arrivata la
  segnalazione, "il Clear non fa nulla". Ora si conta il CONTENUTO, e un guscio
  vuoto agganciato viene detto invece che trattato come errore.
- **Il kill dei server non reggeva il respawn.** Un client MCP riavvia il suo
  server stdio entro poche centinaia di ms e quello rigenera daemon e worker:
  otto processi uccisi, ventisei vivi un minuto dopo. E la finestra vera non e'
  il kill ma la cancellazione — 280 MB richiedono secondi, e chi rispawna
  durante ri-blocca file gia' passati: una passata sola ha lasciato 8422
  elementi dove lo stesso `Remove-Item` a mano, un minuto dopo, puliva tutto
  con zero errori. Ora kill e remove ciclano, e se i processi continuano a
  tornare l'installer NOMINA il processo padre invece di dire "chiudi le tue
  app AI" lasciando indovinare quale.
- **`-Clear` rimuove i venv delle posizioni precedenti.** Finora li guardava
  soltanto, per ereditarne uno e non spostare un'installazione esistente, e non
  li rimuoveva mai: restavano su disco a vita, centinaia di MB ognuno, senza
  che nessun comando li nominasse. `-Clear` e' il solo momento in cui si
  converge sulla posizione nuova, quindi e' anche il solo in cui i vecchi vanno
  buttati — e sotto `-Clear` la posizione vecchia non si eredita piu'.
- **L'uninstall li offre.** `gm_venv()` ne conosce uno solo, quello del
  manifest: gli altri non comparivano nel pannello, non venivano chiesti e non
  venivano rimossi. Ora `paths.legacy_venvs()` li elenca e finiscono nella
  stessa riga e sotto lo stesso `--venv` del venv condiviso, ma senza peer —
  "rimuovo il runtime di Neuron" e "butto 283 MB che non servono a niente" non
  sono la stessa domanda.
- **Il promemoria esterno non lo deployava nessuno.** Il secondo hook di
  claude-code era in repo dalla 6.4.4 e nessun deployer lo copiava. Ora GM
  copia entrambi i file e registra SessionStart, UserPromptSubmit e PreCompact;
  l'uninstall ripulisce tutti e tre gli eventi, invece di lasciarne due che
  puntano a un file appena cancellato.
- **La console del control center non si chiudeva, si svuotava.** Il footer ha
  un'altezza fissa: il collapse nascondeva il log e lasciava la fascia alta
  uguale. Una riga di CSS, e tutte le altre regole di collapse smettono di
  essere decorative.

## 1.4.3 (2026-09-09)
- **Il control center mostrava la targa, non il codice.** La sidebar diceva
  neuron v6.4.2 e gray-matter v1.4.1 su una macchina con 6.4.4 e 1.4.2
  installati e funzionanti, e la pagina si contraddiceva da sola: 1.4.2
  nell'intestazione, 1.4.1 due centimetri piu' sotto. Due strati, entrambi che
  guardavano un'etichetta invece del motore. `environments()` preferiva il
  registro GME, scritto una volta all'installazione e mai aggiornato; ora e' il
  ripiego, per il tool installato ma non importabile da questo interprete. La
  causa vera stava sotto: `_version()` chiedeva al dist-info, che con
  `pip install -e` viene scritto all'install mentre il codice avanza col repo
  (misurato: dist-info 6.4.2 contro `__version__` 6.4.4). Ora prima il modulo
  importato. Vale anche nel verso opposto, quello patologico: un install
  interrotto lascia il dist-info NUOVO sopra i file VECCHI. E' il principio
  della 6.4.2 di Neuron -- l'installer chiede al codice, non alla targa --
  applicato a chi quel numero lo mostra. Trovato guardando la GUI: i suoi 38
  test passavano, e passano ancora, perche' verificano che la pagina si disegni,
  non che dica il vero.

## 1.4.2 (2026-08-19)
- **Tre pulsanti della GUI erano morti, e il self-test usciva 0.** `call(nome,
  payload)` fa `JSON.stringify(payload)`: tre chiamate gli passavano una stringa
  GIA' serializzata, quindi al server arrivava un JSON che si deserializza in
  `str` e `req.get(...)` moriva con "'str' object has no attribute 'get'".
  Colpiti tutti e due i pulsanti del pannello di migrazione -- il pannello dove
  si finisce quando l'installazione e' gia' messa male -- e la registrazione dei
  client. Il self-test stampava il traceback e usciva 0: la pagina si carica,
  quindi per lui andava bene.
- **La regola del corpo della richiesta stava scritta sedici volte.**
  `json.loads` accetta qualunque JSON valido, non solo un oggetto, e
  `req = json.loads(args) if args else {}` era ripetuto in sedici punti.
  L'errore era gia' stato pagato una volta e tappato con un `isinstance` locale,
  lasciando scoperti gli altri quindici. Ora c'e' `_req()`: la regola in un posto
  solo, e un corpo sbagliato torna "richiesta non valida" invece di un
  AttributeError che punta a una riga che non c'entra. 550 test (erano 540).

## 1.4.1 (2026-08-05)
- **`doctor` controlla i puntatori sul disco, senza bisogno di un server vivo.**
  Faceva `_send_ipc` come prima cosa e usciva con "Gray-Matter not running":
  si arrendeva esattamente quando c'era da diagnosticare. Cinque check, uno per
  guasto trovato davvero dopo la migrazione alla radice GME — registro,
  interprete della entry SessionStart, hook deployato contro sorgente, comandi
  registrati nei client, etichetta contro codice. Nessuno di questi rompe un
  import, ed e' il motivo per cui nessuna suite li vedeva.
- **Chiedi al codice, non alla targa.** Un install andato a meta' lascia il
  dist-info nuovo sui file vecchi: da li' pip risponde "already satisfied" e
  l'installer dice "already installed - skipping" su codice che non e' quello.
  Misurato su un'installazione reale: tre pacchetti con la versione giusta e
  72 / 64 / 486 file diversi dal sorgente. `install_drift()` confronta i FILE,
  una implementazione sola condivisa da `install.ps1` e `install.sh`.
- **Menu d'installazione che dice cosa fa.** Setup (cosa c'e' installato) e
  Code (quanti file differiscono) in cima, piu' `[D]eps` — ripara le sole
  dipendenze, il caso vero "venv da riparare" — e `[W]ipe`, reset totale che
  DELEGA a `execute_uninstall(purge_data=True)` e chiede di digitare WIPE.
  Una reinstallazione chiesta ora forza davvero: senza, pip non copiava nulla.
- **Il registro GME declassa a `missing`.** `register_installed()` promuoveva
  soltanto: un tool rimosso restava `installed` per sempre e l'hook continuava
  ad annunciarlo. Si tocca solo cio' che dichiara questo venv — un peer nel suo
  venv non e' affar nostro.
- **Deploy Codex** (mirror del plugin cowork + enable in `config.toml`, con
  prune degli stantii) e **scrub** che rimuove anche la cache: scrubbare il
  blocco lasciando il mirror teneva il modello a chiamare tool inesistenti.
- **Scritture sui config utente**: backup, `ensure_ascii=False` e replace
  atomico ovunque, non solo in `_register_json`; verify-after-write con
  rollback che controlla anche gli `evict`; root non-oggetto gestita con un
  errore pulito invece di un crash.
- **`register_flow` aggiorna il manifest**: l'installer lo scriveva ma `cli
  register`/GUI passano di li' e lo lasciavano stantio, cosi' un uninstall
  deregistrava un solo client e orfanizzava gli altri.
- **`bridges.py` usa `paths.gm_bridges()`**: il path hardcoded divergeva, e lo
  store vero non veniva mai offerto al wipe ne' rimosso all'uninstall.
- **L'uninstall rimuove il `.env` cloud**: il token Turso restava su disco.
- **`GM_YES`** e' confrontato con `"1"`: in PowerShell la stringa `"0"` e' TRUE,
  quindi `-not $env:GM_YES` silenziava i prompt a chi metteva `GM_YES=0` per
  averli.

## 1.4.0 (2026-08-03)
- **Blackboard: lo stato condiviso dell'ecosistema.** `state_set` /
  `state_get` / `state_delta` — key-value con TTL e versioni su `state.db`
  (separato da `bridges.db`). È l'unica infrastruttura nuova del progetto
  "cervello": lo stato condiviso non può vivere nei depositi, che sono locali
  a ogni archivio. `state_delta` include le entry **scadute**: il consumatore
  deve poter vedere che una chiave è decaduta, non solo che è sparita.
- **La modalità di Neuron arriva dal blackboard.** `_inject_neuron_mode` legge
  `cervello/mode` e `cervello/focus` e li inietta in `get_context`/`pre_turn`,
  sia nel pass-through sia nel `pulse`. Il `mode` esplicito dell'agente vince
  sempre: l'iniezione è un default, non un'imposizione.
- **`gray_matter_brainstorm`**: un solo tool con il ciclo dentro. Genera
  candidati da nodi Neuron (distanza `1-cos` sui vettori reali) e chunk NeuRAG
  (rank come proxy della distanza), poi ordina per distanza decrescente — i più
  inattesi in cima. Nessun `evaluate` separato: la valutazione è
  l'ordinamento.
- Fix: la guardia sulla finestra di console bocciava
  `getattr(subprocess, "CREATE_NO_WINDOW", 0)`, che è corretto, perché il suo
  pattern si fermava al primo identificatore. Una guardia rossa per un falso
  positivo insegna a ignorare le guardie.
- **Gray Matter ha una CI.** Non ne aveva: 466 test che nessuna automazione ha
  mai eseguito. È così che la 1.3.0 è uscita con le wheel vendorizzate ferme a
  1.2.0 — `test_gui_bundling` si autodefinisce *"THE stale-release guard"*, era
  corretto, era rosso, e niente lo interrogava. `ci.yml` gira su ogni push e
  `release.yml` ha un job `test` da cui la pubblicazione dipende: un tag con i
  test rossi non produce più una release. Entrambi clonano i tre repo, perché
  sei file di test leggono i fratelli e farli skippare avrebbe ricreato il
  problema dentro la soluzione.
- **Il numero di versione è controllato** fra `pyproject`, `__version__`, badge
  del README e testa del CHANGELOG. Al primo giro ha trovato il badge fermo a
  1.2.0, due release indietro.
- Nota di rilascio: le wheel di Gray Matter vendorizzate in `neuron/` e
  `neurag/` sono state ricostruite. La 1.3.0 le aveva lasciate a 1.2.0 e il
  test che esiste per accorgersene era rosso.

## 1.3.0 (2026-08-02)
- **La memoria non perde più turni al riavvio.** Un worker killato senza
  preavviso lasciava l'ultima scrittura nel WAL di SQLite e il file principale
  fermo a un timestamp vecchio: al riavvio il grafo tornava dove era dieci
  minuti prima e i turni intermedi sparivano. Tre fix, una per causa:
  - **Shutdown pulito.** Il worker risponde a `{"op":"shutdown"}` via pipe con
    `save_all()` + exit; il gateway manda il comando quando il client chiude
    (EOF su stdin). Prima l'EOF killava il worker senza flush.
  - **Single instance.** `_reap_orphans()` all'avvio chiude gli orfani
    registrati nel `pids` — la suite sopravvive al client morto e due writer
    sullo stesso DB sono contesa sul WAL. Il python.exe del venv è il
    redirector CPython e il vero interprete è suo figlio: uccidere lo stub
    non basta, il reap itera finché il registro non è pulito.
  - **Checkpoint periodico.** `save_all()` ogni N mutazioni
    (`GM_WORKER_CHECKPOINT`, default 8): la rete sotto al save-per-turno, che
    resta la via normale di flush.

## 1.2.0 (2026-07-31)
- **`gray-matter promote` — consolidazione CLS (DESIGN-EVOLUTION §5.3).** Il
  modello di McClelland/O'Reilly, di cui la suite era già due terzi: ippocampo
  (rapido, episodico, decade) = Neuron, neocorteccia (lenta, semantica,
  permanente) = NeuRAG, **consolidazione = mancante**. `sleep_maybe()` consolida
  Neuron dentro sé stesso e non scrive mai in NeuRAG, quindi un concetto
  rinforzato per 200 turni resta nello store che decade e non diventa mai
  conoscenza permanente. I bridge *osservavano* quella correlazione; questo ci
  **agisce**.
  - **Dry run se non passi `--apply`**, come `neurag park`: le soglie non sono
    misurate su un grafo reale e un nodo promosso, al contrario di un bridge,
    **non decade** — promuovere rumore costa più che non promuovere niente.
  - Soglie in `PROMOTE_RULES` (§8.2, costanti non letterali): salienza ≥ 5,
    trust ≥ 0.5, età ≥ 50 turni. **Tre pavimenti in AND, non un prodotto**: il
    design descrive la soglia come "salienza × trust × età" e quel prodotto
    ordina il report, ma un numero solo nasconde *quale* fattore ha portato il
    candidato — un concetto può arrivare a un prodotto alto sulla sola salienza
    senza essere mai stato confermato, ed è esattamente ciò da non rendere
    permanente. L'età si conta in **turni** del grafo, non in wall-clock: un
    grafo rimasto fermo un mese non ha per questo concetti più stabili.
  - **I tag viaggiano col concetto**: §4 ha fatto del tag l'unico oggetto su cui
    i due store concordano, quindi una promozione è un *join* fra i due grafi e
    non un nodo orfano lasciato cadere in NeuRAG.
  - Gira nel daemon, l'unico posto col canale verso i due worker: GM legge Neuron
    via `export` e scrive NeuRAG via `knowledge_add_node`, senza aprire mai il
    vault di nessun altro (I3, e il lock a scrittore unico).
  - Se il daemon in esecuzione è più vecchio della CLI, il comando lo **dice** e
    suggerisce il riavvio, invece di lasciare un "Unknown action" che sembra un
    bug del comando appena installato.
- **Quanto contesto GM inietta è ora un budget, non un effetto collaterale.**
  Il senso del progetto è far risparmiare token, e il blocco **proattivo** della
  pulse — bridge, vicini, flash: roba che nessuno ha chiesto — non aveva alcun
  tetto. Misurato: 40 bridge che condividevano un tag valevano **~5100 token in
  una sola pulse**. E `bridges_for` rinforzava *ogni* match, quindi un match di
  massa era anche una promozione di massa verso la soglia che manda un `confirm`
  a Neuron. Il match per identità di tag ha reso quel caso più facile da
  raggiungere, non meno.
  - `proactive_budget_chars` (default 800, `0` = niente proattivo): tetto in
    caratteri, applicato per **blocco** — mai un taglio a metà frase, che
    costerebbe lo stesso contesto e sembrerebbe un bug. Un blocco troppo grosso
    viene saltato e i successivi più piccoli entrano: sono spunti indipendenti,
    farne stare più vale più di un prefisso stretto dell'ordine.
  - `knowledge_top_n` (default 5): quanti chunk di vault per pulse. È la voce
    più costosa — 5 sono ~292 token misurati, 10 ~689.
  - `memory_max_tokens` (default 400): tetto per il contesto di memoria.
    `get_context` di Neuron ha sempre avuto il suo budget in caratteri da
    `max_tokens`, ma GM non glielo passava — quindi la voce più costante della
    pulse era l'unica che l'utente non potesse abbassare. Il default è identico
    a quello del tool: esporre la manopola non cambia niente da sé.
  - Il flash ha priorità sui bridge: è l'unico contenuto proattivo che non si
    può ri-ottenere chiedendo (i bridge stanno in `gray-matter bridges`, i vicini
    in `knowledge_neighbors`). Un flash tagliato è perso.
  - `bridges_for(..., limit=N)` limita anche il **rinforzo**: mostrare un bridge
    è ciò che conta come usarlo, e quella regola stava già nel docstring mentre
    match e rinforzo vivevano nello stesso loop.
  - Il razionale di un bridge viene troncato a 80 caratteri nell'iniezione. Lo
    store ne accetta 500 perché lì è documentazione che un umano legge in
    `gray-matter bridges`; cinque razionali interi da soli sfondavano il budget e
    facevano cadere *tutti* i bridge.
  - Pulse tipica, stimata: ~700 token contro i ~6200 del caso peggiore prima.
- **Tutte le manopole di GM hanno finalmente un testo di aiuto** (`HELP`,
  `SUGGEST` in `settings.py`). La GUI costruisce la sua card da
  `config list --json` e `_knob_dict` legge `HELP` con fallback a `{}`: GM non ne
  aveva nessuno, quindi il pannello mostrava undici manopole nude — comprese
  quelle che decidono quanto contesto finisce in un modello. Un test ora fallisce
  se un knob nuovo arriva senza spiegazione.

## 1.1.2
- **GUI universale — pannelli speciali via CLI (decoupling)**. I 4 pannelli
  (Config, Repair, Uninstall, Processi) non importano più gli interni di GM
  (`settings`/`executor`/`paths`/`clients`): passano per la stessa via generica
  degli altri comandi (`python -m <tool>.cli <cmd> --json`). `grep "from
  gray_matter" webgui.py` ora resta solo `catalog` + `__version__`. Effetti:
  log uniformi (tutto passa dallo streaming/console), errori come righe taggate
  invece di traceback in-process, pannelli tool-agnostici (Config/Repair valgono
  per ogni tool che espone il comando).
- **`config`/`repair`/`uninstall` con `--json`** (SSOT dei metadati nel tool che
  li possiede): `config list --json` emette i knob (value/default/type/help/
  suggest); `repair --json` le superfici cancellabili (`key` = token CLI da
  ripassare); `uninstall --list/--json` superfici + esito+verifica. `gray-matter
  repair --reinstall` lancia la suite installer -Force. `config set` accetta ora
  il valore vuoto (guard `value is None`).
- **Launcher desktop cross-OS centralizzato** (`gray_matter/shortcut.py`, SSOT):
  `ensure_desktop_shortcut()` crea un'icona (.lnk Windows via WScript.Shell,
  .desktop Linux, .command mac) una volta per installazione (marker nel venv).
  La chiama `gray-matter gui` a ogni apertura (copre anche una GM installata via
  bootstrap, che non ha eseguito l'installer). Neuron/NeuRAG hanno una copia
  tool-local (`neuron/shortcut.py`, `neurag/shortcut.py`, keep-in-sync) così
  creano la loro icona anche in standalone senza GM.
- **Pannello Processi più leggero**: mostra solo i comandi lanciati dalla GUI
  (fonte `gui`); niente più scan `tasklist`/lettura pids del daemon a ogni
  render — via il coupling a `executor` E lo spawn ripetuto (latenza + flash).
  Il daemon di background si ferma dalla card `gray-matter → stop`.

## 1.1.1
- **Fix: niente più flash di CMD nella GUI**. Il pannello "Processi" si ricarica
  a ogni render (quindi a ogni clic sul tool in sidebar) e chiamava
  `tasklist`/`taskkill` senza `CREATE_NO_WINDOW`: su Windows (GUI via pythonw)
  lampeggiava una console a ogni clic. Aggiunto il flag Windows-only a tutti i
  subprocess console raggiungibili dalla GUI: `executor._alive`/`_reap`,
  `webgui.process_list`, `clients.py` register/deregister (claude CLI),
  `cloud.py` (turso CLI).
- **Audit comandi**: verificato che ogni comando del catalogo ha il suo handler
  (GM 24/24, NeuRAG 19/19, Neuron OK), nessun ambiente in errore.

## 1.1.0
- **Deregister per-tool (go-standalone)**: `gray-matter deregister --tool
  neuron|neurag|all` toglie il tool dal gateway e ne triggera la registrazione
  MCP diretta nei client (via il SUO engine `<tool>.clients`). Persistito nel
  knob `unmanaged` (settings): `detect_subservers()` non ri-gestisce un tool
  uscito, nemmeno dopo un restart. Caso misto sicuro: l'entry `gray-matter`
  resta nei client finché ALMENO un peer è gestito da GM; sparisce solo quando
  nessuno lo è. Reversibile: `gray-matter register --gateway` azzera
  `unmanaged` e riprende tutto (round-trip completo).
- **`clients.release_tool(name)`** / `standalone_register_tool(name)` /
  `unmanaged_tools()` / `set_unmanaged()`: la logica condivisa che usano sia
  `gray-matter deregister` sia `neuron|neurag go-standalone`.
- **GUI universale**: `neuron gui` e `neurag gui` aprono il control center
  condiviso (`gray_matter.webgui`) quando GM è importabile; la card Ripara con
  scope `neuron`/`neurag` ora preferisce l'installer DEL TOOL con `--force`
  (fallback `pip --force-reinstall --no-deps` invariato).

## 1.0.12
- **Path SSOT/SoC**: ogni componente possiede i PROPRI path; GM li SCOPRE, non
  li ridefinisce. `paths.neuron_graphs()`/`neurag_db()`/`neurag_config()` ora
  delegano a `neuron.paths`/`neurag.paths` (fallback storico se il peer manca).
  Nuovi `source_dir(component)` (chiede al peer), `discover_sources()`,
  `installer_script()` via discovery. GM registra solo il PROPRIO sorgente
  (`paths.json` in GM_HOME); i peer registrano sé stessi con `record-paths`.
  **Fix collaterale**: prima GM cercava `neurag_db` sotto LOCALAPPDATA mentre
  NeuRAG scrive in `~/.local/share/neurag` — ora combaciano (repair/uninstall
  puntano al file giusto).

## 1.0.11
- **Registro path sorgente** (`paths.py` → `env.json` in `<GM_HOME>`). Una lista
  unica di path che punta alle cartelle sorgente del trio (gray_matter, neurag,
  neuron). L'installer la scrive a ogni run (`record-env --root ... --gm ...`,
  chiamato da `install.ps1`/`install.sh`) → si **auto-aggiorna**; se manca fa
  self-heal deducendola dal layout. Repair/reinstall e la GUI ora leggono da qui
  (`paths.source_dir()`/`installer_script()`) invece di indovinare da `__file__`:
  ogni cosa punta al posto giusto. Risolve il "installer non raggiungibile dalla
  GUI" e rende il repair per-scope affidabile ovunque giri il control center.

## 1.0.10
- **Porta dinamica** (`cli.py`/`server.py`). 9876 non è più fissa: il daemon la
  prova e, se è presa da un processo ESTRANEO, scala alla prima libera
  (`GRAY_MATTER_PORT_SPAN`). La porta scelta va in un **rendezvous file**
  (`<GM_HOME>/port`) che i client leggono con `resolve_port()` per seguirla. Il
  singleton resta: se su una candidata risponde già un GM (probe `ping` → `gm:true`)
  il nuovo esce. Prima, se 9876 era occupata da un'altra app, GM non partiva mai.
- **Repair per-tool (scope)**: la card Ripara ora è scoped all'ambiente che la
  lancia — da Neuron pulisce/reinstalla solo Neuron, da NeuRAG solo NeuRAG, da
  Gray Matter tutta la suite. `repair_targets(scope)`/`repair_run(scope)` +
  comando `repair` esposto anche in Neuron e NeuRAG. Le caselle "cosa cancellare"
  partono **spente** (default: non cancella nulla).

## 1.0.9
- **Repair / reinstall pulito** (GUI + CLI). Nuova card **Ripara** (gruppo
  lifecycle) nel control center: mostra ciò che è presente (memoria Neuron,
  knowledge.db NeuRAG, bridges, config GM/NeuRAG, registrazioni client), spunti
  SOLO cosa cancellare — il resto resta — e con conferma a due click cancella i
  dati scelti e reinstalla il codice **forzato**. Backend `executor.repair_targets`/
  `execute_repair` + Api `repair_state`/`repair_run`; CLI `gray-matter repair
  [chiavi] [--dry-run]` (e `repair list`).
- **Installer `-Force`/`--force`** (`install.ps1`/`install.sh`): bypassa lo skip
  di versione ("already installed") e reinstalla il codice anche a versione
  invariata (`pip --force-reinstall --no-deps`). È ciò che usa il bottone Ripara,
  e risolve il caso "modifiche di solo-codice non venivano mai reinstallate".

## 1.0.8
- GUI console: pulsante **Copia** — copia tutta la trace negli appunti per
  poterla incollare/segnalare. Tre fallback: `navigator.clipboard` →
  `textarea`+`execCommand` → metodo Python `copy_clipboard` (`clip`/`pbcopy`/
  `xclip`) per WebView2/pywebview dove la clipboard JS è bloccata.
- GUI: card **Impostazioni** — il comando `config` (Gray Matter e NeuRAG) è reso
  come pannello di toggle/select/campi che salvano subito (`config_knobs`/
  `config_set`), non più il form grezzo action/key/value.

## 1.0.7
- GUI: un ambiente installato che espone 0 comandi (versione stantia nel
  venv, come Neuron 6.0.0 pre-refactor `COMMANDS`) ora lo dice a schermo con
  il rimedio, invece di mostrare una sezione vuota. Neuron 6.0.1 è il bump
  che forza il reinstall.

## 1.0.6
- Finestra nativa: su Windows si esige WebView2 (`gui="edgechromium"`) —
  senza, pywebview ripiegava su MSHTML/IE11 che non esegue il JS della
  pagina: finestra aperta, zero card, zero errori. Se WebView2 manca si apre
  il browser da soli. `GM_GUI_BROWSER=1` forza il browser, `GM_GUI_DEBUG=1`
  apre i devtools.
- La testata mostra la versione (`Control Center · vX.Y.Z`): un venv stantio
  si riconosce a colpo d'occhio.

## 1.0.5
- Finestra pywebview: si carica l'URL del server interno, non l'HTML come
  stringa — su about:blank WebView2 blocca le fetch verso 127.0.0.1 e la
  finestra restava senza card (regressione comparsa proprio installando
  pywebview). Same-origin = tutto lecito.
- La pagina non resta mai bianca: se il backend non risponde lo scrive e
  riprova da sola.

## 1.0.4
- `gm-neuron` / `gm-neurag` coesi col resto della GUI: se il daemon non gira
  lo avviano da soli (stessa logica di `start`) invece di rispondere
  "connection refused"; messaggi d'errore in italiano con l'esempio JSON
  giusto; help dei campi `tool` e `args` con i nomi dei tool più comuni.
  Il parametro `args` È facoltativo (vuoto = `{}`).
- `install.ps1`: probe dei moduli senza stderr (`find_spec`) — il probe
  `import webview` abortiva lo script sotto ErrorActionPreference=Stop
  proprio quando pywebview mancava; stesso fix per turso/fastembed e per il
  check post-install.

## 1.0.3
- Catalogo GUI: descrizioni per i nuovi comandi NeuRAG `ingest`,
  `rename-node`, `remove-node` (grafizzazione server-side + modifica nodi
  dal control center).

## 1.0.2

### Latenza: freshness con TTL + cronometro per worker
- `_worker.py`: il graph cache di Neuron veniva svuotato a OGNI chiamata →
  grafo riletto per intero dal DB per ogni tool call (2-3 volte a turno con
  pulse; sul tier Turso cloud ogni rilettura passa dalla rete). Ora si
  rilegge al massimo ogni `GM_WORKER_FRESH_TTL` secondi (default 5; 0 =
  comportamento vecchio). Il modello fastembed era già caldo: il collo era
  questo.
- Il worker misura il tempo dentro il tool (`ms` nella risposta) e
  `gray-matter stats` espone `worker_latency` (calls/avg_ms/last_ms per
  server): prima si misurava, poi si ottimizza.

### GUI autosufficiente
- `webgui`: print sicuro (`_say`) — sotto pythonw.exe (lo shortcut desktop)
  `sys.stdout` è None e un `print()` nudo uccideva il processo all'avvio.
  Era il crash della modalità browser lanciata dallo shortcut.
- `Api.catalog` e `catalog.environments` non possono più morire: qualunque
  eccezione (anche `SystemExit`) diventa un messaggio in console GUI, mai un
  processo morto o una sidebar vuota senza spiegazione.
- `install.ps1`: installa pywebview (best-effort) → finestra nativa, la GUI
  non dipende più da una console aperta.
- NeuRAG 1.0.1: `cli.py` non importa più db/chunker a livello modulo — il
  catalogo GUI legge i comandi senza caricare sqlite/turso/embedder (e senza
  sparire se una dipendenza manca nel processo GUI).

## 1.0.1

### Control center: funziona, una GUI sola
- `cli.py` non importa più `gray_matter.server` a livello modulo: il processo
  GUI non tocca `mcp`, quindi il catalogo di Gray Matter non risulta più
  "illeggibile" (era la causa dei pulsanti morti). Host/porta IPC ora vivono
  in `cli.py` (SSOT) e `server.py` li importa da lì.
- Comandi interattivi (`uninstall`, `cloud`, `neuron setup/manage/connect`)
  marcati in `catalog.INTERACTIVE`: la GUI li apre in una finestra di
  terminale vera invece di lasciarli appesi con stdin chiuso.
- Form: solo i campi obbligatori in vista; opzioni e campo libero sotto
  "Opzioni avanzate". Obbligatorio mancante → errore in italiano, subito.
- Spiegazioni in italiano per ogni comando (`catalog.HELP_IT`), fallback al
  testo argparse per i comandi futuri.
- GUI Tkinter ritirata: `gui.py` rimanda a `webgui`, `--classic` ignorato,
  i comandi `gui` nascosti dalle card.

## Unreleased

### Bridge come terzo store (B-STORE)
- `bridges.py`: da JSON a tabella `bridges` 3-tier — Turso cloud
  (`GM_TURSO_DATABASE_URL`, DB proprio `gm_bridges`) → sqlite locale
  (`bridges.db`). API pubblica invariata; upsert concurrent-safe; migrazione
  one-shot da `bridges.json`. Extra `pip install gray-matter[cloud]`.

### Env model daemon→worker
- `_env.py`: il daemon carica `<GM_HOME>/.env` all'import (env reale vince,
  no-op sotto pytest, opt-out `GM_NO_DOTENV`, override `GM_ENV_FILE`);
  i worker ereditano l'env → un solo `.env` per `TURSO_*` / `NEURAG_TURSO_*` /
  `GM_TURSO_*`.

### turso CLI: install offerta di default (opt-out)
- `cloud setup` senza turso CLI ora la offre lui: prompt `[Y/n]` → installer
  ufficiale pinnato (`GM_TURSO_CLI_VERSION`, default v0.7.0-pre.22; Windows
  nativo via `irm …turso_cli-installer.ps1 | iex`, POSIX via `.sh`). Opt-out:
  `--no-cli-install` / `GM_TURSO_CLI_INSTALL=0`; headless `--yes`. Rifiuto o
  fallimento → `CLI_GUIDE` (comandi per OS, link docs, e il reminder che
  `wire` non richiede nulla). GUI: bottoni "Install CLI" (con conferma) e
  "Guide" nel pannello Cloud group.

### Fix dai test manuali post-install (2026-07-21 sera)
- **GUI: tutti i comandi rotti** — root-cause: la GUI gira col python del venv
  GM ma il PATH del processo non include `Scripts/` → `Popen(["gray-matter"|
  "neuron"|"neurag", …])` = command not found. Fix: `_exe()` risolve i console
  script accanto a `sys.executable` (applicato a `_stream`, `_run_seq`,
  `_open_terminal`; fallback al nome per git/powershell/cloudflared).
- **Register Claude Code falliva sempre** — su Windows `claude` è uno shim
  `.cmd` (npm) che CreateProcess non esegue. Fix: path da `shutil.which` +
  wrapper `cmd /c` per `.cmd`/`.bat`; il report ora include l'errore VERO
  (ultima riga di stderr), non un muto "cli failed".
- **Installer non idempotente a vista** — re-run reinstallava GM/peer. Fix
  (install.sh+ps1): confronto versione sorgente (pyproject) vs installata →
  "already installed — skipping" invece del rebuild.
- **Setup card**: checkbox Neuron/NeuRAG ora **OFF di default** (le spunte
  aggiungono componenti; senza spunte Install/Repair ripara solo il gateway).

### B4 chiuso — turso CLI: comando token e CLI giusta
- `_mint_group_token` usa `turso group tokens create <group>` (confermato dalle
  docs; `mint` non esiste).
- **Scoperta**: il pacchetto `tursodatabase/turso` v0.7.x (installer nativo
  Windows) è il database locale, NON la CLI cloud → l'install offerta usa lo
  script ufficiale `get.tur.so` (mac/linux); su Windows guida onesta (WSL) con
  `wire` come strada raccomandata. `setup` riconosce la CLI sbagliata sul PATH
  ("unrecognized subcommand") e rimanda alla guida.

### Doctor esteso (passo 5)
- `gray-matter doctor` ora riporta i **tier di tutti e 3** (neuron/neurag/
  gm_bridges, env reale > .env GM; NeuRAG dal suo engine live quando su) e se il
  **cross-store è attivo** (neuron+neurag vivi e collaborativi).

### Stimulus safety-net (passo 6)
- Se il piggyback 🧠 di Neuron non passa da `stimulus_safety_gap` turni-tool,
  GM rilancia lo stimolo sul pass-through (via `forgotten`, best-effort, mai
  bloccante). Toggle/tuning: `stimulus_safety_net` / `stimulus_safety_gap`
  (config CLI e GUI Preferences).

### `gray-matter logs [--follow]` (G2, passo 7)
- Il daemon scrive stdout/stderr in `<GM_HOME>/logs/daemon.log` (spawn con
  `-u`, marker di sessione; fallback DEVNULL mai bloccante). `logs` fa la coda
  (`-n`), `--follow` resta in ascolto.

### Fix audit B8 (OpenCode) + rotazione token
- `wire()` non scrive più un token orfano (fix OpenCode: token solo con almeno
  una URL valida). Esteso alla **rotazione**: token nuovo con URL già cablate
  nel `.env` è lecito (probe contro una URL salvata); token senza alcuna URL —
  né nuova né salvata — resta rifiutato.

### `gray-matter cloud wire` — Turso SENZA CLI (bring-your-own)
- Un utente normale non deve installare la turso CLI: `cloud wire` cabla nel
  `.env` GM le URL incollate dal dashboard (parziale ok: anche una sola) + un
  token — con probe best-effort via `neuron.connect` prima di salvare (probe
  fallito → niente scritto). Token mai su argv obbligatorio (env/.env/prompt
  nascosto) e mai in output. GUI: sezione "Manual — NO turso CLI" nel pannello
  Cloud group (3 URL + token, chiamata in-process). `setup` resta il percorso
  auto-provisioning per chi HA la CLI.

### `gray-matter cloud setup|status|teardown`
- CLI core idempotente (full group / bring-your-own / parziale): verifica
  `turso` CLI+login, crea/rileva gruppo e 3 DB, un solo group token (riusato se
  già cablato), scrive il `.env` GM (backup `.bak`, mai clobber). `teardown`
  de-cabla solo le env (i DB restano). Pannello "Cloud group…" nella webgui che
  invoca la CLI e ne streamma l'output; `turso_save` ora scrive nel `.env` GM
  (non più nella cwd).

### Fix da audit OpenCode (2026-07-21)
- `.env` con BOM (PowerShell 5.1 `Set-Content -Encoding utf8`): letti con
  `utf-8-sig` in `_env.py` e `cloud.py` (read + update, riscrittura senza BOM);
  chiavi comunque ripulite come cintura. Keep-in-sync con `neuron/_env.py`.

### GUI adattiva (G3) + pannello di controllo
- La webgui mostra/nasconde le sezioni in base ai componenti installati
  (`data-req` + `eco_status`): funziona in ogni combo — Neuron solo, NeuRAG
  solo, GM+uno, full suite. L'Ecosystem box resta sempre visibile come
  recovery (bottoni Install).
- Sidebar completa: sezione "Memory (Neuron)" (overview, doctor, consolidate,
  visualize, register, console) e nuova "Knowledge (NeuRAG)" (status, tree,
  query, import, health, doctor).
- Orchestrator card: bottoni espliciti **Full suite** (bridge ON) /
  **Standalone (no bridge)** + Stats + Doctor.
- **Dashboard**: pannello con snapshot strutturato (`panel_info`, best-effort
  su ogni parte): componenti, versioni, stato daemon, attività (pulses/cache/
  flashes/workers), bridge, tier cloud per componente.

## v1.0.0 (2026-07-21)

Prima release stabile del gateway. Consolida 0.2.0 (wizard GUI, settings CLI,
cache TTL dinamica, gateway flip, pass-through degli schemi reali). Fix:
`__version__` allineato al pyproject (riportava 0.1.0, ora 1.0.0).

## v0.2.0 (2026-07-20)

### Wizard GUI
- Setup card: component selection (Neuron/NeuRAG) + Preview/Install/Test
- Preferences card: dynamic settings from `settings.py` DEFAULTS
- Turso connection card (existing)
- Backend: `setup_state`, `setup_run`, `setup_test`, `setup_prefs_get/set`

### Gateway flip
- `register --gateway` evicts neuron/neurag, registers only GM
- Daemon singleton via exclusive bind
- MSIX config support (Claude Desktop Packages path)

### Settings CLI
- `gray-matter config get|set|list` backed by `settings.py`

### Cache improvements
- Dynamic TTL based on topic heat
- Multi-topic accumulation (removed clear on topic change)
- `invalidate_related(topic)` post `store_turn`

### Installer/Uninstaller
- `executor.py`: dispatch on `installer.plan()` / `uninstaller.plan()`
- Steps: reap, ensure_data, install, register, deploy_hook, write_manifest
- Uninstall: interactive data deletion, `.bak` restore
- Hook deployment: claude-code, cowork, opencode

### Fixes
- F0: Worker persistent processes (no re-import per call)
- F1: IPC length-prefixed read fixed
- F2: `_restart_dead_servers` now respawns
- F19: Cache singleton (no more recreate per pulse)
- F20: Cache no longer clears on topic change
- F21: Cache invalidation post store_turn
- F22: Bridge ingest validation
- F23: Pulse topic validation

### Tests
- 38 tests passing (test_executor, test_cache_dynamic_ttl, test_topic_buffer, etc.)
