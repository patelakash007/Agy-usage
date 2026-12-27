# Agy-usage (`v2.0.0`)

A simple, fast **Antigravity CLI (`agy`)** usage dashboard written in **100% Native Blood** for **Android Termux**, published directly to **GitHub Pages**.

---

## Everyday Use (1 command)

```sh
agy-publish
```

That’s it. Under the hood, `agy-publish`:
1. Checks live `agy usage --json` quota (falls back to saved CSVs if offline).
2. Counts local conversation files (metadata only — never reads chat content).
3. Runs all exact fixed-point integer math (lifetime totals, 7-day trend, cache hit %, pool split, quota windows, average Gemini caps, 5-hour median/p95/peak, bonus refills, and `plans.csv` date validation).
4. Builds the full light/dark mobile **`index.html`** dashboard (all cards visible, zero JavaScript).
5. Strictly sanitizes public exports (`examples/`) and pushes straight to **GitHub Pages**.

---

## Layout

```text
agy-publish              Single command (runs everything + pushes)
blood/
  package.blood          Package manifest (v2.0.0)
  csv.blood              Single RFC-4180 CSV reader + exact number/format helpers
  analyze.blood          All analytics & math over parsed CSV rows
  privacy.blood          Column allowlists & zero-clone payment-term filter
  dashboard.blood        Mobile light/dark HTML dashboard renderer (all cards)
  main.blood             Live probe, transcript scan, refresh & safe export
scripts/check.sh         Shell, privacy, CSV, HTML & Blood checks
.githooks/pre-commit     Runs scripts/check.sh --staged
.github/workflows/ci.yml Runs scripts/check.sh on push/PR
index.html               Live GitHub Pages dashboard
examples/                Sanitized sample CSVs for testing & cloud reviews
```

---

## Build & Verify (Termux)

```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

cd blood
blood-android-arm64 lint       # ok: 0 lint findings
blood-android-arm64 check      # ok: check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
cd ..

./scripts/check.sh
```

*(Optionally link `agy-publish` into `~/.local/bin/agy-publish` so you can run it from anywhere in Termux.)*
