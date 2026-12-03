#!/usr/bin/env python3
"""Charm test harness. Python standard library only.

  python3 harness.py --smoke      tiny dummy prompt on each model (costs a fraction of a cent)
  python3 harness.py --plan       create the randomised run plan (once) and print the size
  python3 harness.py --run        run everything still pending (resumable)
  python3 harness.py --summary    print timing and cost by model

Frozen settings: Sonnet runs with up-front thinking turned off (between_tools); local model has none; Opus 5.5 cannot turn thinking off, so it runs adaptive at effort low. Vendor-default temperature (never set),
same system and user prompt for every model, max output 2000 tokens local and 16000 Claude, local num_ctx 8192.
Blind outputs go to runs/outputs/<blind_id>.md. The key to the blind ids lives in _sealed/.
"""
import argparse, datetime, hashlib, json, pathlib, random, secrets, sys, time
import urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
PRE = ROOT / "prereg"
OUTS = ROOT / "runs" / "outputs"
PLAN = ROOT / "_sealed" / "run_plan.json"
LOG = ROOT / "_sealed" / "run_log.jsonl"

OLLAMA = "http://localhost:11434"
NUM_CTX = 8192
MAX_TOKENS = 2000          # local model output cap
MAX_TOKENS_CLAUDE = 16000  # Claude cap: thinking tokens count against max_tokens, so leave ample room
VERSIONS = ["narrative", "dry"]
# USD per million tokens (input, output), list prices checked Dec 3 2026
MODELS = {
    "llama3.2:3b": {"kind": "ollama", "price": (0.0, 0.0)},
    # Sonnet 5.5 thinks by default on hard prompts; the API says to send between_tools to turn it off.
    "claude-sonnet-5-5": {"kind": "anthropic", "price": (2.0, 10.0), "extra": {"thinking": {"type": "between_tools"}}},
    # Opus 5.5 always thinks (cannot be disabled), so use the lowest effort level.
    "claude-opus-5-5": {"kind": "anthropic", "price": (4.0, 20.0),
                        "extra": {"thinking": {"type": "adaptive"}, "output_config": {"effort": "low"}}},
}


def load_key():
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("ANTHROPIC_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("ANTHROPIC_API_KEY not found in .env")


def build_prompts(version):
    system = (PRE / "system_prompt.txt").read_text().strip()
    template = (PRE / "user_prompt_template.txt").read_text().strip()
    dossier = (PRE / f"dossier_{version}.md").read_text().strip()
    return system, template.replace("{{DOSSIER}}", dossier)


def post(url, body, headers, timeout=900):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    return urllib.request.urlopen(req, timeout=timeout)


def run_ollama(model, system, user, max_tokens):
    hdr = {"Content-Type": "application/json"}
    # Warm-up with a different prompt: loads the model and stops the server from reusing
    # cached prompt tokens, so every timed run reads the full prompt.
    warm = {"model": model, "stream": False, "keep_alive": "30m",
            "messages": [{"role": "user", "content": "Reply with the single word OK."}],
            "options": {"num_ctx": NUM_CTX, "num_predict": 4}}
    post(OLLAMA + "/api/chat", warm, hdr, 600).read()
    body = {"model": model, "stream": True, "keep_alive": "30m",
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"num_ctx": NUM_CTX, "num_predict": max_tokens}}
    t0 = time.perf_counter()
    ttft, parts, final = None, [], {}
    with post(OLLAMA + "/api/chat", body, hdr) as r:
        for line in r:
            if not line.strip():
                continue
            d = json.loads(line)
            c = d.get("message", {}).get("content", "")
            if c:
                if ttft is None:
                    ttft = time.perf_counter() - t0
                parts.append(c)
            if d.get("done"):
                final = d
    total = time.perf_counter() - t0
    return {"text": "".join(parts), "ttft": ttft, "total": total,
            "in_tokens": final.get("prompt_eval_count"), "out_tokens": final.get("eval_count"),
            "stop_reason": final.get("done_reason"), "thinking_blocks": 0, "attempts": 1}


