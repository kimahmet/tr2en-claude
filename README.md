# tr2en — Turkish → English pre-translation for Claude

A Claude Code skill and a tiny CLI that translates Turkish prompts or files to
English with the **official Google Cloud Translation API** before Claude reads
them. Code spans (`inline` and ``` fences) are never sent to Google and come
back byte-exact.

Why: Turkish costs more tokens than English for the same content. This repo
measures how many tokens the translation saves, and what it costs in accuracy,
and puts the numbers next to the scores TÜBİTAK published for the Turkish
**BİLGE** models.

## Install

```bash
git clone https://github.com/kimahmet/tr2en-claude ~/.claude/skills/tr2en
export GOOGLE_TRANSLATE_API_KEY=...   # Cloud Translation API key
```

Get a key: Google Cloud console → enable **Cloud Translation API** →
Credentials → Create credentials → API key → restrict it to Cloud Translation API.
The first 500,000 characters per month are free.

python.org Python on macOS may fail with `CERTIFICATE_VERIFY_FAILED`. Run its
`Install Certificates.command`, or set `SSL_CERT_FILE=/etc/ssl/cert.pem`.

## Use

```bash
python3 ~/.claude/skills/tr2en/scripts/tr2en.py "Bu fonksiyonu hızlandır: \`def yavas(): pass\`"
# -> Speed up this function: `def yavas(): pass`

python3 ~/.claude/skills/tr2en/scripts/tr2en.py -c "Testleri çalıştır" -- --model sonnet   # runs claude -p
python3 ~/.claude/skills/tr2en/scripts/tr2en.py -c --tr "..."                               # answer in Turkish
```

Inside Claude Code, the skill triggers on requests such as "İngilizceye çevirip gönder".

**Limits.** A hook or skill cannot replace a message Claude has already
received, so in a running session translation only saves tokens on *new*
input: a `claude -p` prompt or a Turkish file not yet read. Text goes to
Google: do not send secrets or personal data.

## Benchmark

`bench/run.py` asks the same model the same multiple-choice questions twice:

- **tr**: Claude reads the Turkish question.
- **en**: the question goes through tr2en first.

Sets:

- [`bezir/MMLU-pro-TR`](https://huggingface.co/datasets/bezir/MMLU-pro-TR): MMLU-Pro translated to Turkish, the benchmark family BİLGE reports.
- [`AYueksel/TurkishMMLU`](https://huggingface.co/datasets/AYueksel/TurkishMMLU): native Turkish exam questions.

150 evenly spaced questions per set, 0-shot, answer = one letter.

### Results (Claude Haiku 5.5, 2026-12-08)

| set | n | accuracy tr | accuracy en (tr2en) | Δ | McNemar p | question tokens tr → en |
|---|---|---|---|---|---|---|
| MMLU-Pro-TR | 150 | 66.0 | 70.7 | +4.7 | 0.25 | ~356 → ~233 (−35%) |
| TurkishMMLU | 150 | 82.0 | 80.7 | −1.3 | 0.86 | ~201 → ~128 (−36%) |

- **Tokens:** translation cuts question tokens by about a third. Measured as
  input tokens minus a per-call harness baseline (28,163–28,224 tokens, measured
  separately), so each figure is ±~30 tokens.
- **Accuracy:** no significant change on either set (paired McNemar test).
  The gain on MMLU-Pro-TR may come from undoing an earlier EN→TR machine
  translation; native Turkish questions show no gain.
- **Cost:** 163,167 characters sent to Google (free tier: 500k/month). The
  600 Claude calls were about $0.43.

Raw per-question results: `bench/results/`. Full table: `bench/RESULTS.md`.

### Next to BİLGE

TÜBİTAK BİLGEM published these on [bilge.gov.tr](https://bilge.gov.tr/en/acik-modellerimiz/):

| model | MMLU-PRO |
|---|---|
| Bilge-gemma3-27B-it | 62.64 |
| gemma-3-27b-it | 50.61 |
| Claude Haiku 5.5 + tr2en (this repo) | 70.7 |
| Claude Haiku 5.5, Turkish input (this repo) | 66.0 |

**This is not a like-for-like comparison.** BİLGE's test set, language version,
shot count and prompt are unpublished. Our numbers are 0-shot, letter-only, on
150 questions of a community Turkish translation. BİLGE also reports EN→TR
translation only (COMET-DA 0.9018 on WMT18), not TR→EN. BİLGE is a 27B open
model that runs locally. Haiku is a hosted API model, and tr2en sends your text
to Google. Once BİLGE's weights are released, the same `bench/run.py` questions
can be run on it directly.

```bash
python3 bench/run.py --bench turkishmmlu --n 150 --model haiku
python3 bench/run.py --bench mmlu-pro-tr --n 150 --model haiku
python3 bench/run.py --report
```

## Tests

```bash
python3 -m unittest scripts/test_tr2en.py
```

## License

MIT
