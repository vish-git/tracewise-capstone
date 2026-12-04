import json
import time
import streamlit as st
from core import Budget, BudgetExceeded, Memory, check_report, build_demo_report, evaluate_report

st.set_page_config(page_title="TraceWise | Multi-Agent Research QA", page_icon="🧭", layout="wide")

st.title("🧭 TraceWise")
st.caption("A transparent multi-agent research-to-report pipeline — budgets, source memory, citation checks, traces and evaluation gates.")

with st.sidebar:
    st.header("Run configuration")
    total_tokens = st.number_input("Total token budget", min_value=100, max_value=100000, value=6000, step=100)
    researcher_cap = st.number_input("Per-researcher cap", min_value=100, max_value=50000, value=2500, step=100)
    max_calls = st.number_input("Maximum model/tool calls", min_value=1, max_value=100, value=8)
    eval_threshold = st.slider("Minimum report pass rate", 0.0, 1.0, 0.70, 0.05)
    min_overlap = st.slider("Minimum quote overlap", 0.0, 1.0, 0.30, 0.05)

st.subheader("1. Research input")
topic = st.text_input("Research topic", "How honeybees communicate food locations")
default_sources = """S1 | Bee communication
The duration of the waggle run increases with the distance to the food source.
For food very close to the hive, bees perform a round dance instead.

S2 | Nobel Prize
Karl von Frisch was awarded the Nobel Prize in Physiology or Medicine in 1973.
"""
source_text = st.text_area("Paste source material (one source per block, format: ID | title, followed by quote lines)", default_sources, height=190)

st.info("This public demo uses a deterministic local pipeline (no paid API key). It demonstrates orchestration and quality controls; it does not claim to perform live web research or call an LLM.")

def parse_sources(raw):
    result = {}
    current = None
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if "|" in line and line.split("|", 1)[0].strip().startswith("S"):
            sid, title = [x.strip() for x in line.split("|", 1)]
            current = sid
            result[current] = {"title": title, "quotes": []}
        elif current:
            result[current]["quotes"].append(line)
    return result

if st.button("▶ Run TraceWise pipeline", type="primary", use_container_width=True):
    sources = parse_sources(source_text)
    if not sources or not any(v["quotes"] for v in sources.values()):
        st.error("Add at least one source with at least one quote.")
        st.stop()

    budget = Budget(total_tokens=total_tokens, per_role={"researcher": researcher_cap}, max_calls=max_calls)
    trace = []
    started = time.time()

    def record(agent, action, tokens, status="ok", detail=""):
        trace.append({"step": len(trace)+1, "agent": agent, "action": action,
                      "tokens": tokens, "status": status, "detail": detail})

    # Planner
    try:
        budget.check("planner")
        record("planner", "create research plan", 180, detail=f"Topic: {topic}")
        budget.charge("planner", 180)
    except BudgetExceeded as e:
        record("planner", "create research plan", 0, "blocked", e.scope)

    # Two independent researchers, each with their own role cap.
    memory = Memory()
    for agent, sid in [("researcher:T1", list(sources)[0]),
                       ("researcher:T2", list(sources)[-1])]:
        try:
            budget.check(agent)
            quotes = sources[sid]["quotes"]
            estimated = min(900, max(100, sum(len(q.split()) for q in quotes) * 12))
            record(agent, "collect and save source notes", estimated, detail=f"{sid}: {len(quotes)} quote(s)")
            budget.charge(agent, estimated)
            for q in quotes:
                memory.add({"task_id": "T1" if agent.endswith("T1") else "T2",
                            "claim": q, "quote": q, "url": f"https://example.org/{sid.lower()}",
                            "title": sources[sid]["title"]})
        except BudgetExceeded as e:
            record(agent, "collect and save source notes", 0, "blocked", e.scope)

    report = build_demo_report(topic, memory.notes, sources)
    checked = check_report(report, sources, min_overlap=min_overlap)
    evaluation = evaluate_report(checked, threshold=eval_threshold)

    # Writer and checker are represented as pipeline steps with measured demo usage.
    for agent, action, tokens in [
        ("writer", "draft evidence-linked report", 420),
        ("source_checker", "check citations and quote overlap", 160),
        ("eval_gate", "evaluate report pass rate", 60)
    ]:
        try:
            budget.check(agent)
            budget.charge(agent, tokens)
            record(agent, action, tokens, detail="completed")
        except BudgetExceeded as e:
            record(agent, action, 0, "blocked", e.scope)

    elapsed = round(time.time() - started, 3)
    st.session_state["result"] = {
        "topic": topic, "report": report, "checked": checked,
        "evaluation": evaluation, "trace": trace,
        "budget": budget.summary(), "elapsed": elapsed,
        "sources": sources, "memory": memory.source_list()
    }

if "result" in st.session_state:
    r = st.session_state["result"]
    st.divider()
    st.subheader("2. Run results")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tokens recorded", f'{r["budget"]["tokens"]:,}')
    c2.metric("Calls recorded", r["budget"]["calls"])
    c3.metric("Sentence pass rate", f'{r["evaluation"]["pass_rate"]:.0%}')
    c4.metric("Evaluation gate", "PASS" if r["evaluation"]["passed"] else "BLOCKED")
    st.markdown("### Generated report")
    st.markdown(r["report"])
    st.markdown("### Sentence-level source check")
    rows = []
    for s in r["checked"]["sentences"]:
        rows.append({"Sentence": s["text"], "Citations": ", ".join(s["ids"]) or "—",
                     "Status": s["status"], "Support": s["support"]})
    st.dataframe(rows, use_container_width=True, hide_index=True)
    st.markdown("### Source memory")
    st.json(r["memory"])
    st.markdown("### Budget summary")
    st.json(r["budget"])
    st.markdown("### Execution trace")
    st.dataframe(r["trace"], use_container_width=True, hide_index=True)
    st.download_button("⬇ Download trace.json", json.dumps(r["trace"], indent=2),
                       file_name="trace.json", mime="application/json")
    st.download_button("⬇ Download run report.json",
                       json.dumps({k: v for k, v in r.items() if k != "sources"}, indent=2),
                       file_name="tracewise-run.json", mime="application/json")
    if r["evaluation"]["passed"]:
        st.success("Evaluation gate passed: the report meets the configured threshold.")
    else:
        st.warning("Evaluation gate blocked the report: revise unsupported or uncited sentences before publishing.")
    st.caption(f"Demo execution time: {r['elapsed']}s")
