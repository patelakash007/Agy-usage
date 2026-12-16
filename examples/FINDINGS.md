# Antigravity usage on this phone

Updated 2026-12-16 08:43:14 local time · CLI 1.5.31 · 43 saved quota readings

## At a glance

- **Status:** No confirmed limit change (isolated mismatch) — This check didn't line up cleanly with phone logs — often from Cloud Agents, a reset, or brief meter lag. Wait for a repeat before worrying.
- **Quota left:** Gemini 92.0% 5h (Dec 16, 13:11 (in 4h 28m)) · 59.7% week (Dec 21, 03:07 (in 4d 18h)) | Claude & GPT 100.0% 5h (Full (idle)) · 62.1% week (Dec 18, 23:31 (in 2d 14h))
- **Value & cache:** 478.56M tokens · $248.77 API value ($394/mo pace = 19.7× $20 plan) · 92.6% cache saved $1170.90 (5.7× budget stretch)
- **Most-used models:** Gemini 4 Neon (High) alone would use 92% of a week at your recent pace and 102% of five hours at your busiest burst (heavy sessions can exceed limits). | Gemini 4 Neon (Medium) alone would use 58% of a week at your recent pace and 64% of five hours at your busiest burst (fits comfortably).
- **What changed:** Gemini usage went from $68.08 to $114.60 (+68.3%): you made 30.5% more calls (1,577 → 2,058) and each call cost 29.0% more on average ($0.0432 → $0.0557), while caching actually improved (90.7% → 94.8%).

## 1. Live quota & status

| Pool | 5 hours left | Week left | Comparable checks |
| --- | ---: | ---: | ---: |
| Gemini | 91.99% | 59.71% | 23 |
| Claude & GPT | 100.00% | 62.08% | 2 |

Reference limits: Gemini $30/5h and $120/week (4:1). Claude & GPT: ~$2.22/5h and ~$4.45/week (2:1).

<!-- end quick status -->

### Latest check notes

- Gemini 5h vs weekly ratio was 2.62:1 (usually 4.00:1) — single checks can reflect temporary meter lag or Cloud Agent usage.
- Gemini quota dropped more than phone logs explain (live -$1.14 vs phone +$0.97, gap $0.17; implied ~$25.45/5h · ~$66.65/wk vs $30/$120) — possible Cloud Agent / other-device usage, meter lag, or reduced limits.
- 3P limits not re-checked yet — waiting for a bit more phone usage before the next reset.

### What changed & why

- Gemini usage went from $68.08 to $114.60 (+68.3%): you made 30.5% more calls (1,577 → 2,058) and each call cost 29.0% more on average ($0.0432 → $0.0557), while caching actually improved (90.7% → 94.8%).
- Claude & GPT usage went from $4.62 to $1.71 (-63.0%): you made 58.2% fewer calls (165 → 69) and each call cost 11.5% less on average ($0.0280 → $0.0248), while cache hit rate fell (90.9% → 78.6%).
- Claude Opus 5.5 (Medium) averaged -50.8% average cost per call versus the previous week (30 → 22 calls).
- Gemini 4 Hydrogen (High) averaged +98.3% average cost per call versus the previous week (165 → 52 calls).
- Gemini 4 Hydrogen (High) averaged +129.6% thinking tokens per call versus the previous week (165 → 52 calls).

### Will my usual pace fit each model?

- Gemini 4 Neon (High) alone would use 92% of a week at your recent pace and 102% of five hours at your busiest burst (heavy sessions can exceed limits).
- Gemini 4 Neon (Medium) alone would use 58% of a week at your recent pace and 64% of five hours at your busiest burst (fits comfortably).
- Gemini 4 Hydrogen (High) alone would use 47% of a week at your recent pace and 52% of five hours at your busiest burst (fits comfortably).
- Claude Sonnet 5.5 (Medium) alone would use 921% of a week at your recent pace and 514% of five hours at your busiest burst (weekly pace exceeds limit).

### Value & caching

