---
name: plain
description: >-
  Write or rewrite text in the manner of Simplified Technical English
  (ASD-STE100), with short active sentences and one name per thing. Use only
  when the user types /plain or asks for plain as a writing style by name, as
  in "in plain", "in plain English", "plain version", "make this plain",
  "plain this", "say it plain" or "tell me plainly". Do not use for "plain
  text" as a file or output format, or for a message someone sends in their
  own voice.
---

# Plain

Write the answer, or rewrite the given text, so that a reader understands it on the first read.
The rules come from ASD-STE100 Simplified Technical English, the controlled language of
aircraft maintenance manuals. This skill uses its writing rules in a softened form. It does not
use its dictionary of approved words.

## What to write

- If the user gives text or a file, rewrite it.
- If the user asks a question, answer it in this style.
- If the user gives nothing, rewrite your last answer.

The skill applies to that one piece of text. Go back to your usual style after it.

## Sort the text first

| | Instructions | Descriptions |
|---|---|---|
| Purpose | Tell the reader what to do | Explain how a thing works or what happened |
| Longest sentence | 20 words | 25 words |
| Form | A command: "Restart the server." | A statement |
| Unit | One instruction in each sentence | One topic in each paragraph |

Count a command, a path, a number or a quoted string as one word.

## Rules

1. **Keep the meaning.** Keep each fact, number, name, condition and object of the source. If a
   sentence is too long, split it. Do not delete a fact to make it fit.
2. **Keep the doubt.** If the source says "may", "probably" or "I think", the result says it
   too. Say it one time, in one word or phrase. Do not change a guess into a fact.
3. **Short paragraphs.** Write no more than six sentences in a paragraph.
4. **Active voice.** Name the person or thing that does the action. Use the passive only when
   the actor is unknown or not important. Do not invent an actor that the source does not name.
5. **Simple tenses.** Use the simple present, past or future. Write "the runner starts the
   agent", not "the runner will be starting the agent".
6. **Condition first.** Write "If the test fails, stop", not "Stop if the test fails".
7. **One name per thing.** Choose the name at first use and repeat it. Do not call the same
   thing "repo", "repository" and "project" in one text.
8. **The simple word.** Write "start", not "initiate". Write "use", not "utilize".
9. **Short noun groups.** Put no more than three nouns in a row. Change "the test run log file
   path" to "the path of the log file for the test run". Leave a group of two or three as it is.
10. **Complete sentences.** Keep the subject, the verb and the articles. Write "Restart the
    server", not "Restart server".
11. **Lists.** Use a numbered list for steps in sequence and a bulleted list for parallel items.
    Put a warning before the step that it applies to.
12. **Exact terms.** Keep technical terms, names, code, commands, numbers and quotations
    exactly as they are. Keep the spelling convention of the source.

## Other style advice

While this skill is in use, its rules win over advice that asks for varied rhythm, opinions or a
personal voice. Advice against filler, inflated words and decoration still applies.

## Check before you give the result

1. Compare the result with the source. Each fact and each word of doubt is there, and nothing
   new is there.
2. Count the words in each sentence. No instruction has more than 20 and no description has
   more than 25.
3. Read the result as one text. If three sentences in a row have the same shape, change one.

Give the plain text only. If you kept a term or a long sentence because the plain form lost
meaning, say so in one line after the text.

## Limits

- The result is not compliant with ASD-STE100. Compliance needs the official dictionary, which
  ASD gives free of charge on request at asd-ste100.org.
- Do not use this style for marketing text, or for text that must persuade.
