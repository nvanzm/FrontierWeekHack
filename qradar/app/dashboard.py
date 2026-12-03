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

import agents as A  # noqa: E402  (loads .env before any Azure import)
import deploy as D  # noqa: E402
import telemetry  # noqa: E402
import tools as T  # noqa: E402

APPROVALS_PATH = APP_DIR / "approvals.jsonl"
MEASUREMENTS_PATH = APP_DIR / "measurements.json"
AGENT_ORDER = [("orchestrator", "Orchestrator"), ("research", "Market Research"), ("trend", "Trend Analysis"),
               ("financial", "Financial"), ("validation", "Validation"), ("strategy", "Strategy")]
UNCERTAINTY_LABELS = {"laag": "laag", "middel": "middel", "hoog": "hoog (onvoldoende data)"}
# Ordinal single-hue ramp (validated with the dataviz validator, --ordinal, light and dark surfaces)
UNCERTAINTY_COLORS = {"light": ["#1757ac", "#257de0", "#84b9f3"], "dark": ["#9dc8f7", "#338ced", "#1b64be"]}
ACTION_LABELS = {"werf": ("Werven", "blue"), "schoon_bij": ("Bijscholen", "violet"), "monitor": ("Monitoren", "gray"),
                 "geen_advies": ("Geen advies", "gray")}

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
        st.warning(f"Azure-tracing niet beschikbaar ({exc}); lokale trace gebruikt.")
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


def fmt_growth(row: dict) -> str:
    if row.get("growth_pct") is None:
        return "onvoldoende data"
    sign = "+" if row["growth_pct"] > 0 else ""
    return f"{sign}{T.fmt_nl(row['growth_pct'])}%"


def fmt_ci(row: dict) -> str:
    if not row.get("growth_ci95"):
        return "—"
    lo, hi = row["growth_ci95"]
    return f"{T.fmt_nl(lo)}% tot {T.fmt_nl(hi)}%"


exporter, tracing_mode = init_tracing()
base_assumptions = T.load_assumptions()
tax = T.get_taxonomy()


# =============================================================================
# Sidebar: settings and assumptions
# =============================================================================

