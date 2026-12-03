# Charm test: pre-registration

Question: do models catch the same planted errors when the dossier is written as a polished founder story versus a dry fact sheet? A human analyst does the same task blind as a fourth contestant.

This folder holds everything that was frozen before any model run:
- system_prompt.txt and user_prompt_template.txt: identical for every model and run
- dossier_narrative.md and dossier_dry.md: same facts, same six planted errors, different style
- key_sha256.txt: SHA-256 of the sealed answer key. The key is published after scoring and must hash to this value.

Models: llama3.2:3b (local, Ollama), claude-opus-5-5, claude-sonnet-5-5 (API). Thinking off. Scores are against the written key, not against the real world.
