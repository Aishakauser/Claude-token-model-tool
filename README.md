# Claude Token Counter & Model Suggestor

Estimate token usage, per-run cost, and the best-fit Claude model for any prompt. Tracks a self-managed weekly token budget per model (stored in your browser).

## Live app
Enable GitHub Pages on this repo (Settings → Pages → Deploy from branch → main → root) and the tool is served at `https://<username>.github.io/<repo>/`.

## Files
- `index.html` — single-file web app (no build, no server, works offline)
- `claude_tokens.py` — CLI version: `python3 claude_tokens.py "prompt"` or `-f file.txt`; `--api-key` / `ANTHROPIC_API_KEY` for exact counts

## Features
- Token estimates for both tokenizer generations (Sonnet 4.6/Haiku vs Fable 5/Opus 4.8/Sonnet 5)
- Optional exact counts via Anthropic's free `count_tokens` API endpoint
- Per-model cost per run and context-window fit
- Task classification → cheapest capable model recommendation
- Manual weekly usage budgets with localStorage persistence

Pricing/specs current as of July 2026. Not affiliated with Anthropic.
