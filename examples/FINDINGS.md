# Antigravity usage on this phone

Updated 2026-12-25 12:35:20 local time · CLI 1.6.4 · 80 saved quota readings

## At a glance

- **Status:** No confirmed limit change (isolated mismatch) — This check didn't line up cleanly with phone logs — often from Cloud Agents, a reset, or brief meter lag. Wait for a repeat before worrying.
- **Quota left:** Gemini 70.8% 5h (Dec 25, 13:21 · in 46m) · 92.5% week (Jan 01, 00:06 · in 6d 11h) | Claude & GPT 100.0% 5h (Full · idle) · 98.6% week (Dec 28, 02:00 · in 2d 13h)
- **Value & cache:** 711.31M tokens · $332.36 API value 92.8% cache saved $1,706.95 (6.1× budget stretch)
- **Most-used models:** Gemini 4 Neon (High) · 117 calls in active weekly quotas | Gemini Helium (Medium) · 55 calls in active weekly quotas | Claude Sonnet 5.5 (High) · 35 calls in active weekly quotas
- **What changed:** Weekly quota at the same point · Gemini usage went from $5.16 to $8.37 (+62.0%): you made 44.6% more calls (139 → 201) and each call cost 12.1% more on average ($0.0372 → $0.0416), while caching actually improved (85.5% → 96.6%).

## 1. Live quota & status

| Pool | 5 hours left | Week left | Comparable checks |
| --- | ---: | ---: | ---: |
| Gemini | 70.83% | 92.46% | 49 |
| Claude & GPT | 100.00% | 98.62% | 5 |

Reference limits: Gemini $30/5h and $120/week (4:1). Claude & GPT: ~$2.22/5h and ~$4.45/week (2:1).

<!-- end quick status -->

### Latest check notes

- Gemini usage ratio matched (3.81:1) — 5h fell 20.59% and weekly fell 5.40%.
- Gemini quota dropped more than phone logs explain (live -$6.18 vs phone +$5.24, gap $0.94; implied ~$25.45/5h · ~$97.09/wk vs $30/$120) — possible Cloud Agent / other-device usage, meter lag, or reduced limits.
- Claude & GPT limits not re-checked yet — waiting for a bit more phone usage before the next reset.

### What changed & why

- Weekly quota at the same point · Gemini usage went from $5.16 to $8.37 (+62.0%): you made 44.6% more calls (139 → 201) and each call cost 12.1% more on average ($0.0372 → $0.0416), while caching actually improved (85.5% → 96.6%).
- Weekly quota at the same point · Claude & GPT usage went from $1.71 to $2.68 (+56.7%): you made 13.0% more calls (69 → 78) and each call cost 38.6% more on average ($0.0248 → $0.0344), while caching actually improved (78.6% → 84.8%).

### Will my usual pace fit each model?

- Gemini 4 Neon (High) · 117 calls in active weekly quotas
- Gemini Helium (Medium) · 55 calls in active weekly quotas
- Claude Sonnet 5.5 (High) · 35 calls in active weekly quotas

### Value & caching

- Lifetime API value on this device · $332.36
- Output + thinking is just 1.21% of your tokens, but 34.5% of estimated cost.
- Caching stretched your budget by about 6.14× (estimated cost fell from $2,039.31 to $332.36, saving $1,706.95).
- 15–30 min: 18 of 33 follow-ups reused cached input.
- 30–60 min: 3 of 9 follow-ups reused cached input.
- After a model or effort switch: 8 of 37 follow-ups reused cached input.
- Staying on the same model reused 93.7% of input vs. 13.1% after switching models or effort.

## 2. Usage in retained conversations

| Period | Calls | Tokens | Cache hit | Gemini | Claude & GPT | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Since 2026-11-27 | 7,347 | 711,311,283 | 92.82% | $319.08 | $13.28 | $332.36 |
| Today from 12 AM | 202 | 27,849,542 | 96.54% | $8.37 | $0.06 | $8.42 |
| Gemini · 5-hour quota so far (est.) | 165 | 26,885,800 | 97.11% | $7.85 | $0.00 | $7.85 |
| Gemini · Weekly quota so far (est.) | 201 | 27,835,935 | 96.59% | $8.37 | $0.00 | $8.37 |
| Claude & GPT · Weekly quota so far (est.) | 78 | 3,362,141 | 84.79% | $0.00 | $2.68 | $2.68 |

| Token type | Tokens | Estimated cost |
| --- | ---: | ---: |
| Fresh input | 50,483,998 | $127.73 |
| Cached input | 652,247,722 | $90.04 |
| Thinking | 3,425,391 | $46.01 |
| Visible output | 5,154,172 | $68.58 |

Estimated cache savings: **$1,706.95**. Reference rates: `0a7ddc25943e20d4`. Open [the dashboard](report.html) for charts or [the guide](../README.md) for commands.

<!-- end automatic summary -->
