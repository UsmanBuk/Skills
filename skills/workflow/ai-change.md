# A ticket that changes an AI call

Read this at step 1, before you write `done.md`, when the ticket changes what an AI call
produces or how it judges or marks text: a prompt, a model, a judge, a tool an agent can
call, what is retrieved for it. Come back to it at step 6. One output that looks right
proves nothing. The question is how often it is right, on which inputs, compared with what.

## Before you change anything

- **Find the project's eval.** The project's rules, its verify skill or a folder such as
  `evals/` say how to run it. If the project has none, don't build one inside the ticket
  unless the ticket asks for it. Show the change working in the real app, give the line
  about the AI's output a result that starts `Waits:` and names the leader's word on how to
  prove it, and say in your report that the project has no eval.
- **Use real cases.** Cases come from real requests and real failures. A case you invented is
  marked as invented and reported on its own, never mixed into the rate for real cases.
- **Write the pass mark** in `done.md` before the first run: the rate that counts as done,
  and the cases that must not break.
- **Hold out a second input** with a different subject and different sentences. Freeze it
  (`sha256sum`) before you tune, and never tune against it.
- **Measure the base commit.** Run every case several times and keep the output. Without
  this number no change can be judged.

## After the change

- **Run the same cases on the final commit,** the same number of times, through the real app
  where the project can. Check the held-out input's hash, then run it.
- **Report each input on its own:** the rate, the number of tries, the model the call really
  used, and the commit. Never one figure for the whole change. Include the edits a real user
  would make.
- **List what got worse.** A case that passed on the base commit and fails now is named in
  the report, even when the overall rate went up.
- **A difference inside the spread between runs is not a gain.** Write "no clear change".

## What counts as evidence

- A check in code counts as it stands.
- A judge model counts only after its answers were compared with a person's labels. Until
  then the line's result starts `Waits:` and says which labels are missing.
- Labels a model wrote are not a person's labels.
- Outputs and traces stay in the ticket folder. Don't send them to an eval platform or a
  tracing service. A call to the model the project already uses is fine.

## Skills that help

- `agent-evaluation`: the whole loop, from cases to a baseline to the report.
- `write-code-eval`: a check in code, for a rule that code can test.
- `eval-audit`: whether an eval the project already has can be trusted.
- `write-judge-prompt`, `validate-evaluator` and `error-discovery` need a person's labels.
  Ask the leader before you start one.

Where one of these skills disagrees with the project's rules or with this file, the project's
rules and this file win. Evidence stays uncommitted in the ticket folder, and your own
grading is not a person's labels.
