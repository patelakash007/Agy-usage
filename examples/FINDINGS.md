# Antigravity usage on this phone

Updated 2026-12-25 23:18:13 local time · CLI 1.6.4 · 89 saved quota readings

## At a glance

- **Status:** No confirmed limit change (isolated mismatch) — This check didn't line up cleanly with phone logs — often from Cloud Agents, a reset, or brief meter lag. Wait for a repeat before worrying.
- **Quota left:** Gemini 24.9% 5h (Dec 25, 23:21 · in 3m) · 61.4% week (Jan 01, 00:06 · in 6d 0h) | Claude & GPT 100.0% 5h (Full · idle) · 98.6% week (Dec 28, 02:00 · in 2d 2h)
- **Value & cache:** 793.54M tokens · $354.02 API value · 93.0% overall cache (today 95.3%, +2.3 pts · $7.68 less than avg)
- **Most-used models:** Gemini Helium (High) · 384 calls in active weekly quotas | Gemini 4 Neon (High) · 279 calls in active weekly quotas | Gemini Helium (Medium) · 55 calls in active weekly quotas
- **What changed:** Weekly quota at the same point · Gemini usage went from $15.74 to $30.02 (+90.8%): you made 136.2% more calls (309 → 730) and each call cost 19.2% less on average ($0.0509 → $0.0411), while cache hit rate held steady (95.3% → 95.3%).

## 1. Live quota & status

| Pool | 5 hours left | Week left | Comparable checks |
| --- | ---: | ---: | ---: |
| Gemini | 24.92% | 61.38% | 55 |
| Claude & GPT | 100.00% | 98.62% | 5 |

Reference limits: Gemini $30/5h and $120/week (4:1). Claude & GPT: ~$2.22/5h and ~$4.45/week (2:1).

<!-- end quick status -->

### Latest check notes

- Gemini 5h vs weekly ratio was 3.35:1 (usually 4.00:1) — single checks can reflect temporary meter lag or Cloud Agent usage.
- Gemini quota dropped more than phone logs explain (live -$2.99 vs phone +$2.69, gap $0.30; implied ~$26.99/5h · ~$90.51/wk vs $30/$120) — possible Cloud Agent / other-device usage, meter lag, or reduced limits.
- Claude & GPT limits not re-checked yet — waiting for a bit more phone usage before the next reset.

### What changed & why

- Weekly quota at the same point · Gemini usage went from $15.74 to $30.02 (+90.8%): you made 136.2% more calls (309 → 730) and each call cost 19.2% less on average ($0.0509 → $0.0411), while cache hit rate held steady (95.3% → 95.3%).
- Weekly quota at the same point · Claude & GPT usage went from $1.71 to $2.68 (+56.7%): you made 13.0% more calls (69 → 78) and each call cost 38.6% more on average ($0.0248 → $0.0344), while caching actually improved (78.6% → 84.8%).
- Gemini 4 Neon (High) · Speed depends on the sample. See Changes for repeat checks.
- Gemini 4 Neon (High) · Reply tokens depends on the sample. See Changes for repeat checks.

### Most-used models

- Gemini Helium (High) · 384 calls in active weekly quotas
- Gemini 4 Neon (High) · 279 calls in active weekly quotas
- Gemini Helium (Medium) · 55 calls in active weekly quotas

### Value & caching

- Lifetime API value on this device · $354.02
- Output + thinking is just 1.14% of your tokens, but 33.8% of estimated cost.
- Overall input cache hit rate is 93.0% (7.0% fresh input).
- Staying on the same model reused 93.9% of input vs. 19.8% after switching models or effort.

## 2. Usage in retained conversations

| Period | Calls | Tokens | Cache hit | Gemini | Claude & GPT | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Since 2026-11-27 | 7,876 | 793,542,528 | 93.03% | $340.73 | $13.28 | $354.02 |
| Today from 12 AM | 731 | 110,080,787 | 95.30% | $30.02 | $0.06 | $30.08 |
| Gemini · 5-hour quota so far (est.) | 300 | 40,129,897 | 94.41% | $10.89 | $0.00 | $10.89 |
| Gemini · Weekly quota so far (est.) | 730 | 110,067,180 | 95.31% | $30.02 | $0.00 | $30.02 |
| Claude & GPT · Weekly quota so far (est.) | 78 | 3,362,141 | 84.79% | $0.00 | $2.68 | $2.68 |

| Token type | Tokens | Estimated cost |
| --- | ---: | ---: |
| Fresh input | 54,670,544 | $135.60 |
| Cached input | 729,802,157 | $98.74 |
| Thinking | 3,640,018 | $48.23 |
| Visible output | 5,429,809 | $71.46 |

Overall input cache hit rate: **93.0%**. Reference rates: `20b71ec4dd3abad5`. Open [the dashboard](../index.html) for charts or [the guide](../README.md) for commands.

<!-- end automatic summary -->
