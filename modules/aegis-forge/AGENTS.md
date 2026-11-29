# Agent instructions

Keep this module a small standard-library adapter. Use Ponytail. Read README.md,
providers.json and conductor/plan.md before editing. Preserve explicit execution,
reviewed plan hashes, managed host configuration and ambiguous-operation holds.
Do not implement another agent, scheduler, browser engine or automatic retry of
side effects. Never ingest user recordings as executable authority.

Run `python -m unittest -v` after behavior changes. Synthetic checks are not
Windows, managed-device, browser or production sandbox acceptance. Keep source
pins and artifact hashes tied to official evidence. Never add generated runtime
payloads, credentials, personal data or raw session histories to Git.