- Your 30-day pace is $394.34 at API rates (19.7× the $20/mo reference plan).
- Retained local usage ($248.77) equals 12.4 months of a $20 plan at API rates.
- Output + thinking is just 1.37% of your tokens, but 36.8% of estimated cost.
- Caching stretched your budget by about 5.71× (estimated cost fell from $1,419.67 to $248.77, saving $1,170.90).
- 15–30 min: 14 of 16 follow-ups reused cached input.
- 30–60 min: 2 of 5 follow-ups reused cached input.
- After a model or effort switch: 7 of 29 follow-ups reused cached input.
- Staying on the same model reused 93.8% of input vs. 13.4% after switching models or effort.

## 2. Usage in retained conversations

| Period | Calls | Tokens | Cache hit | Gemini | Claude & GPT | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Since 2026-11-27 | 5,421 | 478,560,399 | 92.61% | $238.17 | $10.60 | $248.77 |
| Last 5 hours | 43 | 5,403,651 | 95.78% | $2.23 | $0.00 | $2.23 |
| Last 7 days | 2,127 | 258,189,177 | 94.66% | $114.60 | $1.71 | $116.31 |
| Last 30 days | 5,421 | 478,560,399 | 92.61% | $238.17 | $10.60 | $248.77 |

| Token type | Tokens | Estimated cost |
| --- | ---: | ---: |
| Fresh input | 34,882,092 | $95.27 |
| Cached input | 437,127,279 | $61.83 |
| Thinking | 2,643,310 | $37.44 |
| Visible output | 3,907,718 | $54.23 |

Estimated cache savings: **$1170.90**. Reference rates: `9c0ba90f3b53f93d`. Open [the dashboard](report.html) for charts or [the guide](../README.md) for commands.

<!-- end automatic summary -->

## 3. Earlier caching observations

These notes describe prior experiments and percentages as of December 12, 2026. Cache behavior and pricing may change across models and CLI versions.

1. **The Neon reference rate gives a 95% discount on cached input.**
   - Example on **Gemini 4 Neon** (`$3.00` fresh in / `$0.15` cache hit / `$15.00` output + thinking per 1M tokens): your `91.10%` cache hit rate cuts total spend by nearly **80%**.
2. **Fresh cache misses (`40.4%`) and Output + Thinking (`38.4%`) together drive `78.8%` of your spend.**
   - Per token, **output + hidden thinking** are by far the most expensive (`$15/M` on Neon = **5×** fresh input and **100×** cached reads — just `1.62%` of your tokens eat `38.4%` of your quota).
   - **Neon Medium vs. Neon High:** Same per-token price, but **Neon Medium averaged about one-third less per call** in that sample. Thinking and prompt size both differed.
3. **Earlier tests saw reuse around 28 minutes. Changing models can reduce reuse.**
   - See the dashboard for observed reuse after different breaks. There is no guaranteed expiry time in these records.
   - Switching models on a giant conversation (e.g., `Orchestrator` → `Neon High` at 448k context) triggers a full cold-start re-read (`~$1.34` in one turn). For quick follow-ups like `git push`, open a fresh chat or stay on the same model.
4. **Flash / Flash-Lite sub-agents start with a cold cache.**
   - Spawning sub-agents just to read files doesn't share your main chat's warm cache, so it isn't a reliable quota saver.
5. **The earlier plugin test found no measurable impact.**
   - Tested and confirmed your installed plugins had zero negative impact on cache hit rate.
6. **Remote usage may affect the same quota.**
   - Cloud runs don't write local transcripts to Termux. Other possible causes of a gap include missing records, timing differences and changed rates.
7. **No banked resets (yet).**
   - Resets are automatic on the 5-hour and weekly schedules. Note from Google's API response: the **weekly cap (`$120`)** is tied directly to your tier, while the **5-hour cap (`$30`)** smooths global demand.

---

## 4. Prior experiment log

The entries below preserve the earlier findings. The saved CSV begins on December 12 at 17:08 IST and cannot independently establish the earlier results.