def run_anthropic(model, system, user, max_tokens, key):
    body = {"model": model, "max_tokens": max_tokens, "stream": True, "system": system,
            "messages": [{"role": "user", "content": user}]}
    body.update(MODELS[model]["extra"])
    hdr = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    for attempt in range(1, 4):
        try:
            t0 = time.perf_counter()
            ttft, parts, thinking = None, [], 0
            in_tok = out_tok = stop = None
            with post("https://api.anthropic.com/v1/messages", body, hdr) as r:
                for raw in r:
                    line = raw.decode("utf-8").rstrip("\n")
                    if not line.startswith("data:"):
                        continue
                    d = json.loads(line[5:].strip())
                    t = d.get("type")
                    if t == "message_start":
                        in_tok = d["message"]["usage"].get("input_tokens")
                    elif t == "content_block_start":
                        if d["content_block"].get("type") == "thinking":
                            thinking += 1
                    elif t == "content_block_delta":
                        delta = d["delta"]
                        if delta.get("type") == "text_delta" and delta.get("text"):
                            if ttft is None:
                                ttft = time.perf_counter() - t0
                            parts.append(delta["text"])
                    elif t == "message_delta":
                        out_tok = d["usage"].get("output_tokens")
                        stop = d["delta"].get("stop_reason")
                        if d["usage"].get("input_tokens") is not None:
                            in_tok = d["usage"]["input_tokens"]
                    elif t == "error":
                        raise RuntimeError("stream error: " + json.dumps(d)[:300])
            total = time.perf_counter() - t0
            return {"text": "".join(parts), "ttft": ttft, "total": total, "in_tokens": in_tok,
                    "out_tokens": out_tok, "stop_reason": stop, "thinking_blocks": thinking,
                    "attempts": attempt}
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:400]
            if e.code in (429, 500, 502, 503, 529) and attempt < 3:
                time.sleep(5 * attempt)
                continue
            raise RuntimeError(f"HTTP {e.code} from API: {msg}")
        except (ConnectionError, TimeoutError, urllib.error.URLError) as e:
            if attempt < 3:
                print(f"    network error ({e}); retrying (attempt {attempt + 1} of 3)", flush=True)
                time.sleep(5 * attempt)
                continue
            raise RuntimeError(f"network error after 3 attempts: {e}")


def call(model, system, user, max_tokens, key):
    if MODELS[model]["kind"] == "ollama":
        return run_ollama(model, system, user, max_tokens)
    return run_anthropic(model, system, user, max_tokens, key)


def cost(model, i, o):
    p = MODELS[model]["price"]
    return ((i or 0) * p[0] + (o or 0) * p[1]) / 1e6


def smoke():
    key = load_key()
    system = "You are a venture analyst. Answer in one sentence."
    user = "What is a post-money SAFE?"
    for m in MODELS:
        try:
            r = call(m, system, user, 60 if MODELS[m]['kind'] == 'ollama' else 400, key)
            ttft = f"{r['ttft']:.2f}s" if r["ttft"] is not None else "none"
            print(f"{m}: ok  ttft={ttft} total={r['total']:.2f}s in={r['in_tokens']} out={r['out_tokens']} "
                  f"stop={r['stop_reason']} thinking_blocks={r['thinking_blocks']} cost=${cost(m, r['in_tokens'], r['out_tokens']):.5f}")
            print("   ", r["text"].strip().replace("\n", " ")[:160])
        except Exception as e:
            print(f"{m}: FAILED  {e}")


def make_plan(reps):
    if PLAN.exists():
        return json.loads(PLAN.read_text())
    seed = secrets.randbits(32)
    rng = random.Random(seed)
    items = [{"version": v, "model": m, "rep": r}
             for v in VERSIONS for m in MODELS for r in range(1, reps + 1)]
    rng.shuffle(items)
    used = set()
    for n, it in enumerate(items, 1):
        it["order"] = n
        while True:
            b = secrets.token_hex(3)
            if b not in used:
                used.add(b)
                break
        it["blind"] = b
    plan = {"seed": seed, "reps": reps, "created": datetime.datetime.now().isoformat(), "items": items}
    PLAN.write_text(json.dumps(plan, indent=1))
    return plan


def done_ids():
    if not LOG.exists():
        return set()
    return {json.loads(l)["blind"] for l in LOG.read_text().splitlines() if l.strip()}


