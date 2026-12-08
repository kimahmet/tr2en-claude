#!/usr/bin/env python3
"""Benchmark: Claude on Turkish questions directly ("tr") vs. after Google
TR->EN translation ("en"). Same model, same instruction, only the question
language changes.

  python3 bench/run.py --bench mmlu-pro-tr --n 150 --model haiku
  python3 bench/run.py --bench turkishmmlu --n 150 --model haiku
  python3 bench/run.py --report        # writes bench/RESULTS.md

Rows come from the Hugging Face datasets-server API (no extra packages).
Results are appended to bench/results/*.jsonl, so an interrupted run resumes.
"""
import argparse
import ast
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from tr2en import translate  # noqa: E402

LETTERS = "ABCDEFGHIJ"
BENCHES = {
    # Same benchmark family BİLGE reports (MMLU-PRO), machine-translated to Turkish.
    "mmlu-pro-tr": dict(dataset="bezir/MMLU-pro-TR", config="default", split="test"),
    # Native Turkish exam questions: translation cannot "undo" an earlier EN->TR step here.
    "turkishmmlu": dict(dataset="AYueksel/TurkishMMLU", config="All", split="test"),
}
SYSTEM = "You answer multiple-choice questions. Reply with only the letter of the correct option."
INSTRUCTION = "Answer with only the letter of the correct option."


def hf_get(ds, offset):
    """One row from datasets-server, backing off on 429 rate limits."""
    q = urllib.parse.urlencode(dict(ds, offset=offset, length=1))
    for wait in (2, 5, 15, 30, 60, None):
        try:
            with urllib.request.urlopen(f"https://datasets-server.huggingface.co/rows?{q}", timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise
            time.sleep(wait)


def hf_rows(ds, offsets):
    rows = []
    for off in offsets:
        rows.append(hf_get(ds, off)["rows"][0]["row"])
        time.sleep(0.5)
    return rows


def hf_total(ds):
    return hf_get(ds, 0)["num_rows_total"]


def normalize(bench, row):
    if bench == "mmlu-pro-tr":
        return dict(q=row["question"], opts=ast.literal_eval(row["options"]), gold=row["answer"], cat=row["category"])
    return dict(q=row["question"], opts=row["choices"], gold=LETTERS[row["answer"]], cat=row["subject"])


def question_text(item):
    return item["q"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(item["opts"]))


def load_items(bench, n, key):
    """Evenly spaced sample, cached with its translation so reruns cost nothing."""
    path = os.path.join(HERE, "data", f"{bench}-{n}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    ds = BENCHES[bench]
    total = hf_total(ds)
    offsets = [i * total // n for i in range(n)]
    items = []
    for off, row in zip(offsets, hf_rows(ds, offsets)):
        it = normalize(bench, row)
        it["id"] = off
        it["tr"] = question_text(it)
        it["en"] = translate(it["tr"], key)
        items.append(it)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    return items


def ask_claude(prompt, model):
    out = subprocess.run(
        ["claude", "-p", "--model", model, "--tools", "",
         "--system-prompt", SYSTEM, "--setting-sources", "", "--output-format", "json"],
        input=f"{prompt}\n\n{INSTRUCTION}",  # stdin: prompts may start with "-"
        capture_output=True, text=True, timeout=300, cwd=HERE,
    )
    r = json.loads(out.stdout)
    u = r.get("usage", {})
    tokens = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
    m = re.search(r"\b([A-J])\b", r.get("result", ""))
    return dict(answer=m.group(1) if m else None, raw=r.get("result", "")[:200],
                input_tokens=tokens, cost=r.get("total_cost_usd", 0))


def run(bench, n, model, workers):
    key = os.environ.get("GOOGLE_TRANSLATE_API_KEY")
    if not key:
        sys.exit("set GOOGLE_TRANSLATE_API_KEY")
    items = load_items(bench, n, key)
    out_path = os.path.join(HERE, "results", f"{bench}-{n}-{model}.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    done = set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            done = {(r["id"], r["arm"]) for r in map(json.loads, f)}
    jobs = [(it, arm) for it in items for arm in ("tr", "en") if (it["id"], arm) not in done]
    print(f"{bench}: {len(jobs)} calls to go ({len(done)} done)", file=sys.stderr)

    def job(pair):
        it, arm = pair
        try:
            res = ask_claude(it[arm], model)
        except Exception as e:  # keep the run going; failed rows are retried on the next run
            print(f"  id={it['id']} {arm}: {e}", file=sys.stderr)
            return None
        return dict(id=it["id"], arm=arm, gold=it["gold"], cat=it["cat"],
                    correct=res["answer"] == it["gold"], chars=len(it[arm]), **res)

    with open(out_path, "a") as f, ThreadPoolExecutor(workers) as pool:
        for i, rec in enumerate(pool.map(job, jobs), 1):
            if rec:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
            if i % 20 == 0:
                print(f"  {i}/{len(jobs)}", file=sys.stderr)


def summarize(path):
    with open(path) as f:
        recs = [json.loads(l) for l in f]
    ids = {r["id"] for r in recs if r["arm"] == "tr"} & {r["id"] for r in recs if r["arm"] == "en"}
    s = {}
    for arm in ("tr", "en"):
        rs = [r for r in recs if r["arm"] == arm and r["id"] in ids]
        s[arm] = dict(n=len(rs), acc=100 * sum(r["correct"] for r in rs) / len(rs),
                      tok=sum(r["input_tokens"] for r in rs) / len(rs),
                      chars=sum(r["chars"] for r in rs), cost=sum(r["cost"] for r in rs))
    return s


def report():
    lines = ["# Results", "",
             "Arms: **tr** = Claude reads the Turkish question; **en** = Google Cloud Translation TR->EN first (tr2en).",
             "Input tokens include a constant harness overhead per call (system prompt, tool list); "
             "the tr-en difference is the saving from translation.", "",
             "| benchmark | model | n | acc tr | acc en | Δ acc | input tok tr | input tok en | tokens saved/question | Google chars |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    rdir = os.path.join(HERE, "results")
    for name in sorted(os.listdir(rdir)):
        bench, n, model = name[:-6].rsplit("-", 2)
        s = summarize(os.path.join(rdir, name))
        t, e = s["tr"], s["en"]
        lines.append(f"| {bench} | {model} | {t['n']} | {t['acc']:.1f} | {e['acc']:.1f} | {e['acc'] - t['acc']:+.1f} | "
                     f"{t['tok']:.0f} | {e['tok']:.0f} | {t['tok'] - e['tok']:.0f} | {t['chars']} |")
    with open(os.path.join(HERE, "RESULTS.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--bench", choices=BENCHES)
    p.add_argument("--n", type=int, default=150)
    p.add_argument("--model", default="haiku")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--report", action="store_true")
    a = p.parse_args()
    report() if a.report else run(a.bench, a.n, a.model, a.workers)
