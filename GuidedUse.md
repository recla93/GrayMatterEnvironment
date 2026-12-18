# Wow, I've got a brain: now what?

The guide for the half hour after the install, for the person who wants to know what to
actually *do*.

---

## What you have

| | What it is |
|---|---|
| **Neuron** | the memory: short facts about your work, kept on your computer |
| **Gray Matter** | the one connector your AI apps talk to; it runs Neuron and the hooks |

At each message the memory is searched and the facts that match are handed to the model. After
a reply, the model saves what is worth not repeating. You do not type commands for this.

**NeuRAG**, the search over your documents, is paused since 2026-12-02 and is not installed.

---

## The first five minutes

**1. Check it is alive.**

```bash
gray-matter doctor
```

Every `[!!]` line comes with its fix on the line below. Restart your AI apps after the install:
they read the tool list only at start.

**2. Give it something to remember.** In a chat, about a real project of yours:

> We chose Postgres over Mongo because we need transactions across orders. Keep it in mind.

**3. Ask in a new chat, in the same project folder.**

> Why did we choose that database?

The memory starts empty. One fact is enough to see it work; it becomes useful after some days
of real work.

---

## When it helps, and when it does not

| It helps when | It does not help when |
|---|---|
| you work on the same project for days, in many chats | the question stands alone (a translation, a recipe, a regex) |
| decisions, causes of bugs and procedures are said in chat and written nowhere | the answer is already in the files the assistant reads |
| you use several AI apps and want them to share what they learned | you want to search a pile of documents: that was NeuRAG |
| you keep repeating the same preferences | the whole job fits in one chat |

**What has been measured, and what has not**

- On our small test sets it finds about six of the ten facts expected, and also
  shows some that are not needed. The numbers, beside plain vector search, are in the
  [Neuron README](neuron/README.md#-benchmarks).
- Not measured yet: a public benchmark, and how much time or how many tokens it saves you.

**What it costs:** about 1 GB of RAM with the default model, 370 MB of disk for that model, and a
short wait at each message (see [Installation](docs/INSTALL.md#prerequisites)). No API key, no subscription.
The recalled facts are text the model reads, so they use some tokens of each message.

---

## Habits that make it better

- **Say the reason.** "Use https" is weak. "Use https: the server refuses websockets" still
  serves in three months.
- **Correct it out loud.** "That is no longer true: we moved to X." The new fact replaces the old
  one.
- **Work in the project's folder.** The folder tells Neuron which project's memory to use. Without
  a project, facts go to the `inbox`.
- **Ask where it comes from.** Each recalled fact has an id, like `#0a1b2c3d`. An answer with a
  source can be checked.
- **Treat an old fact as a clue.** Files change. For anything that matters, ask the assistant to
  check the code.

## What not to do

- **No secrets.** The memory is plain text on your disk and comes back in later chats. No
  passwords, tokens or keys.
- **Do not save everything.** Zero facts is the normal result of a turn. A crowded memory
  shows the wrong things.
- **Do not use it as documentation.** What the team must read belongs in the repository.
- **Do not share one memory with people who should not read all of it.** A shared Turso database
  has no permissions by person ([Team guide](neuron/docs/TEAM.md)).

---

## See it, and clean it

```bash
gray-matter gui                  # the control center: graph, facts, settings, maintenance
gray-matter pending              # what is still open in the current project
gray-matter backup               # a copy now; one a day is made by itself, 7 are kept
```

Nothing is deleted by itself. A replaced fact leaves the recall and stays on disk. To take one
out without replacing it: `gray-matter gm-neuron retire '{"facts": ["0a1b2c3d"]}'` (it can be
brought back with `"restore": true`).

Two honest notes on the control center:

- **Repair closes it.** The installer stops every process of the suite to replace its files, and
  the control center is one of them. Open it again after.
- **A running server keeps its old code** until it restarts. After an update, restart your AI apps.

---

## When something looks wrong

| Symptom | What it usually is |
|---|---|
| it remembers nothing | a new project starts empty; check that you are in the same folder as before |
| it brings back something false | say what is true now: the new fact replaces the old one |
| facts of another project show up | one fact from another project may appear, labelled with its name |
| the assistant never saves | zero facts is normal on small turns; if it lasts for days, run `gray-matter doctor` |
| the tools are missing | restart the AI app, then `gray-matter doctor` |

More: [Troubleshooting](docs/TROUBLESHOOTING.md).
