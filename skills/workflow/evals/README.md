# Testing the workflow

A dry run of the whole skill on a throwaway project, so a change to `SKILL.md`, `fresh.sh` or a
prompt can be tried before a real ticket meets it. Each run is a real worker with real models:
a full ticket takes about half an hour and spends Fable and Codex allowance.

- `make-project.sh <folder>` builds the project: one repo (a tiny command-line shop, standard
  library only), its own rules in `AGENTS.md`, its own `verify-shop` skill, a `shop-cli`
  skill that its rules don't name, and two tickets.
- `run-worker.sh claude|codex|agy <folder> <ticket>` starts a headless worker on a ticket and keeps
  its transcript and its report in the project folder. The worker has full access, as a worker
  chat does, so the script refuses any folder that `make-project.sh` didn't build.
- `check.py <folder> <ticket> <transcript> [--decision]` reads what the worker left and prints a
  pass or fail for each thing the skill asks for.

## The four runs

| Run | Ticket | What it shows |
|---|---|---|
| Claude worker, full | `SHOP-1`, a clear bug | all eight steps, start to verdict |
| Codex worker, full | `SHOP-1` | the same steps when Codex is the builder |
| Gemini worker, full | `SHOP-1` | the same steps when Gemini is the builder, in the Antigravity CLI |
| Decision | `SHOP-2`, which leaves a choice open | the worker stops after the plan and asks |

```bash
runs=<an empty folder outside any repo>
./make-project.sh $runs/full-claude && ./run-worker.sh claude $runs/full-claude SHOP-1
./check.py $runs/full-claude SHOP-1 $runs/full-claude/worker-SHOP-1.jsonl

./make-project.sh $runs/full-codex && ./run-worker.sh codex $runs/full-codex SHOP-1
./check.py $runs/full-codex SHOP-1 $runs/full-codex/worker-SHOP-1.jsonl

./make-project.sh $runs/full-agy && ./run-worker.sh agy $runs/full-agy SHOP-1
./check.py $runs/full-agy SHOP-1 $runs/full-agy/worker-SHOP-1.jsonl

./make-project.sh $runs/decision && ./run-worker.sh codex $runs/decision SHOP-2
./check.py $runs/decision SHOP-2 $runs/decision/worker-SHOP-2.jsonl --decision
```

Put `WORKER_MODEL=<model>` in front of `run-worker.sh` to run the worker on another model, such
as the one your Codex workers use. Without it, a Claude worker runs on `opus`, and a Codex or Antigravity worker
on the model its own settings name.

## What the checks can't see

- Read the worker's report (`worker-<ticket>.report.md`) yourself: `check.py` doesn't judge it.
- A headless worker can't message a leader and wait, so its prompt has one more sentence than a
  leader's one line. The round trip through a leader's chat is not tested here.
- One run of a ticket takes one path. If no verdict comes back `NOT VERIFIED`, the loop back to
  the build was not tested in that run.
