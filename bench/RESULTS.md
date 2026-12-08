# Results

Arms: **tr** = Claude reads the Turkish question; **en** = Google Cloud Translation TR->EN first (tr2en).
Input tokens include a constant harness overhead per call (system prompt, tool list); the tr-en difference is the saving from translation.

| benchmark | model | n | acc tr | acc en | Δ acc | input tok tr | input tok en | tokens saved/question | Google chars |
|---|---|---|---|---|---|---|---|---|---|
| mmlu-pro-tr | haiku | 150 | 66.0 | 70.7 | +4.7 | 28546 | 28423 | 122 | 99766 |
| turkishmmlu | haiku | 150 | 82.0 | 80.7 | -1.3 | 28391 | 28318 | 72 | 63401 |
