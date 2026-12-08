---
name: tr2en
description: Translate Turkish text to English with the official Google Cloud Translation API before Claude reads it, keeping code spans untouched. Use when the user wants to send a Turkish prompt to Claude in English (`tr2en -c`), save tokens on large Turkish files or documents, or says "tr2en", "İngilizceye çevirip gönder", "token tasarrufu için çevir".
---

# tr2en

`scripts/tr2en.py` translates Turkish to English with Google Cloud Translation v2.
Code in backticks or ``` fences is never sent to Google and comes back byte-exact.

## Requirements

- `GOOGLE_TRANSLATE_API_KEY` set in the environment (Cloud Translation API key; first 500k characters/month are free).
- If it is missing, tell the user how to get one (see README) and stop. Never print the key.

## Use

Translate and print:

```bash
python3 scripts/tr2en.py "Bu fonksiyon neden yavaş?"
cat notlar_tr.md | python3 scripts/tr2en.py
```

Send a Turkish prompt to a fresh Claude session in English (args after `--` go to `claude -p`):

```bash
python3 scripts/tr2en.py -c "Bu repodaki testleri çalıştır" -- --model sonnet
python3 scripts/tr2en.py -c --tr "..."   # ask Claude to answer in Turkish
```

## When it helps, and when it does not

- Inside a running session, the user's Turkish message is already in context. Translating it again adds tokens. Use tr2en for **new** input: a prompt for `claude -p`, or a large Turkish file you have not read yet.
- Text is sent to Google. Do not run it on secrets, credentials or personal data without the user's OK.
- Turkish-specific nuance (legal terms, idioms, proper names) can be lost. Read the original when exact wording matters.
