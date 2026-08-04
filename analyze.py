"""
analyze.py
Turns raw CF rating/submission JSON into pandas DataFrames and derived
insights: accuracy by difficulty band, weak tags, attempt efficiency,
and an auto-generated plain-English weakness summary.
"""

import pandas as pd

DIFFICULTY_BANDS = [
    (0, 900, "800-900"),
    (900, 1100, "900-1100"),
    (1100, 1300, "1100-1300"),
    (1300, 1500, "1300-1500"),
    (1500, 1700, "1500-1700"),
    (1700, 1900, "1700-1900"),
    (1900, 2100, "1900-2100"),
    (2100, 10000, "2100+"),
]


def band_for_rating(rating):
    if pd.isna(rating):
        return None
    for lo, hi, label in DIFFICULTY_BANDS:
        if lo <= rating < hi:
            return label
    return None


def rating_df(rating_history: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rating_history)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["ratingUpdateTimeSeconds"], unit="s")
    return df


def submissions_df(submissions: list[dict]) -> pd.DataFrame:
    """Flatten raw CF submission objects into a tidy DataFrame, one row per submission."""
    rows = []
    for s in submissions:
        problem = s.get("problem", {})
        rows.append(
            {
                "problem_name": problem.get("name"),
                "problem_id": f"{problem.get('contestId')}{problem.get('index')}",
                "rating": problem.get("rating"),
                "tags": problem.get("tags", []),
                "verdict": s.get("verdict"),
                "time": pd.to_datetime(s.get("creationTimeSeconds"), unit="s"),
                "language": s.get("programmingLanguage"),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        df["band"] = df["rating"].apply(band_for_rating)
    return df


def accuracy_by_band(sub_df: pd.DataFrame) -> pd.DataFrame:
    """
    % of *distinct problems* solved (verdict OK at least once) vs attempted,
    grouped by difficulty band. Using distinct problems avoids inflating
    accuracy from repeated OK spam on the same problem.
    """
    if sub_df.empty:
        return pd.DataFrame(columns=["band", "attempted", "solved", "accuracy_pct"])

    per_problem = (
        sub_df.dropna(subset=["band"])
        .groupby(["band", "problem_id"])["verdict"]
        .apply(lambda v: (v == "OK").any())
        .reset_index(name="solved")
    )
    agg = per_problem.groupby("band")["solved"].agg(["count", "sum"]).reset_index()
    agg.columns = ["band", "attempted", "solved"]
    agg["accuracy_pct"] = (agg["solved"] / agg["attempted"] * 100).round(1)

    band_order = [b[2] for b in DIFFICULTY_BANDS]
    agg["band"] = pd.Categorical(agg["band"], categories=band_order, ordered=True)
    return agg.sort_values("band").reset_index(drop=True)


def weak_tags(sub_df: pd.DataFrame, min_attempts: int = 3) -> pd.DataFrame:
    """
    Per-tag solve rate, based on distinct problems attempted vs solved.
    Filters out tags with too few attempts to be statistically meaningful.
    """
    if sub_df.empty:
        return pd.DataFrame(columns=["tag", "attempted", "solved", "solve_rate_pct"])

    exploded = sub_df.dropna(subset=["tags"]).explode("tags").rename(columns={"tags": "tag"})
    exploded = exploded.dropna(subset=["tag"])

    per_problem = (
        exploded.groupby(["tag", "problem_id"])["verdict"]
        .apply(lambda v: (v == "OK").any())
        .reset_index(name="solved")
    )
    agg = per_problem.groupby("tag")["solved"].agg(["count", "sum"]).reset_index()
    agg.columns = ["tag", "attempted", "solved"]
    agg = agg[agg["attempted"] >= min_attempts]
    agg["solve_rate_pct"] = (agg["solved"] / agg["attempted"] * 100).round(1)
    return agg.sort_values("solve_rate_pct").reset_index(drop=True)


def attempt_efficiency(sub_df: pd.DataFrame) -> pd.DataFrame:
    """
    Average number of submissions made per problem before (or including,
    if never solved) the first OK, grouped by difficulty band.
    Higher = more retries needed = possible debugging-speed bottleneck
    rather than a concept gap.
    """
    if sub_df.empty:
        return pd.DataFrame(columns=["band", "avg_submissions_per_problem"])

    sub_sorted = sub_df.dropna(subset=["band"]).sort_values("time")

    def submissions_to_first_ok(group):
        group = group.reset_index(drop=True)
        ok_idx = group.index[group["verdict"] == "OK"]
        cutoff = ok_idx[0] + 1 if len(ok_idx) else len(group)
        return cutoff

    counts = (
        sub_sorted.groupby(["band", "problem_id"])
        .apply(submissions_to_first_ok, include_groups=False)
        .reset_index(name="submissions_to_solve")
    )
    agg = counts.groupby("band")["submissions_to_solve"].mean().round(2).reset_index()
    agg.columns = ["band", "avg_submissions_per_problem"]

    band_order = [b[2] for b in DIFFICULTY_BANDS]
    agg["band"] = pd.Categorical(agg["band"], categories=band_order, ordered=True)
    return agg.sort_values("band").reset_index(drop=True)


def generate_weakness_report(acc_df: pd.DataFrame, tags_df: pd.DataFrame, eff_df: pd.DataFrame) -> str:
    """Auto-generated plain-English summary — the 'insight', not just the data."""
    lines = []

    # Find where accuracy drops off sharply
    if not acc_df.empty:
        acc_sorted = acc_df.sort_values("band")
        drop_band = None
        for i in range(1, len(acc_sorted)):
            prev, cur = acc_sorted.iloc[i - 1], acc_sorted.iloc[i]
            if prev["accuracy_pct"] - cur["accuracy_pct"] >= 20:
                drop_band = cur["band"]
                break
        if drop_band:
            lines.append(f"Your solve rate drops sharply at the {drop_band} difficulty band.")
        else:
            lines.append("Your solve rate declines gradually with difficulty — no single cliff edge.")

    # Weakest tags
    if not tags_df.empty:
        worst = tags_df.head(3)
        tag_str = ", ".join(f"{r.tag} ({r.solve_rate_pct}%)" for r in worst.itertuples())
        lines.append(f"Your weakest tags are {tag_str}.")

    # Attempt efficiency signal
    if not eff_df.empty:
        high_retry = eff_df[eff_df["avg_submissions_per_problem"] >= 2.0]
        if not high_retry.empty:
            band_list = ", ".join(high_retry["band"].astype(str))
            lines.append(
                f"You average 2+ submissions per solve on the {band_list} band(s), "
                "suggesting debugging speed — not concept gaps — may be a bottleneck there."
            )

    if not lines:
        lines.append("Not enough submission data yet to generate a meaningful weakness report.")

    return " ".join(lines)
