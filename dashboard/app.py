from __future__ import annotations

import html
import os
import re

import httpx
import pandas as pd
import streamlit as st

API_URL = os.getenv("ARBITRATION_API_URL", "http://localhost:8200")

st.set_page_config(page_title="Arbitration Console", page_icon="⚖️", layout="wide")
st.title("LLM Output Arbitration")
st.caption("Independent accuracy, logic, and completeness critics with an adjudicated verdict")


def annotate(text: str, issues: list[dict]) -> str:
    escaped = html.escape(text)
    for issue in sorted(issues, key=lambda item: len(item.get("quote", "")), reverse=True):
        quote = html.escape(issue.get("quote", ""))
        if not quote or quote not in escaped:
            continue
        severity = issue.get("severity", "medium")
        colour = {"critical": "#fecaca", "high": "#fed7aa", "medium": "#fef3c7", "low": "#dbeafe"}.get(severity, "#fef3c7")
        escaped = escaped.replace(quote, f"<mark style='background:{colour};padding:2px 4px;border-radius:4px' title='{html.escape(issue.get('problem',''))}'>{quote}</mark>", 1)
    return escaped.replace("\n", "<br>")


tab_single, tab_batch, tab_history, tab_analytics = st.tabs(["Single verdict", "Batch", "History", "Analytics"])

with tab_single:
    prompt = st.text_area("Original prompt", height=100, placeholder="Optional: include the request the model was answering")
    output = st.text_area("LLM output", height=260, placeholder="Paste an LLM-generated answer to audit")
    context = st.text_area("Reference context", height=100, placeholder="Optional source material")
    if st.button("Run arbitration", type="primary", disabled=not output.strip()):
        with st.spinner("Three critics are reviewing the output..."):
            response = httpx.post(f"{API_URL}/v1/arbitrate", json={"prompt": prompt or None, "output": output, "context": context or None}, timeout=180)
            response.raise_for_status(); result = response.json()
        verdict = result["verdict"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Verdict", verdict["status"].upper())
        c2.metric("Overall score", f"{verdict['overall_score']:.0f}/100")
        c3.metric("Confidence", f"{verdict['confidence']:.0%}")
        c4.metric("Critic agreement", f"{verdict['agreement_score']:.0%}")
        st.subheader("Annotated output")
        st.markdown(annotate(output, verdict["issues"]), unsafe_allow_html=True)
        st.subheader("Actionable callouts")
        for callout in verdict["actionable_callouts"]:
            st.write(f"- {callout}")
        st.subheader("Critic comparison")
        columns = st.columns(3)
        for column, critique in zip(columns, result["critiques"]):
            with column:
                st.markdown(f"### {critique['dimension'].title()}")
                st.metric("Score", f"{critique['score']}/5")
                st.progress(critique["confidence"], text=f"Confidence {critique['confidence']:.0%}")
                st.write(critique["rationale"])
                for issue in critique["issues"]:
                    st.warning(f"**{issue['severity'].upper()}** — {issue['problem']}\n\nRecommendation: {issue['recommendation']}")

with tab_batch:
    raw = st.text_area("Outputs separated by ---", height=300)
    if st.button("Run batch", disabled=not raw.strip()):
        outputs = [item.strip() for item in raw.split("---") if item.strip()]
        payload = {"items": [{"output": item} for item in outputs], "max_concurrency": 4}
        response = httpx.post(f"{API_URL}/v1/arbitrate/batch", json=payload, timeout=300)
        response.raise_for_status(); data = response.json()
        rows = [{"output": item["request"]["output"][:100], "score": item["verdict"]["overall_score"], "status": item["verdict"]["status"], "issues": len(item["verdict"]["issues"]), "confidence": item["verdict"]["confidence"]} for item in data["items"]]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

with tab_history:
    try:
        history = httpx.get(f"{API_URL}/v1/arbitrations", timeout=30).json()
        rows = [{"id": item["arbitration_id"], "created": item["created_at"], "status": item["verdict"]["status"], "score": item["verdict"]["overall_score"], "issues": len(item["verdict"]["issues"])} for item in history]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    except Exception as exc:
        st.info(f"Start the API to view history: {exc}")

with tab_analytics:
    try:
        analytics = httpx.get(f"{API_URL}/v1/analytics", timeout=30).json()
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Arbitrations", analytics["total_arbitrations"])
        c2.metric("Average score", f"{analytics['average_overall_score']:.1f}")
        c3.metric("Clean rate", f"{analytics['clean_rate']:.0%}")
        c4.metric("Review rate", f"{analytics['review_rate']:.0%}")
        c5.metric("Reject rate", f"{analytics['reject_rate']:.0%}")
        st.subheader("Critic issue counts")
        if analytics["critic_issue_counts"]:
            st.bar_chart(pd.Series(analytics["critic_issue_counts"]), horizontal=True)
        st.subheader("Severity distribution")
        if analytics["severity_counts"]:
            st.bar_chart(pd.Series(analytics["severity_counts"]), horizontal=True)
        st.subheader("Adjudicator overruling rate")
        st.caption("Share of each critic's issues that were not retained in the final adjudicated verdict.")
        if analytics["overruling_rate"]:
            st.bar_chart(pd.Series(analytics["overruling_rate"]), horizontal=True)
    except Exception as exc:
        st.info(f"Start the API to view analytics: {exc}")
