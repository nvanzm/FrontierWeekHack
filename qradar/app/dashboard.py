"""
Q-Radar dashboard (Streamlit).

Run from the repo root:
    streamlit run qradar/app/dashboard.py

Works offline (deterministic agents on mock data) and with Foundry when PROJECT_CONNECTION_STRING is set.
Advice is decision support only: a human approves or rejects each recommendation; nothing is executed.
"""

import copy
import json
import os
import queue
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
QRADAR_DIR = APP_DIR.parent
sys.path.insert(0, str(QRADAR_DIR / "challenge-1-build"))
sys.path.insert(0, str(QRADAR_DIR / "challenge-4-deploy"))

import agents as A
import pipeline as P
import qradar_core as T
from qradar_core import telemetry

APPROVALS_PATH = APP_DIR / "approvals.jsonl"
MEASUREMENTS_PATH = APP_DIR / "measurements.json"
AGENT_ORDER = [("orchestrator", "Orchestrator"), ("research", "Market Research"), ("trend", "Trend Analysis"),
               ("financial", "Financial"), ("validation", "Validation"), ("strategy", "Strategy")]
UNCERTAINTY_LABELS = {"low": "low", "medium": "medium", "high": "high (insufficient data)"}
# Ordinal single-hue ramp (validated with the dataviz validator, --ordinal, light and dark surfaces)
UNCERTAINTY_COLORS = {"light": ["#1757ac", "#257de0", "#84b9f3"], "dark": ["#9dc8f7", "#338ced", "#1b64be"]}
ACTION_LABELS = {"hire": ("Hire", "blue"), "upskill": ("Upskill", "violet"), "monitor": ("Monitor", "gray"),
                 "no_advice": ("No advice", "gray")}

st.set_page_config(page_title="Q-Radar", page_icon="📡", layout="wide")


# =============================================================================
# Setup
# =============================================================================

