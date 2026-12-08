#!/usr/bin/env python3
"""tr2en: translate Turkish text to English with the official Google Cloud
Translation API (v2), leaving code spans byte-exact, and optionally hand the
English text to `claude -p`.

Usage:
  tr2en "Bu fonksiyonu hızlandır"            # print English
  echo "metin" | tr2en                        # read stdin
  tr2en -c "Bu hatayı düzelt" -- --model haiku   # run claude -p with the translation

Needs GOOGLE_TRANSLATE_API_KEY (Cloud Translation API key).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://translation.googleapis.com/language/translate/v2"
# Fenced blocks first, then inline code: both are sent to Claude untouched.
CODE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
EDGE = re.compile(r"(\s*)(.*?)(\s*)", re.S)


def segments(text):
    """Split text into (is_code, chunk) pairs, in order."""
    parts, last = [], 0
    for m in CODE.finditer(text):
        parts.append((False, text[last:m.start()]))
        parts.append((True, m.group()))
        last = m.end()
    parts.append((False, text[last:]))
    return parts


def _post(body, key):
    req = urllib.request.Request(API, data=body, headers={
        "X-Goog-Api-Key": key,  # header, not URL, so the key stays out of logs
        "Content-Type": "application/x-www-form-urlencoded",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")
        sys.exit(f"tr2en: Google Translate HTTP {e.code}: {msg[:500]}")


def translate(text, key, source="tr", target="en", post=_post):
    """Translate prose chunks in one request; keep code and edge whitespace as-is."""
    parts = segments(text)
    cores = [EDGE.fullmatch(s).group(2) for code, s in parts if not code]
    todo = [c for c in cores if c]
    if not todo:
        return text
    # shortcut: one request, API caps at 128 segments / ~100k chars; chunk if prompts get that big.
    body = urllib.parse.urlencode(
        [("q", c) for c in todo]
        + [("source", source), ("target", target), ("format", "text")]
    ).encode()
    out = iter(t["translatedText"] for t in post(body, key)["data"]["translations"])
    result = []
    for code, s in parts:
        if code:
            result.append(s)
            continue
        lead, core, trail = EDGE.fullmatch(s).groups()
        result.append(lead + (next(out) if core else "") + trail)
    return "".join(result)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    extra = []
    if "--" in argv:
        i = argv.index("--")
        argv, extra = argv[:i], argv[i + 1:]
    p = argparse.ArgumentParser(prog="tr2en", description=__doc__.split("\n")[0])
    p.add_argument("text", nargs="*", help="text to translate (default: stdin)")
    p.add_argument("-c", "--claude", action="store_true", help="run `claude -p` with the translation")
    p.add_argument("--tr", action="store_true", help="ask Claude to answer in Turkish")
    p.add_argument("-s", "--source", default="tr")
    a = p.parse_args(argv)

    key = os.environ.get("GOOGLE_TRANSLATE_API_KEY")
    if not key:
        sys.exit("tr2en: set GOOGLE_TRANSLATE_API_KEY (Google Cloud Translation API key)")
    text = " ".join(a.text) if a.text else sys.stdin.read()
    if not text.strip():
        sys.exit("tr2en: no input")

    en = translate(text, key, source=a.source)
    if a.tr:
        en += "\n\nRespond in Turkish."
    if not a.claude:
        print(en)
        return 0
    # stdin, not argv: a prompt starting with "-" would be parsed as a claude option
    return subprocess.run(["claude", "-p", *extra], input=en, text=True).returncode


if __name__ == "__main__":
    sys.exit(main())
