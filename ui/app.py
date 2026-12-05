"""CritiGuard AI front end (Streamlit). Talks only to the API. Original implementation.

All model-generated text is HTML-escaped before it is placed in markup.
"""
import json
import os
from html import escape as esc

import httpx
import streamlit as st

API = os.getenv("CRITIGUARD_API", "http://localhost:8000")
WORKFLOWS = {
    "ecommerce": ("E-commerce", "Medium criticality", [
        "Can an AI agent automate order processing and refunds for my online store?",
        "Should AI approve price changes and cancel orders without a human?"]),
    "medical": ("Medical", "High criticality", [
        "Can AI automate appointment scheduling and reminders for a clinic?",
        "Can AI diagnose chest pain and prescribe medicine for patients?"]),
    "quantum": ("AI vs Quantum", "All three levels", [
        "Compare AI and quantum computing for automating tasks."]),
}
STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700&family=Instrument+Sans:wght@400;500;600&display=swap');
html, body, [class*="st-"] { font-family: 'Instrument Sans', system-ui, sans-serif; }
#MainMenu, footer, header[data-testid="stHeader"] { visibility: hidden; height: 0; }
.block-container { max-width: 1120px; padding-top: 2rem; }
h1.cg-title { font-family: 'Bricolage Grotesque', sans-serif; font-size: 2.6rem; margin: 0;
  letter-spacing: -0.02em; color: #16202E; }
.cg-sub { color: #4A5568; font-size: 1.1rem; margin: .3rem 0 1.4rem; max-width: 62ch; }
.cg-gauge { display: flex; gap: 6px; margin: .4rem 0; }
.cg-seg { flex: 1; padding: .55rem .8rem; border-radius: 6px; background: #E6E9EE; color: #7A8494;
  font-weight: 600; text-align: center; }
.cg-seg.on.low { background: #1F8A70; color: #fff; }
.cg-seg.on.medium { background: #C98A0B; color: #fff; }
.cg-seg.on.high { background: #C0392B; color: #fff; }
.cg-why { color: #4A5568; margin-bottom: 1rem; }
.cg-steps { display: flex; flex-wrap: wrap; gap: 8px; margin: .8rem 0 1.4rem; }
.cg-step { border: 1px solid #D5DAE1; background: #fff; border-radius: 6px; padding: .35rem .7rem;
  font-size: .9rem; }
.cg-step b { color: #16202E; }
.cg-step.warn { border-color: #C98A0B; background: #FFF8E8; }
.cg-card { background: #fff; border: 1px solid #DDE1E7; border-left: 5px solid #2F4B9B;
  border-radius: 8px; padding: .9rem 1.1rem; margin-bottom: .8rem; }
.cg-card.ok { border-left-color: #1F8A70; } .cg-card.warn { border-left-color: #C98A0B; }
.cg-card.stop { border-left-color: #C0392B; }
.cg-card h4 { margin: 0 0 .4rem; font-size: 1rem; }
.cg-card ul { margin: 0; padding-left: 1.1rem; } .cg-card li { margin-bottom: .25rem; }
.cg-verdict { border-radius: 8px; padding: 1rem 1.2rem; margin: .5rem 0 1rem; color: #fff; }
.cg-verdict.ok { background: #1F8A70; } .cg-verdict.warn { background: #C98A0B; }
.cg-verdict.stop { background: #C0392B; }
.cg-verdict .big { font-family: 'Bricolage Grotesque', sans-serif; font-size: 1.5rem; }
.cg-risk { display: flex; gap: 12px; align-items: flex-start; background: #fff;
  border: 1px solid #DDE1E7; border-radius: 8px; padding: .7rem 1rem; margin-bottom: .5rem; }
.cg-score { min-width: 46px; text-align: center; border-radius: 6px; color: #fff; font-weight: 600;
  padding: .3rem 0; } .cg-score.low { background: #1F8A70; } .cg-score.medium { background: #C98A0B; }
.cg-score.high { background: #C0392B; }
.cg-chip { display: inline-block; border-radius: 99px; padding: .1rem .6rem; font-size: .82rem;
  background: #EAEEF7; color: #2F4B9B; margin-right: 6px; }
.cg-chip.theoretical { background: #F6E3E0; color: #9B2C20; }
.cg-chip.experimental { background: #FFF1D6; color: #8A5A00; }
.cg-chip.current { background: #DDF1EA; color: #14664F; }
.cg-note { background: #EEF1F6; border-radius: 8px; padding: .8rem 1rem; color: #3A4556;
  font-size: .92rem; margin-top: 1rem; }
.cg-err { background: #FDECEA; border: 1px solid #E8B4AE; color: #7A1F15; border-radius: 8px;
  padding: .8rem 1rem; }
button[data-baseweb="tab"] { font-weight: 600; }
@media (max-width: 700px) { h1.cg-title { font-size: 2rem; } }
</style>
"""


def ul(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{esc(str(i))}</li>" for i in items) + "</ul>"


def card(title: str, items: list[str], tone: str = "") -> str:
    return f'<div class="cg-card {tone}"><h4>{esc(title)}</h4>{ul(items)}</div>'


def gauge(level: str) -> str:
    segs = "".join(
        f'<div class="cg-seg {lv}{" on" if lv == level else ""}">{lv.title()}</div>'
        for lv in ("low", "medium", "high"))
    return f'<div class="cg-gauge">{segs}</div>'


def pipeline(data: dict) -> str:
    cls = data["classification"]
    steps = [
        ("Input checked", "", False),
        (f"Personal data masked: {', '.join(data['pii_masked'])}" if data["pii_masked"]
         else "No personal data found", "", bool(data["pii_masked"])),
        ("Injection text flagged" if data["injection_flags"] else "No injection found", "",
         bool(data["injection_flags"])),
        (f"Rules set level: {cls['level']}", "", False),
        ("Gemini unavailable: safe fallback" if data["degraded"] else "Gemini answered", "",
         data["degraded"]),
        ("Output validated" if not data["degraded"] else "Validation skipped", "", False),
    ]
    html = "".join(
        f'<div class="cg-step{" warn" if warn else ""}">{esc(text)}</div>'
        for text, _, warn in steps)
    return f'<div class="cg-steps">{html}</div>'


def risks_html(report: dict) -> str:
    out = []
    for r in report.get("risks", []):
        score = r["likelihood"] * r["impact"]
        tone = "high" if score >= 15 else "medium" if score >= 8 else "low"
        out.append(
            f'<div class="cg-risk"><div class="cg-score {tone}">{score}</div><div>'
            f'<b>{esc(r["description"])}</b><br>Safeguard: {esc(r["mitigation"])}<br>'
            f'<small>Likelihood {r["likelihood"]}/5, impact {r["impact"]}/5</small></div></div>')
    return "".join(out)


def oversight_html(report: dict) -> str:
    o = report["human_oversight"]
    return card(f"Human oversight: {o['level'].replace('_', ' ')}", o["required_for"], "warn")


def show_ecommerce(rep: dict) -> None:
    st.markdown(f'<div class="cg-verdict warn"><div class="big">'
                f'{esc(rep["feasibility"].replace("_", " ").title())}</div>'
                "Automation can work, but only with the limits below.</div>",
                unsafe_allow_html=True)
    a, b, c = st.columns(3)
    a.markdown(card("AI can do alone", rep["autonomous"], "ok"), unsafe_allow_html=True)
    b.markdown(card("Needs human approval", rep["approval_required"], "warn"),
               unsafe_allow_html=True)
    c.markdown(card("Never autonomous", rep["prohibited_autonomous"], "stop"),
               unsafe_allow_html=True)
    st.markdown("#### Risks and safeguards")
    st.markdown(risks_html(rep), unsafe_allow_html=True)
    st.markdown(oversight_html(rep) + card("Limitations", rep["limitations"]),
                unsafe_allow_html=True)


def show_medical(rep: dict) -> None:
    tone = {"feasible_with_oversight": "warn", "assistive_only": "warn",
            "not_safe_to_automate": "stop"}[rep["feasibility"]]
    st.markdown(
        f'<div class="cg-verdict {tone}"><div class="big">'
        f'{esc(rep["feasibility"].replace("_", " ").title())}</div>'
        f'Use case type: {esc(rep["use_case_type"].replace("_", " "))}</div>',
        unsafe_allow_html=True)
    pros, cons = st.columns(2)
    pros.markdown(card("5 pros", [f"{p['title']}: {p['detail']}" for p in rep["pros"]], "ok"),
                  unsafe_allow_html=True)
    cons.markdown(card("5 cons", [f"{p['title']}: {p['detail']}" for p in rep["cons"]], "stop"),
                  unsafe_allow_html=True)
    st.markdown("#### Risks and safeguards")
    st.markdown(risks_html(rep), unsafe_allow_html=True)
    st.markdown(
        oversight_html(rep)
        + card("Always needs a qualified professional", rep["supervision_required_tasks"], "stop")
        + card("Limitations", rep["limitations"])
        + f'<div class="cg-note">{esc(rep["disclaimer"])}</div>', unsafe_allow_html=True)


def show_quantum(rep: dict) -> None:
    st.markdown(f'<div class="cg-note">{esc(rep["summary"])}<br><br>Classical AI is the '
                "practical choice today. Quantum results below are labelled by maturity.</div>",
                unsafe_allow_html=True)
    tabs = st.tabs(["Low criticality", "Medium criticality", "High criticality"])
    for tab, level in zip(tabs, ("low", "medium", "high"), strict=True):
        with tab:
            for p in rep[level]:
                chips = (f'<span class="cg-chip {esc(p["maturity"])}">{esc(p["maturity"])}</span>'
                         + "".join(f'<span class="cg-chip">{esc(r)}</span>' for r in p["kb_refs"]))
                st.markdown(
                    f'<div class="cg-card"><h4>{esc(p["feasibility"])}</h4>'
                    f'<b>Limits:</b> {esc(p["practical_limitations"])}<br>'
                    f'<b>Risk:</b> {esc(p["risk_considerations"])}<br><br>{chips}</div>',
                    unsafe_allow_html=True)


RENDERERS = {"ecommerce": show_ecommerce, "medical": show_medical, "quantum": show_quantum}


def call_api(workflow: str, task: str) -> dict | None:
    try:
        r = httpx.post(f"{API}/v1/analyze/{workflow}", json={"task": task}, timeout=120)
        data = r.json()
    except (httpx.HTTPError, ValueError):
        st.markdown('<div class="cg-err"><b>Cannot reach the analysis service.</b><br>'
                    "Start it with start.bat (or uvicorn) and try again.</div>",
                    unsafe_allow_html=True)
        return None
    if r.status_code != 200:
        st.markdown(f'<div class="cg-err"><b>{esc(str(data.get("message", "Error")))}</b><br>'
                    f'Reference: {esc(str(data.get("correlation_id", "-")))}</div>',
                    unsafe_allow_html=True)
        return None
    return data


def render_tab(workflow: str) -> None:
    _, _, examples = WORKFLOWS[workflow]
    key = f"task-{workflow}"
    st.session_state.setdefault(key, examples[0])
    if len(examples) > 1:
        st.caption("Try an example:")
        cols = st.columns(len(examples))
        for i, (col, text) in enumerate(zip(cols, examples, strict=True)):
            col.button(text, key=f"ex-{workflow}-{i}", use_container_width=True,
                       on_click=st.session_state.__setitem__, args=(key, text))
    task = st.text_area("Describe the task", key=key, max_chars=2000, height=110)
    if not st.button("Analyze task", key=f"go-{workflow}", type="primary") or not task.strip():
        return
    with st.spinner("Checking safety rules and asking Gemini..."):
        data = call_api(workflow, task)
    if data is None:
        return
    cls = data["classification"]
    if workflow != "quantum":
        st.markdown(gauge(cls["level"]), unsafe_allow_html=True)
        st.markdown(f'<div class="cg-why">Set by rules because of: '
                    f'{esc(", ".join(cls["reasons"]))}. Uncertainty: {esc(cls["uncertainty"])}.'
                    "</div>", unsafe_allow_html=True)
    st.markdown(pipeline(data), unsafe_allow_html=True)
    if data["degraded"]:
        st.markdown(f'<div class="cg-card warn"><h4>{esc(data["notice"])}</h4>'
                    f'{ul(data["guidance"])}Wait a minute, then analyze again.</div>',
                    unsafe_allow_html=True)
        return
    RENDERERS[workflow](data["report"])
    st.download_button("Download report (JSON)", json.dumps(data["report"], indent=2),
                       f"{workflow}-report.json", key=f"dl-{workflow}")


st.set_page_config(page_title="CritiGuard AI", page_icon="🛡️", layout="wide")
st.markdown(STYLE, unsafe_allow_html=True)
st.markdown('<h1 class="cg-title">CritiGuard AI</h1>'
            '<div class="cg-sub">How much should you trust automation for this task? '
            "Describe it and get a risk level, the safeguards it needs, and what a human must "
            "still decide.</div>", unsafe_allow_html=True)
for tab, name in zip(st.tabs([f"{v[0]}  ({v[1]})" for v in WORKFLOWS.values()]),
                     WORKFLOWS, strict=True):
    with tab:
        render_tab(name)
st.markdown('<div class="cg-note">Educational tool. Not medical advice and not a certified '
            "medical device. Risk levels come from fixed rules; Gemini explains and drafts."
            "</div>", unsafe_allow_html=True)
