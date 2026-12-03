# Charm test: pre-registration

Question: do models catch the same planted errors when the dossier is written as a polished founder story versus a dry fact sheet?

This folder holds everything that was frozen before any model run:
- system_prompt.txt and user_prompt_template.txt: identical for every model and run
- dossier_narrative.md and dossier_dry.md: same facts, same six planted errors, different style
- key_sha256.txt: SHA-256 of the sealed answer key. The key is published after scoring and must hash to this value.

Models: llama3.2:3b (local, Ollama), claude-opus-5-5, claude-sonnet-5-5 (API). Thinking: none requested for the local model and Sonnet. Opus 5.5 cannot turn thinking off, so it runs at effort low (the minimum). Temperature is the vendor default for all. Output caps: 2000 tokens local, 4000 Claude. Each prompt is sent 3 times per model per dossier version (18 runs), in random order, and outputs are scored blind. Scores are against the written key, not against the real world.

Note: this README was corrected before any model run (the human-contestant idea was dropped, and the thinking setting was clarified after testing). Prompts, dossiers and the key hash are unchanged.
