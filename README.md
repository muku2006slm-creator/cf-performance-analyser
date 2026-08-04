# Codeforces Performance Dashboard

Pulls your Codeforces contest & submission history via the public API and
surfaces where you're actually losing points — not just your rating, but
which difficulty bands you fall off at, which tags you're weak in, and
whether your misses look like debugging speed or concept gaps.

Built for handle: `keyboard_warrior06` (works for any handle, just type it in).

## Setup

```bash
git init
git add .
git commit -m "Initial commit: CF performance dashboard"

python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Run

**Interactive dashboard (recommended):**
```bash
streamlit run app.py
```
Opens in your browser. Type in a handle, hit Analyze. Has a "Compare two
handles" mode too.

**Quick CLI data pull (no dashboard):**
```bash
python3 fetch_data.py keyboard_warrior06
```
Caches raw JSON under `data/` so you're not re-hitting the API every run.

## Project structure

```
cf_dashboard/
├── fetch_data.py   # hits the CF API (user.rating, user.status, problemset.problems), caches to data/
├── analyze.py       # pandas: accuracy-by-band, weak-tags, attempt-efficiency, weakness report
├── app.py           # Streamlit dashboard tying it together
├── requirements.txt
└── data/            # cached JSON (gitignored)
```

## What each analysis actually measures

- **Rating progress** — straightforward line chart from `user.rating`.
- **Solve rate by difficulty band** — % of *distinct problems* solved (not
  submissions — repeated OK spam on one problem won't inflate this) grouped
  into 200-point bands.
- **Weakest tags** — same distinct-problem solve rate, grouped by problem
  tag instead of band. Filters out tags with too few attempts to be
  meaningful (default: 3+).
- **Attempt efficiency** — average submissions needed before your first AC
  on a problem, by band. High here + high solve rate = you're eventually
  solving it but burning submissions, which points at debugging speed
  rather than a conceptual gap.
- **Auto-generated weakness report** — a plain-English paragraph built from
  the three analyses above (where accuracy cliffs, which tags are weakest,
  where retry counts spike).

## Notes

- No API key needed — all endpoints used are public/anonymous.
- CF rate-limits to ~1 request/2 sec; `fetch_data.py` sleeps between calls.
- A handle with zero rated contests will show an empty rating chart — that's
  expected, not a bug, and the rest of the dashboard (which only needs
  submissions) still works.
- `problemset.json` is shared across all handles, so it's cached once rather
  than per-user.

## Possible extensions

- Predict rating-change probability for an upcoming contest based on
  historical performance at similar-rated opponents.
- Track per-contest performance during the contest window (not just final
  verdict) to estimate real time-to-solve.
- Export the weakness report + charts as a shareable PNG/PDF summary.
