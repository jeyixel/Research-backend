"""Streamlit prototype UI:  streamlit run app.py"""
import pandas as pd
import streamlit as st

import config
import service
from database import db

st.set_page_config(page_title="Trend Intelligence (Module B)", page_icon="📈", layout="wide")
st.title("📈 Trend Intelligence Engine — Module B")
st.caption("What's trending for Sri Lankan creators, is my idea relevant, and how can I use it?")

# Read a quick summary from the database for the sidebar.
with db.connect() as con:
    n_topics = con.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
    n_videos = con.execute("SELECT COUNT(*) FROM reference_videos").fetchone()[0]
    last_run = con.execute("SELECT MAX(collected_at) FROM topic_observations").fetchone()[0]

# Show the current data status and the optional AI-writing switch.
with st.sidebar:
    st.header("Data status")
    st.write(f"Topics stored: **{n_topics}**")
    st.write(f"Last collection: **{last_run or 'never'}**")
    st.caption(f"Run `python collect.py` to collect. Only the last {config.TOPIC_MAX_AGE_DAYS} days are used.")
    use_llm = st.checkbox("LLM-written angles (needs ANTHROPIC_API_KEY)", value=False)

if n_topics == 0 and n_videos == 0:
    # The analysis needs topics to compare with the user's idea.
    st.warning("Database is empty. Run `python collect.py` for live data.")
    st.stop()

# Collect the idea and its domain from the form controls.
c1, c2 = st.columns([1, 3])
domain = c1.selectbox("Domain", config.DOMAINS)
idea = c2.text_input("Your video idea / title", "Minecraft Survival Episode 1")
desc = st.text_area("Optional description", "", height=70)

# Run analysis only when the button is clicked and the idea is not blank.
if st.button("Analyse trends", type="primary") and idea.strip():
    r = service.analyse(idea, domain, desc, use_llm=use_llm)
    # Show whether the result includes demo data and which similarity method ran.
    if r["sample_data"]:
        st.warning("⚠️ Includes SAMPLE seed topics — illustrative demo data, not live trend results.")
    st.caption(f"Similarity backend: {r['backend']}")

    # Summarize the score, verdict, and available topic count.
    m1, m2, m3 = st.columns(3)
    m1.metric("Trend alignment (0–1)", "—" if r["trend_alignment"] is None else r["trend_alignment"],
              help="Heuristic: mean score of top-3 matches. Uncalibrated.")
    m2.metric("Verdict", r["label"])
    m3.metric("Recent topics + chart videos", r["n_topics_in_domain"] + r["n_videos_scored"])
    if r["score_note"]:
        st.info(r["score_note"])

    st.subheader("💡 Suggested content angles")
    # List content suggestions produced from the matching trend evidence.
    if not r["ideas"]:
        st.info("Insufficient recent evidence for this idea. This does not mean the idea is unpopular.")
    for i in r["ideas"]:
        with st.container(border=True):
            st.markdown(f"**{i['angle']}** — {i['suggestion']}")
            ev = i["evidence"]
            link = f" · [source]({ev['source_url']})" if ev.get("source_url") else ""
            st.caption(f"Evidence: {i['why']}{link}")
    if r.get("llm_ideas"):
        st.subheader("🤖 LLM-written angles (grounded in the evidence above)")
        st.json(r["llm_ideas"])

    st.subheader("🔎 Most relevant topics")
    # Show the closest matching topics and the factors behind their scores.
    st.dataframe(pd.DataFrame([{
        "topic": m["topic_text"], "score": round(m["score"], 3), "similarity": round(m["similarity"], 3),
        "freshness": round(m["freshness"], 3), "status": m["lifecycle"],
        "last seen (days ago)": round(m["age_days"], 1), "source": m["source"]} for m in r["matches"]]),
        width='stretch', hide_index=True)

    st.subheader(f"🔥 Trending now in {domain}")
    # List active topics for the selected domain.
    st.dataframe(pd.DataFrame([{
        "topic": t["topic_text"], "trend score": round(t["trend_score"], 3), "status": t["lifecycle"],
        "days observed": t["n_days"], "last seen (days ago)": round(t["age_days"], 1), "source": t["source"]}
        for t in r["trending_now"]]), width='stretch', hide_index=True)

    # YouTube links with their original metadata.
    if r["reference_videos"]:
        st.subheader("🎬 Reference videos (YouTube, original metadata)")
        for v in r["reference_videos"]:
            st.markdown(f"- [{v['title']}]({v['source_url']}) — {v['channel_title']} · {v['published_at'][:10]}")
