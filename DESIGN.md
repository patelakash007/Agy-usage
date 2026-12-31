# DESIGN.md — Dashboard Blueprint

Read this alongside `AGENTS.md` before designing, editing, or rebuilding the `Agy-usage` dashboard (`index.html` and `blood/dashboard/`).

> **Status:** Fully implemented and live in the 5-tab Blood renderer (`blood/dashboard/`). Treat this file as the permanent UI contract for all future dashboard edits.

---

## 1. Visual Philosophy & Purpose

- **Feel:** Clear, concise, clean, cool fonts, minimal-looking yet **colourful, joyful, and enjoyable** on mobile (`360px`–`390px`), in both **Light and Dark mode**, with **crisp inline SVGs** and **smooth CSS animations**.
- **The 4-Way Story:** Summarize what **I**, **My Plan / API Value**, **Antigravity CLI**, and **Google** each do and give — at a glance, not as a spreadsheet. *(Keep all private payment/billing details strictly off public output per `AGENTS.md`.)*
- **Building Blocks:** Built mainly from **pills, cards, SVGs, pie/ring charts, graphs, visual bars/gauges, big numbers, and symbols** (`↑ ↓ → ⚡ ✓ ✕ ~`).
  - Use **cards** for grouped topics.
  - Use **two-number comparison pills** (`Prior → Now`) for shifts and deltas.
  - Use **SVGs / charts / heatmaps / waves** for distributions and trends.
- **Hard Bans (Never Use):**
  - No `<table>` layouts
  - No sentences, paragraphs, or footnotes
  - No raw data dumps (use `1.22B`, `$446`, `94.4%` — never raw 10-digit integers or zero-noise diagnostics)
  - No collapsibles (`<details>`, accordions, `+` drawers)
  - No long lists (keep cards tightly capped and skimmable)
  - No JavaScript (`<script>` is forbidden)
  - No current remaining-quota balance and no `vs 0%` / `Before cache` / vs-zero `"Cache saved"` displays
- **Always Modular & Always Live:**
  - The dashboard is **always modular** in native Blood: each tab lives in its own file under `blood/dashboard/tabs/`, shared SVG visuals in `blood/dashboard/charts/`, shared theme & smooth animations in `blood/dashboard/shell.blood`, and shared building blocks in `blood/dashboard/html.blood`.
  - Every number and visual refreshes automatically via `agy-publish` — nothing hardcoded or stale.
- Partial database scans retain higher saved daily totals and keep cap verdicts marked `Est.`.
- Malformed saved CSVs abort before merging or writing; keep the existing dashboard and saved history intact.

---

## 2. Exact Time-Window & Label Rules

Never blur these windows together:

| Badge | Meaning | Notes |
|---|---|---|
| **`All`** | Lifetime | All-time totals, shares, averages, patterns |
| **`7d`** | Rolling 7 days | Current 7 days vs. Prior 7 days — **never** call this "weekly" |
| **`Wk`** | Account weekly meter | Real Google weekly quota reset cycle — the **real limit** |
| **`5h`** | 5-hour quota window | Treated explicitly as a **speed breaker**, not the real limit |
| **`Mo`** | Monthly | Month-to-date & monthly pace |
| **`Est.`** | Estimated / low data | Short badge for low-sample models or derived token budgets (never long disclaimers) |

Additional precision rules (implemented in `blood/core/format.blood`):
- Billions: 2 decimals (`1.22B`, `1.13B`) · Millions/Thousands: 1 decimal (`135.3M`, `48.4K`)
- Hours `≥ 24h`: days + hours (`4d 17h`) · Minutes `1–9m`: include seconds (`1m 52s`)
- Money: non-zero `< $0.05` → 3 decimals (`$0.007`); `$0.05–$99.99` → 2 decimals (`$0.27`, `$13.58`); `≥ $100` → whole dollars (`$120`, `$446`)
- Speeds `≥ 100 tok/s` and deltas `≥ 100%` → whole numbers (`235 tok/s`, `+174%`)
- Counts `≥ 10,000` → compact (`13.3K`, `16.2K`)
- Model variants always include reasoning effort (`Gemini 4 Neon (High)`), never bare base names
- Use **`Memory cleanups`** consistently (never `Compactions`)

