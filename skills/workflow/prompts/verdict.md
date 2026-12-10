Decide whether the work on one ticket is proved. You have not seen it before. Trust no claim: check each one against a file.

- Ticket folder: {TICKET}. Read `ticket.md`, then `leader-answers.md` if it is there (what the leader has decided since the ticket was written; where it and the ticket differ, it wins), then `done.md` (the checks, and a table of check, result, evidence file and commit), then the evidence files it names. Do not read `plan.md`, the reviews or the builder's report.
- Code: {CODE}. The change is every commit after `{BASE}` up to `{HEAD}`: `git diff {BASE}...{HEAD}`.

Rules:
- Read only. Change no file. Run only commands that change nothing.
- Never open `.env` files, login or credential files, database files or backups, or anything the project's instructions say not to read.

For each line of `done.md`, open its evidence and answer:
- **verified**: the evidence shows the check passing, it is not too old, and the code at `{HEAD}` does what the line says.
- **waiting**: the row's result starts `Waits:` and names something the builder cannot do alone: a merge, a release, a step that needs the leader's or the user's word, or another ticket. If the builder could have proved the line now, answer not verified.
- **not verified**: anything else. Say what is missing: no evidence file, evidence that is too old, a log that doesn't show the check, a test that doesn't test the line, a recording that doesn't show the behaviour.

Evidence is too old by one rule only, applied as written. It was made on a commit after `{BASE}` that is not `{HEAD}` and does not contain `{HEAD}` (`git merge-base --is-ancestor {HEAD} <that commit>` fails), and `git diff --name-only <that commit> {HEAD}` lists a file that is not a Markdown file. Evidence that passes this rule is not too old, whatever else has happened since. Evidence made on `{BASE}` or before it shows how things were before the change, and has no age.

Then answer two more:
- **Ticket covered?** List anything `ticket.md` asks for that no line of `done.md` checks. An ask that `leader-answers.md` drops or moves to another ticket is covered. An instruction about how to work (don't push, where to report, which column the ticket moves to) is not an ask.
- **Real app?** Say whether the evidence shows the change working in the running app, or only in tests.

Answer in markdown: one row per line of `done.md` (line, verified, waiting or not verified, why), then the two answers. The first line of your answer is one of these and nothing else:
- `VERIFIED`: every line is verified and the ticket is covered.
- `<n> WAITING, REST VERIFIED`: the ticket is covered and every line is verified but `<n>` waiting ones.
- `NOT VERIFIED`: anything else.

Do not say which tool or model you are.
