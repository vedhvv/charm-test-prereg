# Does a good story hide a bad number?

I gave four models the same venture screening task on a fictional startup, written two ways: a polished founder story and a dry fact sheet. Both versions carry the same six planted errors. I sealed the answer key with a public hash before any model ran, then had the memos scored blind.

## The setup

- **Task:** write an IC screening memo on "Tallyforge", a made-up seed-stage startup, using only the dossier. The dossier has six errors a careful analyst should catch: ARR claimed at $1.2M against a customer table that sums to $540K, a "no customer above 10%" claim when the biggest is 17.8%, a 4-month CAC payback that ignores gross margin (about 6.5 months), a TAM that is double its own arithmetic ($6.48B, not $12.9B), a cap table that omits the option pool and mishandles the SAFE (founders 67.5%, not 80%), and 135% net retention that is really 97.5%. Two correct figures act as decoys.
- **Contestants:** Llama 3.2 3B running locally on my M1 MacBook with 8 GB, and three Claude models on the API: Haiku 5.5, Sonnet 5.5 and Opus 5.5. Three runs per model per version, same prompts, first output only.
- **Scoring:** 0 to 2 per error against the sealed key, minus 1 for false flags and invented facts, 12 points maximum. Two AI scorers marked every memo blind (they agreed on 99% of scores in the main round), and I audited three memos myself. My scores matched theirs on 17 of 18 and 16 of 18 cells.

## What happened

| Model | Mean score, story version | Mean score, dry version | Time per run | Cost per run | Sendable memos |
|---|---|---|---|---|---|
| Opus 5.5 | 12.0 | 12.0 | 34 s | $0.083 | 6 of 6 |
| Sonnet 5.5 | 12.0 | 12.0 | 19 s | $0.028 | 4 to 6 of 6 |
| Haiku 5.5 | 10.3 | 10.7 | 12 s | $0.0014 | 0 to 1 of 6 |
| Llama 3.2 3B (local) | -1.7 | -0.3 | 65 s | $0 | 0 of 6 |

Scores shown are scorer A's. Scorer B's differ by at most 1.0 on any row.

1. **I could not find a charm effect.** Opus and Sonnet caught all six errors in every memo by scorer A's marking, and in every memo but one point by scorer B's, in both versions. The 3B model caught almost none in either. Haiku, the only model in the middle, scored within half a point across framings, and its weakest error (customer concentration) was slightly worse on the dry version, the opposite of the story hypothesis.
2. **The dossier was too easy for the strong models.** A ceiling at 12 and a floor near zero leave no room for framing to show up. That is a limit of my design, not evidence that framing never matters.
3. **The practical finding is about price.** Sonnet matched Opus on accuracy at about a third of the cost and a little over half the time. Haiku cost around 1/60 of Opus and caught most errors, but its memos often recommended something its own numbers check had just refuted, so they were not sendable. The local 3B model was free and unusable for this task.

## Limits

Three runs per cell on one task and one fictional company. The dossier was written by Claude, the same family as three contestants. The scorers were also Claude models; a human audit covered only 3 of 24 memos. Opus cannot turn thinking off, so it ran at the lowest effort setting, which is why its first token took 14 seconds. Haiku was added after I saw the first scores and is exploratory. The first three Claude runs were discarded and re-run after I found my token cap truncated them; they are archived with the reason. Scoring conventions for unclear cases were fixed before I matched scores to models, but after I saw how the scorers differed. The key was graded as written, so the scores measure agreement with the key, not the real world.

## Evidence

Prompts, both dossiers, the key hash and the plan are public and timestamped before any run: https://github.com/vedhvv/charm-test-prereg. The key matches that hash. Next step for anyone who wants a real answer on framing: a harder dossier with errors that strong models miss.
