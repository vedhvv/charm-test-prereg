# Results and evidence

Published after blind scoring, on 3 Dec 2026.

- answer_key.md: the sealed key. Check it: `shasum -a 256 answer_key.md` must equal key_sha256.txt in the parent folder.
- outputs/ and outputs_haiku/: every raw model output, named by blind id, exactly as returned.
- run_log.jsonl, run_log_haiku.jsonl, run_plan.json, run_plan_haiku.json: which model, dossier version and run each blind id was, with time, tokens and cost.
- scores/: both blind scorers' scores, plus my own audit of 3 memos.
- invalid_runs/: three first-round Claude runs discarded because my output cap cut them off, kept with the reason.
- results_by_memo.csv: everything above joined into one table.
- ../harness/harness.py: the script that ran the models (reads an API key from a local .env file, not included).
