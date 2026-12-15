---
name: update
description: Give the user a short update on the work this chat leads or runs, with the decisions that need them first, then one line per worker. Use when the user's whole message is the word update, or when they ask a leader chat where things stand, what is running or what it needs from them. Not for a request to update something (a file, a ticket, a package, a document), and not for the report at the end of one task.
---

# Update

The user typed `update`. They run several chats and want to know two things in a few seconds of reading: what is waiting on them, and where each piece of work stands. Collect the facts, then print one update in the layout below and nothing else.

An update is a snapshot. Don't start a check, don't wait for a worker, and don't message one: a message interrupts its work and takes its card off the screen. If something needs a closer look, say so in its line and look after you have answered.

## Collect

The whole update takes under a minute: one run of the script, then you write.

1. Run `scripts/update.py`, in this skill's folder, from your own tmux pane. If it can't tell which session is yours, give it your tmux session's name. It types into no chat. For each worker the roll call enrolled under you it prints:
   - **Its state.** A Claude Code chat is `busy` (in a turn), `idle` (waiting for input) or `shell` (its turn is over and a background command it started is still running, usually a wait), with how long it has been so. A Codex or Antigravity chat has no such record, so read its state off its screen lines.
   - **Its input box, when it is not clear.** Either text someone typed and did not send, or no box at all because a menu or a question is on the screen.
   - **Its "Heads up" card,** when it shows one.
   - **What it last got and last said.** For a Claude Code chat, the last message it got and its last reply. For a Codex or Antigravity chat, the last lines of its screen.

   Its first line has the time: use that one. Its last line gives the accounts' usage limits, when the machine has a usage dashboard. Mention them only when they matter: a worker is stopped at a limit, an account in use is full, or one account has the strongest model left. Say it in that worker's line, or in one line at the end.
2. Add what the script can't see, from this conversation:
   - your own unfinished work, and each subagent or background job you started;
   - questions you asked the user that they have not answered;
   - questions a worker sent you that you have not answered or passed on;
   - choices you made in the user's place since your last update (the leader skill's "A worker's question").
3. Write the update. Don't open transcripts, ticket files or diffs to fill it in. There are three exceptions; the third, a new leader chat, is in the next paragraph. For a worker whose line you would otherwise get wrong, read the end of its transcript (the script prints the path) and nothing more. After a compaction, when you can't tell which of your own choices you have listed, read the entries marked "Decided by the leader" in the open tickets' files for the leader's answers.

When you know too little to say where something stands after a compaction, write "not checked" in that line. Don't rebuild the history first. A new leader chat is different: there, "not checked" on every line tells the user nothing. Before its first update, read the end of the previous leader chat for the same project (its transcript), the project's current-work file and the pull requests merged since that chat ended, and write the update from those.

With no workers, the update covers your own work, in the same layout. Where chats don't run in tmux, collect the same facts the way the machine's instruction files say.

## What needs the user

Put a decision under "Needs you" when work has stopped on it, or will, and it is the user's to make:

- a worker's question that nothing the user has already said answers, and that the leader skill's "A worker's question" does not make yours;
- a step only the user can allow: push, open or merge a pull request, delete, send, install, spend;
- a menu or a question on a worker's screen (the script says "no input box"), such as a permission or trust prompt, which is the user's to answer (the screens a worker shows after its launcher moved it to another account are yours: see the leader skill's "Usage limits");
- work that failed its check and that you would not send back again without their word;
- a choice between two reasonable readings of what they asked for.

A decision you can make yourself is not one of these. Make it. A worker's question you answered in the user's place goes under "Decided for you". Anything smaller goes in that worker's line, if the user would want to know. Don't add a decision to look careful, and don't ask the user to approve work that nothing is waiting on.

Write each one so a few words answer it: the ticket or task, the question in one sentence with its options, what you would do and why in one clause, and what is waiting on it.

## Layout

Print it as markdown, not inside a code block:

```
**Update 14:20** · 2 need you · 2 running · 1 done

**Needs you**
1. SHOP-41: the fix has to remove 212 old orders that have no customer. Delete them, or keep them and hide them? I'd hide them, a delete can't be undone. W1 is stopped on this.
2. SHOP-38 is verified. Open the pull request? I'd say yes.

**Decided for you**
- SHOP-44: an expired coupon gets the line `expired coupon: SPRING`, with no date. W2's pick.

**Workers**
- W1 shop-2 · SHOP-41 · waiting on 1 · 25 min
- W2 shop-3 · SHOP-44 · step 5 of 8, reviews · 40 min in
- W3 shop-4 · idle, cleared

**Done since the last update**
- SHOP-38 · verified, I ran the done check · branch `shop-38`, no pull request yet

Reply like: `1 hide, 2 yes`
```

When nothing needs them:

```
**Update 14:20** · nothing needs you · 1 running

**Workers**
- W2 shop-3 · SHOP-44 · step 6 of 8, verifying · 55 min in
```

- **First line.** The time and the counts. The reader may stop here.
- **Needs you.** Numbered, most blocking first. Leave the block out when it is empty.
- **Decided for you.** Each worker's question you answered in the user's place since your last update, one line: the ticket or task, what you chose, whose pick it was. The user changes one by saying so. Leave the block out when it is empty.
- **Workers.** One line each, in number order: number, session, what it is on, its state, how long, in about a dozen words after the session name. Put workers that have no task on one line together (`W1, W3 · idle, no task`). State words: `working` with what it is doing, `step N of M` when the project's workflow numbers its steps, `waiting on 2` for a decision above, `idle`, `stuck` with the reason. A worker is stuck when it has shown the same error twice, has been quiet much longer than the task should take, or is idle on a question nobody has answered. Add a line for your own work and for each subagent or background job, named for what it does. A worker's line stays on one line: what the user needs beyond it is a decision or a done item.
- **Done since the last update.** What finished since your last update in this chat, or since the chat began. Say for each whether you checked it: "verified, I ran the done check", or "the worker reports done, not checked yet". A worker's reply and its card are claims until you check them. Say where the result is: the branch, the pull request, the file. Leave the block out when it is empty.
- **Last line.** How to answer, with the real numbers. Only when "Needs you" has items.

These are the only blocks, and nothing follows the last one. Keep it under about 15 lines. No greeting, no summary paragraph, no offer of more. Work that no worker is on and that needs no decision is not in the update. Use the names the user uses for tickets and sessions. Times are local.

## When the user answers

"1 hide, 2 yes" answers the numbered decisions of your last update. Act on each one, pass a worker its answer the way the leader skill says, and confirm in one line. If an answer does not fit its question, ask about that one only.