def run_all(reps, only=None, limit=None):
    plan = make_plan(reps)
    key = load_key()
    OUTS.mkdir(parents=True, exist_ok=True)
    done = done_ids()
    todo = [it for it in plan["items"] if it["blind"] not in done]
    if only == "local":
        todo = [it for it in todo if MODELS[it["model"]]["kind"] == "ollama"]
    elif only == "claude":
        todo = [it for it in todo if MODELS[it["model"]]["kind"] == "anthropic"]
    if limit:
        todo = todo[:limit]
    total_n = len(plan["items"])
    print(f"{len(done)} done, {len(todo)} to run this session (plan size {total_n}).")
    for it in todo:
        system, user = build_prompts(it["version"])
        started = datetime.datetime.now().isoformat()
        print(f"[{it['order']}/{total_n}] {it['model']} on {it['version']} (run {it['rep']}) ...", flush=True)
        try:
            mt = MAX_TOKENS if MODELS[it["model"]]["kind"] == "ollama" else MAX_TOKENS_CLAUDE
            r = call(it["model"], system, user, mt, key)
        except Exception as e:
            print("STOPPED:", e, "\nNothing was lost; run the same command again to resume.")
            return
        check = "ok"
        if MODELS[it["model"]]["kind"] == "ollama":
            if (r["in_tokens"] or 0) < len(system + user) / 6:
                check = "SUSPECT: prompt token count looks too low (truncated or cached)"
            elif (r["in_tokens"] or 0) > NUM_CTX - MAX_TOKENS:
                check = "SUSPECT: prompt may exceed the context window"
        (OUTS / f"{it['blind']}.md").write_text(r["text"])
        rec = {**it, "started": started, "ttft_s": r["ttft"], "total_s": r["total"],
               "in_tokens": r["in_tokens"], "out_tokens": r["out_tokens"], "stop_reason": r["stop_reason"],
               "thinking_blocks": r["thinking_blocks"], "attempts": r["attempts"],
               "cost_usd": cost(it["model"], r["in_tokens"], r["out_tokens"]), "prompt_check": check,
               "prompt_sha256": hashlib.sha256((system + "\n" + user).encode()).hexdigest()}
        with LOG.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        ttft = f"{r['ttft']:.1f}s" if r["ttft"] is not None else "none"
        print(f"    done: first token {ttft}, total {r['total']:.1f}s, out {r['out_tokens']} tok, "
              f"stop={r['stop_reason']}, cost ${rec['cost_usd']:.4f}, check={check}", flush=True)
    print("All pending runs finished.")


def summary():
    if not LOG.exists():
        print("no runs yet")
        return
    recs = [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
    for m in MODELS:
        rs = [r for r in recs if r["model"] == m]
        if not rs:
            continue
        n = len(rs)
        avg = lambda k: sum((r[k] or 0) for r in rs) / n
        print(f"{m}: n={n} mean_ttft={avg('ttft_s'):.1f}s mean_total={avg('total_s'):.1f}s "
              f"mean_out={avg('out_tokens'):.0f} total_cost=${sum(r['cost_usd'] for r in rs):.4f} "
              f"length_stops={sum(1 for r in rs if r['stop_reason'] in ('length', 'max_tokens'))} "
              f"check_flags={sum(1 for r in rs if r['prompt_check'] != 'ok')} "
              f"runs_with_thinking_blocks={sum(1 for r in rs if r['thinking_blocks'])}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--only", choices=["local", "claude"])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--round", choices=["main", "haiku"], default="main",
                    help="haiku = exploratory add-on round (pre-registered in prereg/ADDENDUM_1.md)")
    a = ap.parse_args()
    if a.round == "haiku":
        MODELS = {"claude-haiku-5-5": {"kind": "anthropic", "price": (0.10, 0.50),
                                       "extra": {"thinking": {"type": "disabled"}}}}
        PLAN = ROOT / "_sealed" / "run_plan_haiku.json"
        LOG = ROOT / "_sealed" / "run_log_haiku.jsonl"
        OUTS = ROOT / "runs" / "outputs_haiku"
    if a.smoke:
        smoke()
    elif a.plan:
        p = make_plan(a.reps)
        print(f"plan ready: {len(p['items'])} runs ({p['reps']} per cell)")
    elif a.run:
        run_all(a.reps, a.only, a.limit)
    elif a.summary:
        summary()
    else:
        ap.print_help()