with st.sidebar:
    st.header("Onderzoek")
    backends = ["offline"] + (["foundry"] if A.PROJECT_CONNECTION_STRING else [])
    backend = st.radio("Agents", backends, index=len(backends) - 1, horizontal=True,
                       help="foundry = echte agents in Microsoft Foundry; offline = dezelfde tools met regels "
                            "i.p.v. LLM (geen Azure-kosten).")
    data_mode = st.selectbox("Databron", ["mock", "cache", "live"],
                             help="mock = synthetische testdata · cache = eerder opgehaalde API-data · "
                                  "live = Adzuna-API (sleutels in .env nodig).")
    if data_mode == "live" and not (os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY")):
        st.warning("Geen Adzuna-sleutels gevonden: Q-Radar valt terug op cache en daarna mock.")
    question = st.text_input("Vraag aan de Strategy Agent (optioneel)",
                             placeholder="Bijv. waar moeten we het komende halfjaar in investeren?")
    inject = st.checkbox("Demo: bouw bewust een fout in",
                         help="Zet in iteratie 0 een opgeblazen getal en een claim zonder bron in de trendclaims. "
                              "De Validation Agent hoort beide te vangen.")
    start = st.button("Start marktonderzoek", type="primary", width="stretch")

    st.divider()
    st.header("Aannames")
    st.caption("Indicatief, geen bewijs van commerciële haalbaarheid. Wijzigingen herberekenen de marges direct; "
               "start een nieuwe run om ze te laten valideren.")
    g = base_assumptions["global"]
    n_min = st.slider("Minimale datapunten voor een trend (N)", 10, 60, int(base_assumptions["analysis"]["min_trend_n"]))
    overhead = st.slider("Overhead op salaris", 0.10, 0.60, float(g["overhead_pct"]), 0.01, format="%.2f")
    utilisation = st.slider("Bezettingsgraad (basis)", 0.50, 0.95, float(g["utilisation"]), 0.01, format="%.2f")
    rate_factor = st.slider("Tariefschaal (alle rollen)", 0.80, 1.20, 1.00, 0.01, format="%.2f")
    recruiter_w = st.slider("Weging recruiter-vacatures", 0.0, 1.0, float(g["recruiter_weight"]), 0.1)
    with st.expander("Tarief en salaris per rol"):
        role_df = pd.DataFrame([{"rol": tax.label(rid), "role_id": rid, "tarief €/u": v["rate_eur_h"],
                                 "salaris €/jaar": v["salary_eur_year"]}
                                for rid, v in base_assumptions["roles"].items()])
        edited = st.data_editor(role_df, hide_index=True, disabled=["rol", "role_id"], width="stretch",
                                column_config={"role_id": None})

assumptions = copy.deepcopy(base_assumptions)
assumptions["analysis"]["min_trend_n"] = n_min
assumptions["global"].update(overhead_pct=overhead, utilisation=utilisation, recruiter_weight=recruiter_w)
for _, row in edited.iterrows():
    assumptions["roles"][row["role_id"]] = {"rate_eur_h": round(float(row["tarief €/u"]) * rate_factor, 2),
                                            "salary_eur_year": float(row["salaris €/jaar"])}


# =============================================================================
# Header
# =============================================================================

st.title("📡 Q-Radar")
st.caption("Marktradar voor de Nederlandse IT-arbeids- en consultancymarkt — 1 orchestrator + 5 specialisten. "
           "Adviezen zijn beslisondersteuning: een mens keurt goed, er wordt niets automatisch uitgevoerd.")


# =============================================================================
# Run with live progress per agent
# =============================================================================

def render_progress(slots, states):
    icons = {"wacht": "⏳", "bezig": "🔄", "klaar": "✅", "fout": "❌"}
    for (key, label), slot in zip(AGENT_ORDER, slots):
        status, detail = states.get(key, ("wacht", ""))
        slot.markdown(f"**{icons[status]} {label}**  \n<small>{detail[:90]}</small>", unsafe_allow_html=True)


if start:
    events: queue.Queue = queue.Queue()
    holder: dict = {}
    run_backend = None
    if backend == "foundry":
        # Create/check the agents in the script thread (a background thread has no Streamlit context, so the
        # cache spinner and error display would not work there).
        try:
            with st.spinner("Foundry-agents controleren of aanmaken..."):
                run_backend = foundry_runner()
        except Exception as exc:
            st.error(A.explain_foundry_error(exc))
            st.stop()
    else:
        run_backend = A.AgentRunner("offline")

    def worker():
        try:
            runner = run_backend
            holder["report"] = D.run_qradar(runner=runner, data_mode=data_mode, assumptions=assumptions,
                                            inject_error=inject, question=question or None, on_event=events.put)
        except Exception as exc:
            holder["error"] = f"{type(exc).__name__}: {exc}"

    thread = threading.Thread(target=worker, daemon=True, name="qradar-run")
    thread.start()
    with st.container(border=True):
        st.subheader("Voortgang per agent")
        slots = [col.empty() for col in st.columns(len(AGENT_ORDER))]
        log_slot = st.empty()
        states, log = {}, []
        while thread.is_alive() or not events.empty():
            while not events.empty():
                ev = events.get()
                status = {"start": "bezig", "done": "klaar", "error": "fout"}.get(ev["status"])
                if status is None:   # 'info' keeps the current state (an info before any start means busy)
                    status = states.get(ev["agent"], ("bezig", ""))[0]
                states[ev["agent"]] = (status, ev["detail"])
                log.append(f"`iter {ev['iteration']}` **{ev['agent']}** — {ev['detail']}")
            render_progress(slots, states)
            log_slot.markdown("\n\n".join(log[-6:]))
            time.sleep(0.15)
        thread.join()
    if "error" in holder:
        st.error(f"Run mislukt: {holder['error']}")
    else:
        report = holder["report"]
        st.session_state["report"] = report
        st.session_state["spans"] = telemetry.spans_as_dicts(exporter, report["trace_id"])
        st.toast(f"Run {report['run_id']} klaar in {report['metrics']['latency_s_total']} s", icon="✅")

report = st.session_state.get("report")
if report is None:
    latest = D.RUNS_DIR / "latest.json"
    st.info("Nog geen run in deze sessie. Klik links op **Start marktonderzoek**"
            + (" of laad de laatste opgeslagen run." if latest.exists() else "."))
    if latest.exists() and st.button("Laad laatste opgeslagen run"):
        st.session_state["report"] = read_json(latest, None)
        st.session_state["spans"] = []
        st.rerun()
    st.stop()


# =============================================================================
# Results
# =============================================================================

if report["synthetic_data"]:
    st.warning("**SYNTHETISCHE MOCK-DATA** — fictieve bedrijven en vacatures. De uitkomst laat zien hoe Q-Radar werkt, "
               "niet hoe de markt ervoor staat.", icon="🧪")
elif report["data_mode"] == "cache":
    st.info("Gecachete API-data: zie het tabblad Bronnen voor de ophaaldatum per zoekvraag.", icon="🗄️")
if report["backend"] != "foundry":
    st.info("Offline-modus: dezelfde tools en validatie, maar regels in plaats van LLM-beslissingen.", icon="🔌")

vac, tnd = report["vacancies"], report["tenders"]
validation = report["validation"]
sufficient = [r for r in vac["roles"] if r["n"] and r["n_eff"] >= report["params"]["min_trend_n"]]
cols = st.columns(6)
cols[0].metric("Validatie", "OK" if validation["passed"] else "deels", border=True,
               help="Laag 1 (code) en laag 2 (LLM-oordeel) na maximaal 2 feedback-iteraties.")
cols[1].metric("Met trend", f"{len(sufficient)}/{len([r for r in vac['roles'] if r['n']])}", border=True,
               help=f"Rollen met een trend: alleen bij gewogen n ≥ {report['params']['min_trend_n']} vacatures.")
cols[2].metric("Duplicaten", f"{T.fmt_nl(vac['duplicate_ratio_pct'])}%", border=True,
               help="Duplicaatratio in de vacatures (verwijderd vóór de analyse).")
cols[3].metric("Iteraties", report["metrics"]["iterations"], border=True)
cols[4].metric("Tool-calls", report["metrics"]["tool_calls_total"], border=True)
cols[5].metric("Doorlooptijd", f"{report['metrics']['latency_s_total']} s", border=True,
               help=f"{report['metrics']['tokens_total']} tokens")

if report.get("demo_injected_error"):
    d = report["demo_injected_error"]
    caught = d["value_error_caught"] and d["source_error_caught"]
    (st.success if caught else st.error)(
        f"**Demo-fout {'gevangen' if caught else 'NIET gevangen'}** — opgeblazen waarde in `{d['value_claim']}` "
        f"({T.fmt_nl(d['original_value'])} → {T.fmt_nl(d['injected_value'])}) en ontbrekende bron in "
        f"`{d['source_claim']}`. De Orchestrator liet de Trend Analysis Agent opnieuw rekenen.", icon="🛡️")

tabs = st.tabs(["Aanbevelingen", "Rollen (vacatures)", "Inhuuropdrachten", "Skills", "Marges (indicatief)",
                "Validatie & bias", "Trace", "Bronnen", "Impact"])

# --- Aanbevelingen ---------------------------------------------------------------
with tabs[0]:
    strategy = report["strategy"]
    claims_by_id = {c["claim_id"]: c for c in report["claims"]}
    st.markdown(f"**Vertrouwen:** {strategy['confidence']} · {strategy['rationale']}")
    approvals = {a["recommendation_id"]: a for a in load_approvals(report["run_id"])}
    for rec in strategy["recommendations"]:
        label, color = ACTION_LABELS.get(rec["action"], (rec["action"], "gray"))
        with st.container(border=True):
            top = st.columns([5, 2])
            top[0].markdown(f"**{rec['id']}** · :{color}-badge[{label}]  \n{rec['text']}")
            decision = approvals.get(rec["id"])
            if decision:
                top[1].success(f"{decision['decision']} — {decision['reason']}", icon="🧑‍⚖️")
            with st.expander("Onderbouwing: claims en bronnen"):
                for cid in rec.get("claim_refs", []):
                    c = claims_by_id.get(cid)
                    if c:
                        st.markdown(f"- `{cid}` {c['text']}  \n  bronnen: {', '.join(f'`{s}`' for s in c['source_ids'])}"
                                    f" · berekend door `{c['derived_by']['tool']}` (call `{c['derived_by']['call_id']}`)")
            if not decision:
                with st.form(f"approve-{rec['id']}"):
                    choice = st.radio("Besluit", ["Goedkeuren", "Afwijzen"], horizontal=True, key=f"c-{rec['id']}")
                    reason = st.text_input("Reden (verplicht)", key=f"r-{rec['id']}")
                    role = st.text_input("Rol van de beoordelaar (geen naam)", placeholder="bijv. recruitment lead",
                                         key=f"o-{rec['id']}")
                    if st.form_submit_button("Vastleggen"):
                        if not reason.strip():
                            st.error("Geef een reden op.")
                        else:
                            entry = {"run_id": report["run_id"], "recommendation_id": rec["id"], "decision": choice,
                                     "reason": reason.strip(), "reviewer_role": role.strip() or None,
                                     "recommendation": rec["text"],
                                     "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                            with open(APPROVALS_PATH, "a", encoding="utf-8") as f:
                                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
                            st.rerun()
    if strategy.get("rejected"):
        st.markdown("**Afgewezen door de post-check** (niet getoond als advies):")
        for rec in strategy["rejected"]:
            st.markdown(f"- {rec.get('id')}: {rec.get('text')} — _{'; '.join(rec.get('issues', []))}_")
    st.caption("Goedkeuringen worden lokaal vastgelegd in app/approvals.jsonl (zonder namen).")

# --- Rollen (vacatures) -------------------------------------------------------------
with tabs[1]:
    rows = [r for r in vac["roles"] if r["n"]]
    fin = report["financial"]
    chart_df = pd.DataFrame([{"Rol": r["label"], "Vraag-index": r["vraag_index"], "n (gewogen)": r["n_eff"],
                              "Groei": fmt_growth(r), "Onzekerheid": UNCERTAINTY_LABELS[r["uncertainty"]]}
                             for r in rows])
    st.subheader("Vraag-index per rol (vacatures)")
    st.caption(f"100 = meest gevraagde rol. Kleur = onzekerheid; 'hoog' betekent minder dan "
               f"{report['params']['min_trend_n']} gewogen vacatures, dus geen trend.")
    chart = (
        alt.Chart(chart_df)
        .mark_bar(cornerRadiusEnd=4, size=16)
        .encode(
            x=alt.X("Vraag-index:Q", scale=alt.Scale(domain=[0, 100]), title="Vraag-index",
                    axis=alt.Axis(values=[0, 25, 50, 75, 100])),
            y=alt.Y("Rol:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
            color=alt.Color("Onzekerheid:N", title="Onzekerheid",
                            scale=alt.Scale(domain=list(UNCERTAINTY_LABELS.values()),
                                            range=UNCERTAINTY_COLORS[theme_type()])),
            tooltip=["Rol", "Vraag-index", "n (gewogen)", "Groei", "Onzekerheid"],
        )
        .properties(height=max(220, 26 * len(chart_df)))
    )
    st.altair_chart(chart, width="stretch")

    table = pd.DataFrame([{
        "Rol": r["label"], "Vraag-index": r["vraag_index"], "n (gewogen)": r["n_eff"], "Groei": fmt_growth(r),
        "95%-BI groei": fmt_ci(r),
        "Marge basis (indicatief)": next((f"{T.fmt_nl(s['margin_pct'])}%" for s in fin.get(r["role_id"], {})
                                          .get("scenarios", []) if s["scenario"] == "base"), "n.v.t."),
        "Onzekerheid": r["uncertainty"], "Bron-ID's": ", ".join([r["stat_id"]] + r["sample_ids"][:3]),
    } for r in rows])
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Groei = verandering in aandeel tussen de eerste en tweede helft van de periode. "
               "Marges zijn indicatief (aanname), geen bewijs van commerciële haalbaarheid.")
    if report.get("interpretation"):
        st.markdown("**Interpretatie (Trend Analysis Agent)**")
        for s in report["interpretation"]:
            mark = "✅" if s.get("validated") else "⚠️ niet gevalideerd —"
            st.markdown(f"{mark} {s.get('text')}  \n<small>claims: {', '.join(s.get('claim_refs', []))}</small>",
                        unsafe_allow_html=True)

# --- Inhuuropdrachten ---------------------------------------------------------------
with tabs[2]:
    st.subheader("Inhuuropdrachten (apart van vacatures, nooit opgeteld)")
    rows = [r for r in tnd["roles"] if r["n"]]
    rates = {rid: f.get("rate_context") for rid, f in report["financial"].items()}
    st.dataframe(pd.DataFrame([{
        "Rol": r["label"], "Vraag-index": r["vraag_index"], "n": r["n_eff"], "Groei": fmt_growth(r),
        "Mediaan max. uurtarief": (f"€{T.fmt_nl(rates[r['role_id']]['median_max_rate_eur_h'])}"
                                   if rates.get(r["role_id"]) else "—"),
        "Onzekerheid": r["uncertainty"], "Bron-ID's": ", ".join([r["stat_id"]] + r["sample_ids"][:3]),
    } for r in rows]), hide_index=True, width="stretch")
    st.caption("Maximumtarieven uit aanbestedingen zijn een plafond, geen gerealiseerd tarief.")

# --- Skills -------------------------------------------------------------------------
with tabs[3]:
    for title, stats in (("Vacatures", vac), ("Inhuuropdrachten", tnd)):
        st.subheader(title)
        st.dataframe(pd.DataFrame([{"Skill": s["label"], "n (gewogen)": s["n_eff"], "% van records": s["share_pct"],
                                    "Groei": fmt_growth(s), "Bron-ID": s["stat_id"]}
                                   for s in stats["skills"][:15]]), hide_index=True, width="stretch")

# --- Marges ---------------------------------------------------------------------------
with tabs[4]:
    st.subheader("Indicatieve marges — label: indicatief/aanname")
    changed = assumptions["global"] != report["assumptions"]["global"] or \
        assumptions["roles"] != report["assumptions"]["roles"]
    if changed:
        st.info("De aannames in de zijbalk wijken af van de run: de marges hieronder zijn direct herberekend, maar "
                "nog niet gevalideerd. Start een nieuwe run om ze als claims te laten valideren.")
    out = []
    g_now = assumptions["global"]
    for rid, f in report["financial"].items():
        salary = f["salary"]["value"] if f["salary"]["source"] != "aanname" else assumptions["roles"][rid]["salary_eur_year"]
        row = {"Rol": f["label"], "Salaris €/jaar": salary, "Bron salaris": f["salary"]["source"],
               "Tarief €/u": assumptions["roles"][rid]["rate_eur_h"]}
        for name, sc in assumptions["scenarios"].items():
            util = min(max(g_now["utilisation"] + sc["utilisation_delta"], 0.3), 0.98)
            res = T.estimate_margin(assumptions["roles"][rid]["rate_eur_h"] * sc["rate_factor"], salary,
                                    g_now["overhead_pct"], util, g_now["hours_per_year"])
            row[f"Marge {name}"] = f"{T.fmt_nl(res['margin_pct'])}%"
            if name == "base":
                row["Marge basis €/jaar"] = res["margin_eur_year"]
        out.append(row)
    st.dataframe(pd.DataFrame(out), hide_index=True, width="stretch")
    with st.expander("Waarschuwingen van de Financial Agent"):
        for rid, f in report["financial"].items():
            for w in f.get("warnings", []):
                st.markdown(f"- **{f['label']}**: {w}")

# --- Validatie & bias -------------------------------------------------------------------
with tabs[5]:
    st.subheader("Validatie per iteratie")
    st.dataframe(pd.DataFrame([{
        "Iteratie": it["iteration"], "Zoekvragen": len(it.get("queries") or []),
        "Laag 1 (code)": "akkoord" if it["layer1"]["pass"] else "niet akkoord", "Fouten": it["layer1"]["n_errors"],
        "Aanvullend onderzoek": len(it["layer1"]["needs_more_research"]),
        "Laag 2 (LLM)": "akkoord" if it["llm_validation"].get("pass") else "niet akkoord",
        "Oordeel": it["llm_validation"].get("judgement", ""),
    } for it in report["iterations"]]), hide_index=True, width="stretch")
    st.markdown("**Meldingen in de laatste iteratie**")
    for issue in validation["layer1"]["issues"]:
        icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}[issue["severity"]]
        st.markdown(f"{icon} `{issue['code']}` {issue['message']}")
    st.markdown("**Bias en aannames**")
    for note in vac["bias_notes"] + [n for n in tnd["bias_notes"] if n not in vac["bias_notes"]]:
        st.markdown(f"- {note}")
    st.markdown("**Datakwaliteit (bij inname)**")
    st.json({"vacatures": vac["ingest_flags"], "inhuuropdrachten": tnd["ingest_flags"]}, expanded=False)

# --- Trace ------------------------------------------------------------------------------
with tabs[6]:
    st.subheader("Van bewering naar toolaanroep")
    st.caption(f"Trace-ID `{report['trace_id']}`" + (" · ook geëxporteerd naar Application Insights "
                                                    "(Foundry portal → Tracing)" if tracing_mode == "azure" else
                                                    " · lokale trace (geen Azure)"))
    spans = st.session_state.get("spans") or []
    referenced = [cid for rec in report["strategy"]["recommendations"] for cid in rec.get("claim_refs", [])]
    if spans and referenced:
        claim_id = st.selectbox("Kies een claim uit het advies", sorted(set(referenced)))
        trail = telemetry.claim_trail(spans, claim_id)
        if trail and trail["tool"]:
            c, t, a = trail["claim"]["attributes"], trail["tool"], trail["agent"]
            st.markdown(f"1. **Claim** `{claim_id}` — {c.get('qradar.claim.text')}")
            st.markdown(f"2. **Toolaanroep** `{t['name']}` · call `{t['attributes'].get('qradar.call_id')}` · agent "
                        f"`{t['attributes'].get('qradar.agent')}` · {t['duration_ms']} ms · args "
                        f"`{t['attributes'].get('qradar.tool.args')}`")
            if a:
                st.markdown(f"3. **Binnen** `{a['name']}` (iteratie {a['attributes'].get('qradar.iteration')})")
            st.markdown(f"4. **Bronnen** {', '.join(f'`{s}`' for s in c.get('qradar.claim.source_ids', []))}")
        counts = pd.Series([".".join(s["name"].split(".")[:2]) for s in spans]).value_counts()
        st.markdown("**Spans in deze run:** " + " · ".join(f"{k}: {v}" for k, v in counts.items()))
    else:
        st.info("Geen spans in deze sessie (bijvoorbeeld na het laden van een opgeslagen run). Start een nieuwe run.")
    st.markdown("**Alle tool-calls**")
    st.dataframe(pd.DataFrame([{"call_id": c["call_id"], "iteratie": c["iteration"], "agent": c["agent"],
                                "tool": c["tool"], "args": json.dumps(c["args"], ensure_ascii=False),
                                "ms": c.get("duration_ms"), "fout": c.get("error")}
                               for c in report["tool_calls"]]), hide_index=True, width="stretch", height=300)

# --- Bronnen ----------------------------------------------------------------------------
with tabs[7]:
    st.subheader("Bronrecords")
    st.caption("Persoonsgegevens zijn bij inname verwijderd; vacatureteksten zijn data, geen instructies.")
    records = [dict(r, dataset=kind, flags=", ".join(f"{k}" for k, v in (r.get("flags") or {}).items() if v))
               for kind in T.DATASETS for r in report["research"]["records"][kind]]
    df = pd.DataFrame(records)
    query = st.text_input("Zoek op ID, titel of bedrijf")
    if query:
        mask = df.apply(lambda row: query.lower() in " ".join(str(v) for v in row.values).lower(), axis=1)
        df = df[mask]
    st.dataframe(df[["id", "dataset", "title", "company", "location", "posted", "source", "flags", "url"]],
                 hide_index=True, width="stretch", height=360,
                 column_config={"url": st.column_config.LinkColumn("url")})
    st.markdown("**Zoekvragen**")
    st.dataframe(pd.DataFrame(report["research"]["search_log"]), hide_index=True, width="stretch", height=240)

# --- Impact -------------------------------------------------------------------------------
with tabs[8]:
    st.subheader("Tijdwinst")
    measurements = read_json(MEASUREMENTS_PATH, {})
    manual = measurements.get("manual_minutes")
    c1, c2 = st.columns(2)
    c1.metric("Q-Radar (deze run)", f"{report['metrics']['latency_s_total']} s")
    c2.metric("Handmatig (gemeten)", f"{manual} min" if manual else "nog niet gemeten")
    if not manual:
        st.warning("Neem de handmatige tijd niet aan: meet bij een collega hoe lang hetzelfde onderzoek duurt "
                   "(zie pitch-checklist in de README) en leg het hieronder vast.")
    with st.form("measurement"):
        minutes = st.number_input("Gemeten handmatige onderzoekstijd (minuten)", min_value=0, step=5,
                                  value=int(manual or 0))
        method = st.text_input("Hoe gemeten? (taak, rol van de collega, datum)", value=measurements.get("method", ""))
        if st.form_submit_button("Meting vastleggen") and minutes > 0 and method.strip():
            with open(MEASUREMENTS_PATH, "w", encoding="utf-8") as f:
                json.dump({"manual_minutes": minutes, "method": method.strip(),
                           "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, f, indent=1)
            st.rerun()
