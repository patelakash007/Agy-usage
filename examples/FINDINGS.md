# Antigravity usage on this phone

Updated 2026-12-25 22:48:49 local time · CLI 1.6.4 · 86 saved quota readings

## At a glance

- **Status:** No confirmed limit change (isolated mismatch) — This check didn't line up cleanly with phone logs — often from Cloud Agents, a reset, or brief meter lag. Wait for a repeat before worrying.
- **Quota left:** Gemini 65.4% 5h (Dec 25, 23:21 · in 32m) · 71.9% week (Jan 01, 00:06 · in 6d 1h) | Claude & GPT 100.0% 5h (Full · idle) · 98.6% week (Dec 28, 02:00 · in 2d 3h)
- **Value & cache:** 770.85M tokens · $347.13 API value · 93.0% overall cache (today 95.3%, +2.3 pts · $6.64 less than avg)
- **Most-used models:** Gemini Helium (High) · 301 calls in active weekly quotas | Gemini 4 Neon (High) · 211 calls in active weekly quotas | Gemini Helium (Medium) · 55 calls in active weekly quotas
- **What changed:** Weekly quota at the same point · Gemini usage went from $10.03 to $23.13 (+130.6%): you made 127.1% more calls (255 → 579) and average cost per call stayed similar ($0.0393 → $0.0400), while caching actually improved (91.0% → 95.3%).

## 1. Live quota & status

| Pool | 5 hours left | Week left | Comparable checks |
| --- | ---: | ---: | ---: |
| Gemini | 65.40% | 71.86% | 53 |
| Claude & GPT | 100.00% | 98.62% | 5 |

Reference limits: Gemini $30/5h and $120/week (4:1). Claude & GPT: ~$2.22/5h and ~$4.45/week (2:1).

<!-- end quick status -->

### Latest check notes

- Gemini 5h vs weekly ratio was 2.94:1 (usually 4.00:1) — single checks can reflect temporary meter lag or Cloud Agent usage.
- Gemini quota dropped more than phone logs explain (live -$4.58 vs phone +$2.63, gap $1.94; implied ~$17.26/5h · ~$50.75/wk vs $30/$120) — possible Cloud Agent / other-device usage, meter lag, or reduced limits.
- Claude & GPT limits not re-checked yet — waiting for a bit more phone usage before the next reset.

### What changed & why

- Weekly quota at the same point · Gemini usage went from $10.03 to $23.13 (+130.6%): you made 127.1% more calls (255 → 579) and average cost per call stayed similar ($0.0393 → $0.0400), while caching actually improved (91.0% → 95.3%).
- Weekly quota at the same point · Claude & GPT usage went from $1.71 to $2.68 (+56.7%): you made 13.0% more calls (69 → 78) and each call cost 38.6% more on average ($0.0248 → $0.0344), while caching actually improved (78.6% → 84.8%).
- Gemini 4 Neon (High) · Reasoning tokens depends on the sample. See Changes for repeat checks.

### Will my usual pace fit each model?

- Gemini Helium (High) · 301 calls in active weekly quotas
- Gemini 4 Neon (High) · 211 calls in active weekly quotas
- Gemini Helium (Medium) · 55 calls in active weekly quotas

### Value & caching

- Lifetime API value on this device · $347.13
- Output + thinking is just 1.15% of your tokens, but 33.9% of estimated cost.
- Overall input cache hit rate is 93.0% (7.0% fresh input).
- Staying on the same model reused 93.9% of input vs. 19.8% after switching models or effort.

## 2. Usage in retained conversations

| Period | Calls | Tokens | Cache hit | Gemini | Claude & GPT | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Since 2026-11-27 | 7,725 | 770,845,013 | 92.96% | $333.84 | $13.28 | $347.13 |
| Today from 12 AM | 580 | 87,383,272 | 95.25% | $23.13 | $0.06 | $23.19 |
| Gemini · 5-hour quota so far (est.) | 149 | 17,432,382 | 93.02% | $4.00 | $0.00 | $4.00 |
| Gemini · Weekly quota so far (est.) | 579 | 87,369,665 | 95.27% | $23.13 | $0.00 | $23.13 |
| Claude & GPT · Weekly quota so far (est.) | 78 | 3,362,141 | 84.79% | $0.00 | $2.68 | $2.68 |

| Token type | Tokens | Estimated cost |
| --- | ---: | ---: |
| Fresh input | 53,651,818 | $133.18 |
| Cached input | 708,290,660 | $96.23 |
| Thinking | 3,556,880 | $47.22 |
| Visible output | 5,345,655 | $70.49 |

Overall input cache hit rate: **93.0%**. Reference rates: `0a7ddc25943e20d4`. Open [the dashboard](../index.html) for charts or [the guide](../README.md) for commands.

<!-- end automatic summary -->