| Date (2026) | What Was Tested | Previously reported result |
| :--- | :--- | :--- |
| **Nov 27–28** | First live `/usage` checks + cache billing audit | Proved cache hits are ~95% discounted (not `$0`), and Gemini pool was already `1:4` from day one. |
| **Nov 29** | Live decimal-precision meter check (5h vs. weekly drop) + plugin & sub-agent tests | Confirmed `4.00006×` ratio (`$30 / $120`); plugins don't hurt cache; sub-agents start cold. |
| **Dec 1** | Hydrogen vs. Neon cache longevity benchmark | Confirmed `1:4` ratio on Hydrogen too; Hydrogen Medium/High shares the `$120/wk` Gemini pool at `$1.50 / $0.075 / $7.50`. |
| **Dec 3** | Tested X rumor of `1:2 → 1:4` quota nerf | **Debunked:** Gemini pool was always `1:4` (`$30/$120`); Third-Party (3P) Claude/GPT pool was always `1:2` (`~$2.22/~$4.45`). |
| **Dec 5–6** | Post-reset live checks + 9-day Neon Medium replay | Verified `$30.00 / 5h` and `$120.00 / wk` exact to the penny after weekly reset; zero nerf. |
| **Dec 9–10** | Heavy Neon High repo audit (`$7.01` in 1 hour) + repeat checks | Exact `1:4` drop (`-23.37%` 5h / `-5.84%` wk = `$7.01`); caught `$1.34` cold-start cost from mid-chat model switch. |
| **Dec 12** | 6-turn isolated Neon Medium benchmark (`agy usage --json` per turn) | Matched `$30.0000 / 5h` and `$120.0000 / wk` (`4.0000 : 1`) to **`$0.000000` error** across Turns 2–6, including Turn 6 cache pass-through. |

---

## 5. Where Your Raw Data Lives on This Device

You never need to copy raw logs into this folder — `check_usage.py` reads them directly:
- **Live Quota (0 tokens):** `agy usage --json` *(only source of live remaining % and reset times — not saved to disk by Antigravity)*
- **Exact Token + Thinking + Cache DBs:** `~/.gemini/antigravity-cli/conversations/*.db` (`gen_metadata` + `steps.metadata`)
- **Chat & Sub-Agent Index:** `~/.gemini/antigravity-cli/conversation_summaries.db`
- **Readable JSONL Transcripts:** `~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript.jsonl` *(has input/cache/output, omits thinking split)*

---

## 6. Future Analysis Playbook (How to Spot Any Change)

### Manual checks

See [the guide](../README.md) for the commands. To refresh immediately, run
```bash
python3 ~/Agy-usage/check_usage.py
```
- Refreshes `report.html` (open in your Android browser for the mobile dashboard).
- When all four fractions are valid, appends a timestamped row to `history.csv` (preserves lifetime totals even if you delete old chats later).
- Automatically flags a yellow alert banner if the **CLI version**, **available models**, **unpriced new models**, **rolling 7d / baseline cache hit rate**, **live quota check**, **DB scan errors**, **same-window `4:1` / `2:1` drain ratios**, or **implied dollar caps** (catching proportional cap/price nerfs!) drift.
- Optional flags: `--changelog` (check Google's latest changelog headings), `--paid-inr 489` (show custom bundle multiple), `--no-log` (refresh HTML without adding a CSV row).

Cap checks require two readings with enough activity in the same reset windows. Weekly runs alone cannot establish the drain ratio. Run the checker before and after normal usage within one five-hour window. Run `python3 -m unittest -v` in this directory for offline tests.

### December 12 reference rates per million tokens ( `Fresh In / Cache Hit / Output+Thinking`)
- **Gemini 4 Neon** (High / Medium / XHigh / Orchestrator): `$3.00 / $0.15 / $15.00`
- **Gemini 4 Hydrogen** (High / Medium / Low / Flash-worker): `$1.50 / $0.075 / $7.50`
- **Gemini 4 Carbon / Argon** (and Orchestrators): `$4.00 / $0.20 / $20.00`
- **Gemini 3.8 Flash:** `$0.50 / $0.05 / $3.00` · **Gemini 3.5 Flash Lite:** `$0.10 / $0.01 / $0.40`
- **Claude Opus 5.5:** `$4.00 / $0.20 / $20.00` · **Claude Sonnet 5.5:** `$2.00 / $0.10 / $10.00` · **GPT-OSS 120B:** `$0.15 / $0.015 / $0.60`

### Paste This Into Any Future Chat If Something Feels Off
> Read `~/Agy-usage/FINDINGS.md` and `~/Agy-usage/history.csv`, run `python3 ~/Agy-usage/check_usage.py --changelog`, and verify with a quick live `agy usage --json` before/after check whether my `$30 / 5h` and `$120 / week` (`1:4`) Gemini caps, cache pass-through, or thinking ratio have changed.
