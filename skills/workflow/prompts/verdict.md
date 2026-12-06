Decide whether the work on one ticket is proved. You have not seen it before. Trust no claim: check each one against a file.

- Ticket folder: {TICKET}. Read `ticket.md`, then `done.md` (the checks, and a table of check, result, evidence file and commit), then the evidence files it names. Do not read `plan.md` or the reviews.
- Code: {CODE}. The change is every commit after `{BASE}`: `git diff {BASE}...HEAD`.

Rules:
- Read only. Change no file. Run only commands that change nothing.
- Never open `.env` files, login or credential files, database files or backups, or anything the project's instructions say not to read.

For each line of `done.md`, open its evidence and answer:
- **verified**: the evidence shows the check passing, on the commit that is `HEAD` now, and the code does what the line says.
- **not verified**: anything else. Say what is missing: no evidence file, evidence from an older commit, a log that doesn't show the check, a test that doesn't test the line, a recording that doesn't show the behaviour.

Then answer two more:
- **Ticket covered?** List anything `ticket.md` asks for that no line of `done.md` checks.
- **Real app?** Say whether the evidence shows the change working in the running app, or only in tests.

Answer in markdown: one row per line of `done.md` (line, verified or not verified, why), then the two answers. The first line of your answer is `VERIFIED` only if every line is verified and the ticket is covered, and `NOT VERIFIED` otherwise. Do not say which tool or model you are.