---

## 3. Minimum 5-Tab Architecture

### Tab 1 — `Overview` (`All` · Lifetime)
- Lifetime hero: **Tokens in Billions** (`1.22B`), API value, tasks, calls, pools (`Gemini` vs `3P`).
- **Token shares** (donut / pie + pills): Cache hit share, Fresh input share, Output share, Thinking share (+ visible vs thinking reply split).
- **Cache hit rate**: Lifetime average vs Today (`+pts` & dollar delta vs lifetime average).
- **Top 3 model share** (visual chart/bars/bubbles).
- Compact 4-way summary strip (`Me · Plan · CLI · Google`).

### Tab 2 — `Usage` (`Wk · 5h · Mo` · Meter-Based)
- **Weekly meter (`Wk` — Real Limit):** Visual utilization meters for Gemini and Claude & GPT pools against measured API-equivalent weekly caps, elapsed cycle time (`4d 17h`), comparison vs prior cycle at same mark, and completed cycle history.
- **5-hour meter (`5h` — Speed Breaker):** Compact burst utilization vs 5h cap, typical burst, peak burst.
- **Monthly (`Mo`):** Month-to-date utilization and pace vs monthly API-equivalent cap.
- **Total Tokens You Get (`Est.`) vs Used Overall:** Visual comparison of estimated total token allowance (from measured API cap ÷ real blended cost/1M) vs tokens actually used across `All`, `Mo`, `Wk`, and `5h`.
- **Cap Watch:** Historical limit-change check (`Earlier 5` vs `Latest 5`), limit hits, refills.

### Tab 3 — `Behaviour` (`Prior 7d` vs `Current 7d` · Gut-Feeling Tester)
- **Peak vs Off-Peak IST guard:** Clearly separates `Off-Peak (04–09 IST)`, `US Peak (18–04 IST)`, and `India Day (09–18 IST)` latency & speed so time-of-day load is never mistaken for a model change.
- **Per-model shift cards (`Prior 7d → Now 7d`):** Two-number comparison pills with directional symbols for every active `model + reasoning effort` variant:
  - Speed (`tok/s`), Latency (first word, same-size adjusted), Thinking tokens, Output length, Cost & Cost/task, Using more/fewer tokens (prompt/workload), Time/call & Time/task, and Cache hit rate.
  - Badge: `✓ STEADY`, `⚡ SHIFT`, `Mix shift`, or `Est.` when comparable samples are small.

### Tab 4 — `Pattern` (`All` · 100% Lifetime Workload & Insights)
- **Workload direction (`↑ Growing` / `↓ Lighter`):** Using more or less, tokens used, daily avg, rolling `7d` (`Prior → Now`), monthly, tasks/day, and multi-week arc.
- **Activity visuals:** 14-day pulse bars, 28-day heatmap, 24-hour rhythm wave/clock (`Night %`), Weekday vs Weekend pill.
- **Workload DNA:** Prompt size mix, reasoning effort mix, and cache-after-break decay curve (`<1m`, `1–5m`, `5–30m`, `30m+`, variant switch).
- **Hidden patterns & reliability:** Streaks, sessions, tool success rate, peak day, top task, memory cleanups, anomalies.

### Tab 5 — `Model` (`A · B · C` Comparison + Practically Unlimited)
- **3 Selector Boxes (`A`, `B`, `C`) at the top:**
  - Default on load to the **Top 3 most-used `model + reasoning effort`** variants.
  - Tap any box to pick *any* model + *any* reasoning effort to compare side-by-side (zero JS, zero collapsible).
- **Practically Unlimited Verdict (Hidden Under-the-Hood Logic · Weekly Limit Only):**
  - Evaluated **strictly against the weekly limit (`Wk`)** — `5h` is a speed breaker, not the real limit.
  - Under the hood, judges lifetime averages across weekly task fit, cache hit rate, context/fresh input efficiency, cost/task, cost/call, thinking share, and responsiveness.
  - On screen, shows only a clean verdict pill (**`✓ YES`**, **`✕ NO`**, or **`Est.`**) + estimated weekly tasks (`tasks/wk`) — never exposing messy rule formulas.
