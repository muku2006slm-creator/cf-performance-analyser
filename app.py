"""
app.py
Streamlit dashboard: type in a CF handle, get rating history, accuracy-by-band,
weak-tag analysis, attempt efficiency, and an auto-generated weakness report.
Optional side-by-side comparison against a second handle.

Run with:  streamlit run app.py
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from analyze import accuracy_by_band, attempt_efficiency, generate_weakness_report, rating_df, submissions_df, weak_tags
from fetch_data import fetch_rating_history, fetch_submissions

st.set_page_config(page_title="CF Performance Dashboard", layout="wide")


@st.cache_data(show_spinner=False)
def load_handle_data(handle: str):
    rating_raw = fetch_rating_history(handle, use_cache=False)
    subs_raw = fetch_submissions(handle, use_cache=False)
    return rating_raw, subs_raw


def render_dashboard(handle: str, container):
    with st.spinner(f"Pulling data for {handle}..."):
        try:
            rating_raw, subs_raw = load_handle_data(handle)
        except Exception as e:
            container.error(f"Couldn't fetch data for '{handle}': {e}")
            return

    r_df = rating_df(rating_raw)
    s_df = submissions_df(subs_raw)

    if s_df.empty:
        container.warning(f"No submissions found for '{handle}'. Double check the handle.")
        return

    container.subheader(f"📊 {handle}")

    # Rating over time
    if not r_df.empty:
        fig = px.line(r_df, x="date", y="newRating", markers=True, title="Rating Progress")
        container.plotly_chart(fig, use_container_width=True)
    else:
        container.info("No rated contests yet — rating chart will appear once you've played one.")

    col1, col2 = container.columns(2)

    # Accuracy by difficulty band
    acc = accuracy_by_band(s_df)
    if not acc.empty:
        fig2 = px.bar(acc, x="band", y="accuracy_pct", title="Solve Rate by Difficulty Band",
                       labels={"accuracy_pct": "Solve rate (%)", "band": "Difficulty band"})
        col1.plotly_chart(fig2, use_container_width=True)

    # Weak tags
    tags = weak_tags(s_df)
    if not tags.empty:
        fig3 = px.bar(tags.head(10), x="solve_rate_pct", y="tag", orientation="h",
                       title="Weakest Tags (lowest solve rate first)",
                       labels={"solve_rate_pct": "Solve rate (%)", "tag": "Tag"})
        col2.plotly_chart(fig3, use_container_width=True)

    # Attempt efficiency
    eff = attempt_efficiency(s_df)
    if not eff.empty:
        fig4 = px.bar(eff, x="band", y="avg_submissions_per_problem",
                       title="Avg Submissions per Problem (before/at first AC)",
                       labels={"avg_submissions_per_problem": "Avg submissions", "band": "Difficulty band"})
        container.plotly_chart(fig4, use_container_width=True)

    # Auto-generated weakness report
    report = generate_weakness_report(acc, tags, eff)
    container.markdown("### 🧠 Auto-generated weakness report")
    container.info(report)

    with container.expander("Raw solve-rate table"):
        container.dataframe(acc)
    with container.expander("Raw weak-tags table"):
        container.dataframe(tags)


def main():
    st.title("🏆 Codeforces Performance Dashboard")
    st.caption("Pulls your public contest & submission history and surfaces where you're actually losing points.")

    mode = st.radio("Mode", ["Single handle", "Compare two handles"], horizontal=True)

    if mode == "Single handle":
        handle = st.text_input("Codeforces handle", value="keyboard_warrior06")
        if st.button("Analyze", type="primary") and handle:
            render_dashboard(handle, st)
    else:
        c1, c2 = st.columns(2)
        h1 = c1.text_input("Handle 1", value="keyboard_warrior06")
        h2 = c2.text_input("Handle 2", value="")
        if st.button("Compare", type="primary") and h1 and h2:
            left, right = st.columns(2)
            render_dashboard(h1, left)
            render_dashboard(h2, right)


if __name__ == "__main__":
    main()
