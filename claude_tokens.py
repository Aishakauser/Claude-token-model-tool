#!/usr/bin/env python3
"""Claude token counter & model suggestor (CLI).

Usage:
    python claude_tokens.py "your prompt here"
    python claude_tokens.py -f prompt.txt
    cat prompt.txt | python claude_tokens.py
    python claude_tokens.py -f prompt.txt --output-tokens 4000

Pricing/specs current as of July 2026 (platform.claude.com/docs).
Token counts are heuristic estimates; use the API count-tokens endpoint for exact values.
"""
import argparse
import json
import math
import os
import re
import sys
import urllib.request

MODELS = [
    # id, name, $/MTok in, $/MTok out, context, tokenizer, capability tier
    ("fable-5",    "Claude Fable 5",    10.0, 50.0, 1_000_000, "new", 5),
    ("opus-4-8",   "Claude Opus 4.8",    5.0, 25.0, 1_000_000, "new", 4),
    ("sonnet-5",   "Claude Sonnet 5",    2.0, 10.0, 1_000_000, "new", 3),  # intro pricing until Sep 1, 2026 -> $3/$15
    ("sonnet-4-6", "Claude Sonnet 4.6",  3.0, 15.0, 1_000_000, "old", 3),
    ("haiku-4-5",  "Claude Haiku 4.5",   1.0,  5.0,   200_000, "old", 1),
]

CODE_RE = re.compile(r"[{}();=<>\[\]]|=>|def |function |import |const |class ")


def looks_like_code(text: str) -> bool:
    words = max(len(text.split()), 1)
    return len(CODE_RE.findall(text)) / words > 0.25


def estimate_tokens(text: str) -> tuple[int, int]:
    """Return (old_tokenizer, new_tokenizer) token estimates."""
    cpt = 3.4 if looks_like_code(text) else 3.9
    old = math.ceil(len(text) / cpt)
    return old, math.ceil(old * 1.3)  # new tokenizer ~30% more tokens


def classify(text: str) -> tuple[str, int]:
    l = text.lower()

    def has(*ws):
        return any(w in l for w in ws)

    if has("prove", "theorem", "novel research", "frontier", "hardest"):
        return "Frontier reasoning / research", 5
    if has("architect", "refactor", "debug", "multi-step", "agent", "pipeline",
           "strategy", "trade-off", "tradeoff", "root cause"):
        return "Complex reasoning / engineering", 4
    if has("summarize", "summary", "tl;dr", "key points", "extract", "classify",
           "categorize", "translate", "list the"):
        return "Summarization / extraction", 1
    if has("write code", "function", "script", "implement", "fix this bug", "sql", "regex", "api"):
        return "Coding", 3
    if has("essay", "article", "blog", "report", "draft", "email", "rewrite", "story"):
        return "Writing / drafting", 3
    if len(text) < 200:
        return "Short / general query", 1
    return "General task", 3


def api_count(model: str, text: str, key: str) -> int:
    """Exact token count via the free count_tokens endpoint."""
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages/count_tokens",
        data=json.dumps({"model": model,
                         "messages": [{"role": "user", "content": text}]}).encode(),
        headers={"content-type": "application/json",
                 "x-api-key": key,
                 "anthropic-version": "2023-06-01"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["input_tokens"]


def main() -> None:
    p = argparse.ArgumentParser(description="Claude token counter & model suggestor")
    p.add_argument("prompt", nargs="?", help="prompt text (or use -f / stdin)")
    p.add_argument("-f", "--file", help="read prompt from file")
    p.add_argument("--output-tokens", type=int, default=1000,
                   help="expected output tokens (default 1000)")
    p.add_argument("--api-key", default=os.environ.get("ANTHROPIC_API_KEY"),
                   help="Anthropic API key for exact counts (or set ANTHROPIC_API_KEY); "
                        "uses the free count_tokens endpoint")
    args = p.parse_args()

    if args.file:
        text = open(args.file, encoding="utf-8", errors="replace").read()
    elif args.prompt:
        text = args.prompt
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        p.error("provide a prompt, -f FILE, or pipe text via stdin")
        return

    old, new = estimate_tokens(text)
    mode = "estimated"
    if args.api_key:
        try:
            old = api_count("claude-sonnet-4-6", text, args.api_key)
            new = api_count("claude-sonnet-5", text, args.api_key)
            mode = "exact (API)"
        except Exception as e:  # noqa: BLE001
            print(f"[warn] API count failed ({e}); using estimates.", file=sys.stderr)
    task, need = classify(text)

    print(f"\nCharacters: {len(text):,}   Words: {len(text.split()):,}")
    print(f"Tokens ({mode}) — older tokenizer (Sonnet 4.6, Haiku 4.5): {old:,}")
    print(f"Tokens ({mode}) — newer tokenizer (Fable 5, Opus 4.8, Sonnet 5): {new:,}")
    print(f"Detected task: {task}\n")

    header = f"{'Model':<20}{'Fit':<14}{'Cost/run':>10}{'Ctx used':>10}"
    print(header)
    print("-" * len(header))

    best = None
    for mid, name, inp, outp, ctx, tok, tier in MODELS:
        in_tok = new if tok == "new" else old
        out_tok = math.ceil(args.output_tokens * (1.3 if tok == "new" else 1))
        cost = in_tok * inp / 1e6 + out_tok * outp / 1e6
        pct = in_tok / ctx * 100
        if in_tok + out_tok > ctx:
            fit = "won't fit"
        elif need <= tier <= need + 1:
            fit = "BEST FIT"
            if best is None or cost < best[1]:
                best = (name, cost)
        elif tier > need + 1:
            fit = "overkill"
        else:
            fit = "underpowered"
        print(f"{name:<20}{fit:<14}{'$%.4f' % cost:>10}{pct:>9.2f}%")

    if best:
        print(f"\nRecommended: {best[0]} (~${best[1]:.4f}/run) — cheapest model matching the task tier.")
    else:
        print("\nNo model fits cleanly — consider chunking the input.")
    print("Note: Sonnet 5 intro pricing ($2/$10) ends Aug 31, 2026 → $3/$15 after.\n")


if __name__ == "__main__":
    main()