- **Visual 3-Way Comparison Cards Below (`A` vs `B` vs `C` bars & pills):**
  - **Cost:** Cost per task & cost per call (plus cost/1M).
  - **Output & Thinking:** Output per task/call & thinking tokens used / %.
  - **Cache & TTL:** Cache hit rate, whether cache is **improving or dropping (`↑`/`↓`)**, and observed **Cache TTL** window (`Est.` when sparse).
  - **Speed & Latency:** Generation speed (`tok/s`), first-word wait, time per task.
  - **Tool Use:** Top tools used by each model and whether tool usage **increased or decreased (`↑`/`↓`)** (`Est.` when sparse).

---

## 4. User's Original Description

> Dashboard should be clear, concise, clean, well designed, cool fonts, minimal looking, colourful, joyful, enjoyable.
>
> Made up of mainly: Pills, cards, charts, pie chart, graphs, visuals, visualizations, numbers, symbols.
>
> It should be summary of my dashboard, something like what does I, my Money, plan, Antigravity CLI and Google does and give.
>
> Not a spreadsheet, not every Data needed to be shown, it just need to be understood.
>
> No table, no sentence, no raw data dump, no collapsible and long list.
>
> All clean, purposeful, beautiful and skimmable.
>
> It should have atleast Five tabs at minimum and atleast:
> 1. Overview (lifetime everything, Tokens in Billion as we reached it, thinking share, input share, output share, Cache hit share, Cache hit rate, top three model share),
> 2. Usage ( meter based, quota utilisation, API equivalent cap, how much I utilise in week or 5 hour or month, total Token I get overall and used overall, weekly quota, 5 hour quota and month).
> 3. Behaviour or Gut feeling tester (past 7 days vs currently model, speed, latency, thinking, output, cost, cost per task, using more Tokens, time per tasks, Cache, and etc which I can know if model behaviour have changed from last 7 days or not, peak and off peak taken care).
> 4. Pattern (my workload, using more or less, Tokens used, is working getting huge or less, any insights, patterns, here everything should be lifetime, it will show how much work I do daily or in 7 days or in month or any insights, hidden pattern or anything).
> 5. Model and is it practically unlimited (here comparison of models and thinking should happen, like comparing any model with any thinking effort vs any model vs any thing effort, Cache improving or not, Tool use, which tools it was using does, it increased or decreased it, should have three boxes in which I will choose the three model with reasoning effort, default screen UI should show to three most use models, bottom of them will show comparison like cost per task or call, output per task or call, thinking Tokens used, Cache hit rate, Cache TTL, any etc, which can help me understand which model or which effort I will choose).
>
> Somewhere cards will be useful, somewhere two numbers comparison in pills will be useful, somewhere graphs and visualizations, somewhere etc and etc.
>
> Everything should be based and updated with repo with AGY publish, nothing should be stale, as we are collecting, scanning and tracking Data.
>
> Dashboard and my each tabs should be modular, just like my repo is. I mean it is so easy to check, make, test, verify and edit.
>
> Is it practically unlimited verdict, show have some hidden and underhood calculation and logic, which should judge everything based on lifetime and average, Cache, context, cost per tasks, cost per call and etc relevant and useful ones, for weekly weekly limit only, as 5 hour is not a limit, it is speed breaker, real limit is only weekly limits.
>
> Lifetime means everything, all, average and etc, 7 days means prior 7 days, week means the weekly limits timing of my account.
>
> Weekly shouldn't mean 7 days here, so it wouldn't be confusing to see how past days gone and how past weekly quota is gone.
>
> Some models shouldn't have been used my me so much times, it should have less Data to do such calculations accurately, just mention estimated in abbreviation in Est.
>
> I know it is hard for some things and super easy for few, we have Data, it is been over one month, so we can establish things.
>
> I don't know how to design them, what to add or remove or what UI will look like.