@st.cache_resource
def init_tracing():
    """Tracing once per process: Azure Monitor when configured, always with a local in-memory copy."""
    azure = (bool(A.PROJECT_CONNECTION_STRING) and bool(os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"))
             and os.getenv("AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING") == "true")
    try:
        exporter = telemetry.setup_tracing(azure=azure,
                                           connection_string=os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"))
    except Exception as exc:  # e.g. Azure Monitor not reachable: keep the dashboard working locally
        st.warning(f"Azure tracing not available ({exc}); using local trace.")
        exporter = telemetry.setup_tracing(azure=False)
    return exporter, telemetry.tracing_mode()


@st.cache_resource
def foundry_runner():
    runner = A.AgentRunner("foundry")
    runner.ensure_agents(list(A.AGENTS.values()))
    return runner


def theme_type() -> str:
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:
        return "light"


def read_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def load_approvals(run_id: str) -> list[dict]:
    if not APPROVALS_PATH.exists():
        return []
    rows = [json.loads(line) for line in APPROVALS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in rows if r["run_id"] == run_id]


def fmt_ci(row: dict) -> str:
    if not row.get("growth_ci95"):
        return "—"
    lo, hi = row["growth_ci95"]
    return f"{T.fmt_num(lo)}% to {T.fmt_num(hi)}%"


exporter, tracing_mode = init_tracing()
base_assumptions = T.load_assumptions()
tax = T.get_taxonomy()


# =============================================================================
# Sidebar: settings and assumptions
# =============================================================================

with st.sidebar:
    st.header("Research")
    backends = ["offline"] + (["foundry"] if A.PROJECT_CONNECTION_STRING else [])
    backend = st.radio("Agents", backends, index=len(backends) - 1, horizontal=True,
                       help="foundry = real agents in Microsoft Foundry; offline = the same tools with rules "
                            "instead of an LLM (no Azure cost).")
    data_mode = st.selectbox("Data source", ["mock", "cache", "live"],
                             help="mock = synthetic test data · cache = previously fetched API data · "
                                  "live = Adzuna API (keys needed in .env).")
    if data_mode == "live" and not (os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY")):
        st.warning("No Adzuna keys found: Q-Radar falls back to cache and then mock.")
    question = st.text_input("Question for the Strategy Agent (optional)",
                             placeholder="E.g. where should we invest over the next six months?")
    inject = st.checkbox("Demo: deliberately inject an error",
                         help="In iteration 0, puts an inflated number and a claim without a source into the trend claims. "
                              "The Validation Agent should catch both.")
    start = st.button("Start market research", type="primary", width="stretch")

    st.divider()
    st.header("Assumptions")
    st.caption("Indicative, no proof of commercial feasibility. Changes recalculate the margins immediately; "
               "start a new run to have them validated.")
    g = base_assumptions["global"]
    n_min = st.slider("Minimum data points for a trend (N)", 10, 60, int(base_assumptions["analysis"]["min_trend_n"]))
    overhead = st.slider("Overhead on salary", 0.10, 0.60, float(g["overhead_pct"]), 0.01, format="%.2f")
    utilisation = st.slider("Utilisation (base)", 0.50, 0.95, float(g["utilisation"]), 0.01, format="%.2f")
    rate_factor = st.slider("Rate scale (all roles)", 0.80, 1.20, 1.00, 0.01, format="%.2f")
    recruiter_w = st.slider("Weight of recruiter vacancies", 0.0, 1.0, float(g["recruiter_weight"]), 0.1)
    with st.expander("Rate and salary per role"):
        role_df = pd.DataFrame([{"role": tax.label(rid), "role_id": rid, "rate €/h": v["rate_eur_h"],
                                 "salary €/year": v["salary_eur_year"]}
                                for rid, v in base_assumptions["roles"].items()])
        edited = st.data_editor(role_df, hide_index=True, disabled=["role", "role_id"], width="stretch",
                                column_config={"role_id": None})

assumptions = copy.deepcopy(base_assumptions)
assumptions["analysis"]["min_trend_n"] = n_min
assumptions["global"].update(overhead_pct=overhead, utilisation=utilisation, recruiter_weight=recruiter_w)
for _, row in edited.iterrows():
    assumptions["roles"][row["role_id"]] = {"rate_eur_h": round(float(row["rate €/h"]) * rate_factor, 2),
                                            "salary_eur_year": float(row["salary €/year"])}


# =============================================================================
# Header
# =============================================================================

st.title("📡 Q-Radar")
st.caption("Market radar for the Dutch IT labour and consultancy market — 1 orchestrator + 5 specialists. "
           "Advice is decision support: a human approves, nothing is executed automatically.")


# =============================================================================
# Run with live progress per agent
# =============================================================================

def render_progress(slots, states):
    icons = {"waiting": "⏳", "busy": "🔄", "done": "✅", "error": "❌"}
    for (key, label), slot in zip(AGENT_ORDER, slots):
        status, detail = states.get(key, ("waiting", ""))
        slot.markdown(f"**{icons[status]} {label}**  \n<small>{detail[:90]}</small>", unsafe_allow_html=True)


if start:
    events: queue.Queue = queue.Queue()
    holder: dict = {}
    run_backend = None
    if backend == "foundry":
        # Create/check the agents in the script thread (a background thread has no Streamlit context, so the
        # cache spinner and error display would not work there).
        try:
            with st.spinner("Checking or creating Foundry agents..."):
                run_backend = foundry_runner()
        except Exception as exc:
            st.error(A.explain_foundry_error(exc))
            st.stop()
    else:
        run_backend = A.AgentRunner("offline")

    def worker():
        try:
            runner = run_backend
            holder["report"] = P.run_qradar(runner=runner, data_mode=data_mode, assumptions=assumptions,
                                            inject_error=inject, question=question or None, on_event=events.put)
        except Exception as exc:
            holder["error"] = f"{type(exc).__name__}: {exc}"

    thread = threading.Thread(target=worker, daemon=True, name="qradar-run")
    thread.start()
    with st.container(border=True):
        st.subheader("Progress per agent")
        slots = [col.empty() for col in st.columns(len(AGENT_ORDER))]
        log_slot = st.empty()
        states, log = {}, []
        while thread.is_alive() or not events.empty():
            while not events.empty():
                ev = events.get()
                status = {"start": "busy", "done": "done", "error": "error"}.get(ev["status"])
                if status is None:   # 'info' keeps the current state (an info before any start means busy)
                    status = states.get(ev["agent"], ("busy", ""))[0]
                states[ev["agent"]] = (status, ev["detail"])
                log.append(f"`iter {ev['iteration']}` **{ev['agent']}** — {ev['detail']}")
            render_progress(slots, states)
            log_slot.markdown("\n\n".join(log[-6:]))
            time.sleep(0.15)
        thread.join()
    if "error" in holder:
        st.error(f"Run failed: {holder['error']}")
    else:
        report = holder["report"]
        st.session_state["report"] = report
        st.session_state["spans"] = telemetry.spans_as_dicts(exporter, report["trace_id"])
        st.toast(f"Run {report['run_id']} finished in {report['metrics']['latency_s_total']} s", icon="✅")

report = st.session_state.get("report")
if report is None:
    latest = P.RUNS_DIR / "latest.json"
    st.info("No run in this session yet. Click **Start market research** on the left"
            + (" or load the latest saved run." if latest.exists() else "."))
    if latest.exists() and st.button("Load latest saved run"):
        st.session_state["report"] = read_json(latest, None)
        st.session_state["spans"] = []
        st.rerun()
    st.stop()


# =============================================================================
# Results
# =============================================================================

if report["synthetic_data"]:
    st.warning("**SYNTHETIC MOCK DATA** — fictitious companies and vacancies. The outcome shows how Q-Radar works, "
               "not what the market looks like.", icon="🧪")
elif report["data_mode"] == "cache":
    st.info("Cached API data: see the Sources tab for the fetch date per search query.", icon="🗄️")
if report["backend"] != "foundry":
    st.info("Offline mode: the same tools and validation, but rules instead of LLM decisions.", icon="🔌")

vac, tnd = report["vacancies"], report["tenders"]
validation = report["validation"]
sufficient = [r for r in vac["roles"] if r["n"] and r["n_eff"] >= report["params"]["min_trend_n"]]
cols = st.columns(6)
cols[0].metric("Validation", "OK" if validation["passed"] else "partial", border=True,
               help="Layer 1 (code) and layer 2 (LLM judgement) after at most 2 feedback iterations.")
cols[1].metric("With trend", f"{len(sufficient)}/{len([r for r in vac['roles'] if r['n']])}", border=True,
               help=f"Roles with a trend: only at weighted n ≥ {report['params']['min_trend_n']} vacancies.")
cols[2].metric("Duplicates", f"{T.fmt_num(vac['duplicate_ratio_pct'])}%", border=True,
               help="Duplicate ratio in the vacancies (removed before the analysis).")
cols[3].metric("Iterations", report["metrics"]["iterations"], border=True)
cols[4].metric("Tool calls", report["metrics"]["tool_calls_total"], border=True)
cols[5].metric("Runtime", f"{report['metrics']['latency_s_total']} s", border=True,
               help=f"{report['metrics']['tokens_total']} tokens")

if report.get("demo_injected_error"):
    d = report["demo_injected_error"]
    caught = d["value_error_caught"] and d["source_error_caught"]
    (st.success if caught else st.error)(
        f"**Demo error {'caught' if caught else 'NOT caught'}** — inflated value in `{d['value_claim']}` "
        f"({T.fmt_num(d['original_value'])} → {T.fmt_num(d['injected_value'])}) and missing source in "
        f"`{d['source_claim']}`. The Orchestrator had the Trend Analysis Agent recalculate.", icon="🛡️")

tabs = st.tabs(["Recommendations", "Roles (vacancies)", "Contract-staff tenders", "Skills", "Margins (indicative)",
                "Validation & bias", "Trace", "Sources", "Impact"])

# --- Recommendations ---------------------------------------------------------------
with tabs[0]:
    strategy = report["strategy"]
    claims_by_id = {c["claim_id"]: c for c in report["claims"]}
    st.markdown(f"**Confidence:** {strategy['confidence']} · {strategy['rationale']}")
    approvals = {a["recommendation_id"]: a for a in load_approvals(report["run_id"])}
    for rec in strategy["recommendations"]:
        label, color = ACTION_LABELS.get(rec["action"], (rec["action"], "gray"))
        with st.container(border=True):
            top = st.columns([5, 2])
            top[0].markdown(f"**{rec['id']}** · :{color}-badge[{label}]  \n{rec['text']}")
            decision = approvals.get(rec["id"])
            if decision:
                top[1].success(f"{decision['decision']} — {decision['reason']}", icon="🧑‍⚖️")
            with st.expander("Evidence: claims and sources"):
                for cid in rec.get("claim_refs", []):
                    c = claims_by_id.get(cid)
                    if c:
                        st.markdown(f"- `{cid}` {c['text']}  \n  sources: {', '.join(f'`{s}`' for s in c['source_ids'])}"
                                    f" · calculated by `{c['derived_by']['tool']}` (call `{c['derived_by']['call_id']}`)")
            if not decision:
                with st.form(f"approve-{rec['id']}"):
                    choice = st.radio("Decision", ["Approve", "Reject"], horizontal=True, key=f"c-{rec['id']}")
                    reason = st.text_input("Reason (required)", key=f"r-{rec['id']}")
                    role = st.text_input("Role of the reviewer (no name)", placeholder="e.g. recruitment lead",
                                         key=f"o-{rec['id']}")
                    if st.form_submit_button("Record"):
                        if not reason.strip():
                            st.error("Give a reason.")
                        else:
                            entry = {"run_id": report["run_id"], "recommendation_id": rec["id"], "decision": choice,
                                     "reason": reason.strip(), "reviewer_role": role.strip() or None,
                                     "recommendation": rec["text"],
                                     "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                            with open(APPROVALS_PATH, "a", encoding="utf-8") as f:
                                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
                            st.rerun()
    if strategy.get("rejected"):
        st.markdown("**Rejected by the post-check** (not shown as advice):")
        for rec in strategy["rejected"]:
            st.markdown(f"- {rec.get('id')}: {rec.get('text')} — _{'; '.join(rec.get('issues', []))}_")
    st.caption("Approvals are recorded locally in app/approvals.jsonl (without names).")

# --- Roles (vacancies) -------------------------------------------------------------
with tabs[1]:
    rows = [r for r in vac["roles"] if r["n"]]
    fin = report["financial"]
    chart_df = pd.DataFrame([{"Role": r["label"], "Demand index": r["demand_index"], "n (weighted)": r["n_eff"],
                              "Growth": T.fmt_growth(r["growth_pct"]), "Uncertainty": UNCERTAINTY_LABELS[r["uncertainty"]]}
                             for r in rows])
    st.subheader("Demand index per role (vacancies)")
    st.caption(f"100 = most requested role. Colour = uncertainty; 'high' means fewer than "
               f"{report['params']['min_trend_n']} weighted vacancies, so no trend.")
    chart = (
        alt.Chart(chart_df)
        .mark_bar(cornerRadiusEnd=4, size=16)
        .encode(
            x=alt.X("Demand index:Q", scale=alt.Scale(domain=[0, 100]), title="Demand index",
                    axis=alt.Axis(values=[0, 25, 50, 75, 100])),
            y=alt.Y("Role:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
            color=alt.Color("Uncertainty:N", title="Uncertainty",
                            scale=alt.Scale(domain=list(UNCERTAINTY_LABELS.values()),
                                            range=UNCERTAINTY_COLORS[theme_type()])),
            tooltip=["Role", "Demand index", "n (weighted)", "Growth", "Uncertainty"],
        )
        .properties(height=max(220, 26 * len(chart_df)))
    )
    st.altair_chart(chart, width="stretch")

    table = pd.DataFrame([{
        "Role": r["label"], "Demand index": r["demand_index"], "n (weighted)": r["n_eff"],
        "Growth": T.fmt_growth(r["growth_pct"]), "95% CI growth": fmt_ci(r),
        "Margin base (indicative)": (f"{T.fmt_num(base['margin_pct'])}%"
                                     if (base := T.base_scenario(fin.get(r["role_id"]))) else "n/a"),
        "Uncertainty": r["uncertainty"], "Source IDs": ", ".join([r["stat_id"]] + r["sample_ids"][:3]),
    } for r in rows])
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Growth = change in share between the first and second half of the period. "
               "Margins are indicative (assumption), no proof of commercial feasibility.")
    if report.get("interpretation"):
        st.markdown("**Interpretation (Trend Analysis Agent)**")
        for s in report["interpretation"]:
            mark = "✅" if s.get("validated") else "⚠️ not validated —"
            st.markdown(f"{mark} {s.get('text')}  \n<small>claims: {', '.join(s.get('claim_refs', []))}</small>",
                        unsafe_allow_html=True)

# --- Contract-staff tenders ---------------------------------------------------------------
with tabs[2]:
    st.subheader("Contract-staff tenders (separate from vacancies, never added up)")
    rows = [r for r in tnd["roles"] if r["n"]]
    rates = {rid: f.get("rate_context") for rid, f in report["financial"].items()}
    st.dataframe(pd.DataFrame([{
        "Role": r["label"], "Demand index": r["demand_index"], "n": r["n_eff"], "Growth": T.fmt_growth(r["growth_pct"]),
        "Median max. hourly rate": (f"€{T.fmt_num(rates[r['role_id']]['median_max_rate_eur_h'])}"
                                   if rates.get(r["role_id"]) else "—"),
        "Uncertainty": r["uncertainty"], "Source IDs": ", ".join([r["stat_id"]] + r["sample_ids"][:3]),
    } for r in rows]), hide_index=True, width="stretch")
    st.caption("Maximum rates from tenders are a ceiling, not a realised rate.")

# --- Skills -------------------------------------------------------------------------
with tabs[3]:
    for title, stats in (("Vacancies", vac), ("Contract-staff tenders", tnd)):
        st.subheader(title)
        st.dataframe(pd.DataFrame([{"Skill": s["label"], "n (weighted)": s["n_eff"], "% of records": s["share_pct"],
                                    "Growth": T.fmt_growth(s["growth_pct"]), "Source ID": s["stat_id"]}
                                   for s in stats["skills"][:15]]), hide_index=True, width="stretch")

# --- Margins ---------------------------------------------------------------------------
with tabs[4]:
    st.subheader("Indicative margins — label: indicative/assumption")
    changed = assumptions["global"] != report["assumptions"]["global"] or \
        assumptions["roles"] != report["assumptions"]["roles"]
    if changed:
        st.info("The assumptions in the sidebar differ from the run: the margins below were recalculated directly, but "
                "are not validated yet. Start a new run to have them validated as claims.")
    out = []
    g_now = assumptions["global"]
    for rid, f in report["financial"].items():
        salary = f["salary"]["value"] if f["salary"]["source"] != "assumption" else assumptions["roles"][rid]["salary_eur_year"]
        row = {"Role": f["label"], "Salary €/year": salary, "Salary source": f["salary"]["source"],
               "Rate €/h": assumptions["roles"][rid]["rate_eur_h"]}
        for name, sc in assumptions["scenarios"].items():
            util = min(max(g_now["utilisation"] + sc["utilisation_delta"], 0.3), 0.98)
            res = T.estimate_margin(assumptions["roles"][rid]["rate_eur_h"] * sc["rate_factor"], salary,
                                    g_now["overhead_pct"], util, g_now["hours_per_year"])
            row[f"Margin {name}"] = f"{T.fmt_num(res['margin_pct'])}%"
            if name == "base":
                row["Margin base €/year"] = res["margin_eur_year"]
        out.append(row)
    st.dataframe(pd.DataFrame(out), hide_index=True, width="stretch")
    with st.expander("Warnings from the Financial Agent"):
        for f in report["financial"].values():
            for w in f.get("warnings", []):
                st.markdown(f"- **{f['label']}**: {w}")

# --- Validation & bias -------------------------------------------------------------------
with tabs[5]:
    st.subheader("Validation per iteration")
    st.dataframe(pd.DataFrame([{
        "Iteration": it["iteration"], "Search queries": len(it.get("queries") or []),
        "Layer 1 (code)": "passed" if it["layer1"]["pass"] else "not passed", "Errors": it["layer1"]["n_errors"],
        "Further research": len(it["layer1"]["needs_more_research"]),
        "Layer 2 (LLM)": "passed" if it["llm_validation"].get("pass") else "not passed",
        "Judgement": it["llm_validation"].get("judgement", ""),
    } for it in report["iterations"]]), hide_index=True, width="stretch")
    st.markdown("**Issues in the last iteration**")
    for issue in validation["layer1"]["issues"]:
        icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}[issue["severity"]]
        st.markdown(f"{icon} `{issue['code']}` {issue['message']}")
    st.markdown("**Bias and assumptions**")
    for note in vac["bias_notes"] + [n for n in tnd["bias_notes"] if n not in vac["bias_notes"]]:
        st.markdown(f"- {note}")
    st.markdown("**Data quality (at ingestion)**")
    st.json({"vacancies": vac["ingest_flags"], "tenders": tnd["ingest_flags"]}, expanded=False)

# --- Trace ------------------------------------------------------------------------------
with tabs[6]:
    st.subheader("From claim to tool call")
    st.caption(f"Trace-ID `{report['trace_id']}`" + (" · also exported to Application Insights "
                                                    "(Foundry portal → Tracing)" if tracing_mode == "azure" else
                                                    " · local trace (no Azure)"))
    spans = st.session_state.get("spans") or []
    referenced = [cid for rec in report["strategy"]["recommendations"] for cid in rec.get("claim_refs", [])]
    if spans and referenced:
        claim_id = st.selectbox("Pick a claim from the advice", sorted(set(referenced)))
        trail = telemetry.claim_trail(spans, claim_id)
        if trail and trail["tool"]:
            c, t, a = trail["claim"]["attributes"], trail["tool"], trail["agent"]
            st.markdown(f"1. **Claim** `{claim_id}` — {c.get('qradar.claim.text')}")
            st.markdown(f"2. **Tool call** `{t['name']}` · call `{t['attributes'].get('qradar.call_id')}` · agent "
                        f"`{t['attributes'].get('qradar.agent')}` · {t['duration_ms']} ms · args "
                        f"`{t['attributes'].get('qradar.tool.args')}`")
            if a:
                st.markdown(f"3. **Inside** `{a['name']}` (iteration {a['attributes'].get('qradar.iteration')})")
            st.markdown(f"4. **Sources** {', '.join(f'`{s}`' for s in c.get('qradar.claim.source_ids', []))}")
        counts = pd.Series([".".join(s["name"].split(".")[:2]) for s in spans]).value_counts()
        st.markdown("**Spans in this run:** " + " · ".join(f"{k}: {v}" for k, v in counts.items()))
    else:
        st.info("No spans in this session (for example after loading a saved run). Start a new run.")
    st.markdown("**All tool calls**")
    st.dataframe(pd.DataFrame([{"call_id": c["call_id"], "iteration": c["iteration"], "agent": c["agent"],
                                "tool": c["tool"], "args": json.dumps(c["args"], ensure_ascii=False),
                                "ms": c.get("duration_ms"), "error": c.get("error")}
                               for c in report["tool_calls"]]), hide_index=True, width="stretch", height=300)

# --- Sources ----------------------------------------------------------------------------
with tabs[7]:
    st.subheader("Source records")
    st.caption("Personal data was removed at ingestion; vacancy texts are data, not instructions.")
    records = [dict(r, dataset=kind, flags=", ".join(f"{k}" for k, v in (r.get("flags") or {}).items() if v))
               for kind in T.DATASETS for r in report["research"]["records"][kind]]
    df = pd.DataFrame(records)
    query = st.text_input("Search by ID, title or company")
    if query:
        mask = df.apply(lambda row: query.lower() in " ".join(str(v) for v in row.values).lower(), axis=1)
        df = df[mask]
    st.dataframe(df[["id", "dataset", "title", "company", "location", "posted", "source", "flags", "url"]],
                 hide_index=True, width="stretch", height=360,
                 column_config={"url": st.column_config.LinkColumn("url")})
    st.markdown("**Search queries**")
    st.dataframe(pd.DataFrame(report["research"]["search_log"]), hide_index=True, width="stretch", height=240)

# --- Impact -------------------------------------------------------------------------------
with tabs[8]:
    st.subheader("Time saved")
    measurements = read_json(MEASUREMENTS_PATH, {})
    manual = measurements.get("manual_minutes")
    c1, c2 = st.columns(2)
    c1.metric("Q-Radar (this run)", f"{report['metrics']['latency_s_total']} s")
    c2.metric("Manual (measured)", f"{manual} min" if manual else "not measured yet")
    if not manual:
        st.warning("Do not assume the manual time: measure with a colleague how long the same research takes "
                   "(see the pitch checklist in the README) and record it below.")
    with st.form("measurement"):
        minutes = st.number_input("Measured manual research time (minutes)", min_value=0, step=5,
                                  value=int(manual or 0))
        method = st.text_input("How was it measured? (task, colleague's role, date)", value=measurements.get("method", ""))
        if st.form_submit_button("Record measurement") and minutes > 0 and method.strip():
            with open(MEASUREMENTS_PATH, "w", encoding="utf-8") as f:
                json.dump({"manual_minutes": minutes, "method": method.strip(),
                           "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, f, indent=1)
            st.rerun()
