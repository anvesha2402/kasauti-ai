"""Kasauti AI - Proof before publish.

Streamlit prototype of Kasauti Green: checks green and organic marketing claims
against Indian rules (CCPA 2024, ASCI 2024, FSSAI Organic 2017) before they go live.

Run locally:  streamlit run app.py
"""
import base64
import html
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent

LOGO_PATH = next((p for p in (ROOT / "assets" / "logo.svg", ROOT / "logo.svg") if p.exists()), None)
st.set_page_config(page_title="Kasauti AI · Proof before publish", page_icon=str(LOGO_PATH) if LOGO_PATH else "✔️",
                   layout="wide", initial_sidebar_state="expanded")

# Secrets (Streamlit Cloud or .streamlit/secrets.toml) -> environment, before the engine loads.
try:
    for _k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "KASAUTI_MODEL", "KASAUTI_GEMINI_MODEL", "KASAUTI_EFFORT"):
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass

try:
    from kasauti.ai_engine import ai_available, model_name, provider
    from kasauti.engine import run_check
    from kasauti.report import to_markdown
    from kasauti.rulebook import RULES, VERDICT_COLOUR, VERDICT_ICON, VERDICT_LABEL
except ModuleNotFoundError:  # files uploaded flat (no kasauti/ folder)
    from ai_engine import ai_available, model_name, provider
    from engine import run_check
    from report import to_markdown
    from rulebook import RULES, VERDICT_COLOUR, VERDICT_ICON, VERDICT_LABEL


def find_file(*names):
    """Works whether files sit in assets/ and data/ folders or all at the top level."""
    for n in names:
        p = ROOT / n
        if p.exists():
            return p
    raise FileNotFoundError(names[0])


LOGO_B64 = base64.b64encode(find_file("assets/logo.svg", "logo.svg").read_bytes()).decode()
TERRACOTTA, IVORY, MUSTARD, INDIGO, INK = "#C44E2E", "#F9F6EF", "#E2B441", "#2E3A8C", "#2A1D17"
SOFT = {"Pass": "#E6F1EA", "Review": "#FDF0DC", "Block": "#F7E3E2"}

# --------------------------------------------------------------------------- styles
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@500;600;700;800&family=Open+Sans:wght@400;500;600&display=swap');
html, body, [class*="css"], .stMarkdown, .stTextInput, .stTextArea, .stSelectbox, p, li, label {{ font-family: 'Open Sans', sans-serif; }}
h1, h2, h3, h4, .k-h {{ font-family: 'Montserrat', sans-serif !important; color: {INK}; letter-spacing: -0.01em; }}
.block-container {{ padding-top: 3.2rem; max-width: 1280px; }}
[data-testid="stSidebar"] {{ background: #1E1B19; }}
[data-testid="stSidebar"] * {{ color: #EDE6DA; }}
[data-testid="stSidebar"] .stToggle label p {{ color: #EDE6DA !important; }}
.k-brand {{ display:flex; align-items:center; gap:14px; margin-bottom: 4px; }}
.k-brand img {{ width:54px; height:54px; }}
.k-word {{ font-family:'Montserrat',sans-serif; font-weight:800; font-size:40px; line-height:1; color:{INK}; }}
.k-word span {{ color:{TERRACOTTA}; }}
.k-sub {{ font-family:'Montserrat',sans-serif; font-weight:700; letter-spacing:.22em; font-size:11px; color:{TERRACOTTA}; margin-top:4px; }}
.k-tag {{ font-family:'Montserrat',sans-serif; font-weight:800; font-size:20px; color:{INK}; text-align:right; }}
.k-tag small {{ display:block; font-weight:500; font-size:12px; color:#7a6d63; font-family:'Open Sans',sans-serif; }}
.k-card {{ background:#FFFFFF; border:1px solid #E8E0D2; border-radius:16px; padding:18px 20px; margin-bottom:14px; }}
.k-eyebrow {{ font-family:'Montserrat',sans-serif; font-weight:700; font-size:11px; letter-spacing:.14em; color:#8a7c70; text-transform:uppercase; margin-bottom:6px; }}
.k-claim {{ font-family:'Montserrat',sans-serif; font-weight:700; font-size:22px; color:{INK}; line-height:1.35; }}
.k-claim mark {{ padding:1px 4px; border-radius:5px; }}
.k-stamp {{ display:inline-flex; align-items:center; gap:10px; color:#fff; font-family:'Montserrat',sans-serif; font-weight:700;
           font-size:18px; padding:9px 22px 9px 14px; border-radius:999px; }}
.k-stamp b {{ display:inline-flex; width:26px; height:26px; border-radius:50%; background:rgba(255,255,255,.22); align-items:center; justify-content:center; font-size:15px; }}
.k-flow {{ display:flex; align-items:center; gap:0; margin:6px 0 16px 0; }}
.k-step {{ display:flex; flex-direction:column; align-items:center; gap:4px; min-width:76px; }}
.k-step .ic {{ width:42px; height:42px; border-radius:12px; display:flex; align-items:center; justify-content:center; font-size:19px; }}
.k-step .t {{ font-family:'Montserrat',sans-serif; font-weight:700; font-size:12px; color:{INK}; }}
.k-line {{ flex:1; height:2px; background:#E2D9C9; margin-bottom:18px; }}
.k-find {{ border-left:4px solid; border-radius:10px; padding:10px 14px; margin-bottom:10px; background:#FBF9F4; }}
.k-find .r {{ font-family:'Montserrat',sans-serif; font-weight:700; font-size:14px; color:{INK}; }}
.k-find .b {{ font-size:12px; color:#7a6d63; margin-top:3px; }}
.k-pill {{ display:inline-block; font-size:11px; font-weight:700; padding:2px 9px; border-radius:999px; color:#fff; margin-left:6px; font-family:'Montserrat',sans-serif; }}
.k-rewrite {{ background:#EEF5EF; border:1px solid #CFE3D5; border-radius:14px; padding:14px 16px; }}
.k-rewrite .q {{ font-family:'Montserrat',sans-serif; font-weight:700; font-size:16px; color:#1f4d33; }}
.k-note {{ background:#FDF3E1; border:1px solid #F3D9A8; border-radius:10px; padding:8px 12px; font-size:13px; margin-top:10px; }}
.k-mod {{ display:flex; align-items:center; gap:10px; padding:9px 11px; border-radius:12px; margin-bottom:8px; background:#2A2623; }}
.k-mod.on {{ background:#2E3B30; border:1px solid #4E7A5B; }}
.k-mod .n {{ font-family:'Montserrat',sans-serif; font-weight:700; font-size:14px; }}
.k-mod .s {{ font-size:11px; opacity:.7; }}
.k-status {{ font-size:12px; padding:8px 10px; border-radius:10px; background:#2A2623; margin-top:6px; }}
.k-empty {{ text-align:center; padding:48px 20px; color:#8a7c70; }}
.k-empty .big {{ font-family:'Montserrat',sans-serif; font-weight:800; font-size:26px; color:{INK}; margin-bottom:6px; }}
.stButton>button[kind="primary"], .stDownloadButton>button {{ border-radius:999px; font-family:'Montserrat',sans-serif; font-weight:700; }}
.stTabs [data-baseweb="tab"] {{ font-family:'Montserrat',sans-serif; font-weight:700; }}
.k-foot {{ font-size:11px; color:#9a8d80; margin-top:30px; text-align:center; }}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- helpers
@st.cache_data
def load_samples():
    df = pd.read_csv(find_file("data/claims_test_set.csv", "claims_test_set.csv"), dtype=str).fillna("")
    return df


@st.cache_data
def load_set(name):
    return pd.read_csv(find_file(f"data/{name}", name), dtype=str).fillna("")


def score_ring(score, verdict, size=150):
    colour = VERDICT_COLOUR[verdict]
    r = 56
    circ = 2 * 3.14159 * r
    dash = circ * score / 100
    return f"""
<svg width="{size}" height="{size}" viewBox="0 0 150 150">
  <circle cx="75" cy="75" r="{r}" fill="none" stroke="#EDE6DA" stroke-width="12"/>
  <circle cx="75" cy="75" r="{r}" fill="none" stroke="{colour}" stroke-width="12" stroke-linecap="round"
          stroke-dasharray="{dash:.1f} {circ:.1f}" transform="rotate(-90 75 75)"/>
  <text x="75" y="60" text-anchor="middle" font-family="Montserrat" font-weight="600" font-size="12" fill="#6b5f56">Kasauti Score</text>
  <text x="75" y="92" text-anchor="middle" font-family="Montserrat" font-weight="800" font-size="34" fill="{INK}">{score}<tspan font-size="15" font-weight="600" fill="#8a7c70">/100</tspan></text>
</svg>"""


def stamp(verdict):
    return (f'<span class="k-stamp" style="background:{VERDICT_COLOUR[verdict]}"><b>{VERDICT_ICON[verdict]}</b>'
            f'{VERDICT_LABEL[verdict]}</span>')


def pill(verdict):
    return f'<span class="k-pill" style="background:{VERDICT_COLOUR[verdict]}">{VERDICT_LABEL[verdict]}</span>'


def highlight(claim, findings):
    spans = []
    for f in findings:
        p = (f.get("phrase") or "").strip()
        if len(p) < 2:
            continue
        m = re.search(re.escape(p), claim, flags=re.I)
        if m:
            spans.append((m.start(), m.end(), f["verdict"]))
    spans.sort()
    merged = []
    for s, e, v in spans:
        if merged and s < merged[-1][1]:
            ps, pe, pv = merged[-1]
            worse = v if {"Pass": 0, "Review": 1, "Block": 2}[v] > {"Pass": 0, "Review": 1, "Block": 2}[pv] else pv
            merged[-1] = (ps, max(pe, e), worse)
        else:
            merged.append((s, e, v))
    out, last = [], 0
    for s, e, v in merged:
        out.append(html.escape(claim[last:s]))
        out.append(f'<mark style="background:{SOFT[v]}; box-shadow: inset 0 -2px 0 {VERDICT_COLOUR[v]}">'
                   f'{html.escape(claim[s:e])}</mark>')
        last = e
    out.append(html.escape(claim[last:]))
    return "".join(out)


def flow_strip(verdict):
    steps = [("Claim", "📄", "#FBE3D6"), ("Test", "🔍", "#E1E4F6"), ("Evidence", "🗂️", "#E4EFE1"),
             ("Verdict", "✔️", "#FBEFD0"), ("Rewrite", "✏️", "#F8DEDC")]
    parts = []
    for i, (t, ic, bg) in enumerate(steps):
        parts.append(f'<div class="k-step"><div class="ic" style="background:{bg}">{ic}</div><div class="t">{t}</div></div>')
        if i < len(steps) - 1:
            parts.append('<div class="k-line"></div>')
    return f'<div class="k-flow">{"".join(parts)}</div>'


def render_result(r):
    e = html.escape
    # Claim + verdict header
    left, right = st.columns([3, 1.15])
    with left:
        st.markdown(f"""
<div class="k-card">
  <div class="k-eyebrow">Claim under review</div>
  <div class="k-claim">“{highlight(r.claim, r.findings)}”</div>
  <div style="margin-top:14px">{stamp(r.verdict)}</div>
  <div style="margin-top:12px; font-size:15px">{e(r.summary)}</div>
  {f'<div class="k-note">⚠️ {e(r.note)}</div>' if r.note else ''}
  <div style="margin-top:10px; font-size:11px; color:#9a8d80">Engine: {e(r.mode)} · Checked {e(r.checked_at)}</div>
</div>""", unsafe_allow_html=True)
    with right:
        st.markdown(f'<div class="k-card" style="text-align:center">{score_ring(r.score, r.verdict)}</div>',
                    unsafe_allow_html=True)

    st.markdown(flow_strip(r.verdict), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        items = ""
        for f in r.findings:
            rule = RULES.get(f["rule"], {})
            items += (f'<div class="k-find" style="border-color:{VERDICT_COLOUR[f["verdict"]]}">'
                      f'<div class="r">{e(f["rule"])} · {e(rule.get("name", ""))}{pill(f["verdict"])}</div>'
                      f'<div style="margin-top:4px">“{e(f["phrase"])}”: {e(f["issue"])}</div>'
                      f'<div class="b">Basis: {e(rule.get("basis", ""))}</div></div>')
        if not items:
            items = '<div style="color:#6b5f56">No environmental or organic claim found. Nothing to prove.</div>'
        st.markdown(f'<div class="k-card"><div class="k-eyebrow">Test · rules applied</div>{items}</div>',
                    unsafe_allow_html=True)
    with c2:
        ev = r.inputs.get("evidence") or ""
        declared = (f'<div style="margin-bottom:8px"><b>Declared:</b> {e(ev)}</div>' if ev
                    else '<div style="margin-bottom:8px"><b>Declared:</b> none</div>')
        need = "".join(f"<li>{e(m)}</li>" for m in r.missing_evidence) or "<li>Nothing further needed.</li>"
        st.markdown(f'<div class="k-card"><div class="k-eyebrow">Evidence</div>{declared}'
                    f'<div><b>Attach before publishing:</b><ul style="margin-top:4px">{need}</ul></div></div>',
                    unsafe_allow_html=True)
        st.markdown(f"""
<div class="k-card"><div class="k-eyebrow">Rewrite · suggested</div>
<div class="k-rewrite"><div class="q">✏️ “{e(r.rewrite)}”</div>
<div style="font-size:13px; margin-top:6px; color:#3d5c48">{e(r.rewrite_note)}</div></div>
<div style="font-size:11px; color:#9a8d80; margin-top:8px">Fill anything in [brackets] with your real, provable facts.</div></div>""",
                    unsafe_allow_html=True)

    st.download_button("Download claim report (.md)", to_markdown(r), file_name="kasauti_claim_report.md",
                       mime="text/markdown")


def _bool(v):
    return str(v).strip().lower() in ("yes", "y", "true", "1")


def run_many(df, use_ai, progress=None):
    rows = df.to_dict("records")

    def one(row):
        return run_check(row.get("claim", ""), row.get("channel", ""), row.get("category", ""),
                         row.get("evidence_supplied", row.get("evidence", "")), row.get("visual_note", ""),
                         _bool(row.get("is_food", "no")), use_ai=use_ai)

    results = [None] * len(rows)
    with ThreadPoolExecutor(max_workers=(2 if provider() == "gemini" else 6) if use_ai else 1) as ex:
        futs = {ex.submit(one, row): i for i, row in enumerate(rows)}
        done = 0
        for fut in futs:
            i = futs[fut]
            results[i] = fut.result()
            done += 1
            if progress:
                progress.progress(done / len(rows), text=f"Checked {done} of {len(rows)} claims")
    return rows, results


def log_history(r):
    st.session_state.setdefault("history", []).insert(0, r)


# --------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown(f"""
<div style="display:flex;align-items:center;gap:10px;margin:4px 0 18px 0">
  <img src="data:image/svg+xml;base64,{LOGO_B64}" width="40"/>
  <div><div style="font-family:Montserrat;font-weight:800;font-size:24px;line-height:1">kasauti<span style="color:{TERRACOTTA}">.</span></div>
  <div style="font-family:Montserrat;font-weight:700;font-size:9px;letter-spacing:.2em;color:{MUSTARD}">AI • CLAIM INTELLIGENCE</div></div>
</div>
<div class="k-eyebrow" style="color:#bfb3a5">Modules</div>
<div class="k-mod on"><span>🌿</span><div><div class="n">Kasauti Green</div><div class="s">Green & organic claims · live</div></div></div>
<div class="k-mod"><span>🧪</span><div><div class="n">Kasauti Pure</div><div class="s">Natural / free-from claims · next</div></div></div>
<div class="k-mod"><span>➕</span><div><div class="n">Kasauti Health</div><div class="s">Health & nutrition claims · roadmap</div></div></div>
<div class="k-mod"><span>💎</span><div><div class="n">Kasauti Gold</div><div class="s">Purity & hallmark claims · roadmap</div></div></div>
""", unsafe_allow_html=True)
    st.markdown('<div class="k-eyebrow" style="color:#bfb3a5;margin-top:18px">Engine</div>', unsafe_allow_html=True)
    has_key = ai_available()
    use_ai = st.toggle("Use AI layer", value=has_key, disabled=not has_key)
    if has_key:
        st.markdown(f'<div class="k-status">🟢 AI + rules · {html.escape(provider().title())} · {html.escape(model_name())}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="k-status">🟡 Rules only. Add GEMINI_API_KEY (free) or ANTHROPIC_API_KEY in Secrets to switch on the AI layer.</div>',
                    unsafe_allow_html=True)
    st.markdown('<div style="font-size:11px;opacity:.6;margin-top:22px">Prototype v1.0 · Team Maneki Neko · RTC 2026<br/>'
                'Decision support, not legal advice.</div>', unsafe_allow_html=True)

# --------------------------------------------------------------------------- header
h1, h2 = st.columns([3, 2])
with h1:
    st.markdown(f"""
<div class="k-brand"><img src="data:image/svg+xml;base64,{LOGO_B64}"/>
<div><div class="k-word">kasauti<span>.</span></div><div class="k-sub">AI • CLAIM INTELLIGENCE</div></div></div>""",
                unsafe_allow_html=True)
with h2:
    st.markdown('<div class="k-tag">Proof before publish.<small>Checks green & organic claims against CCPA 2024, ASCI 2024 and '
                'FSSAI rules before they go live.</small></div>', unsafe_allow_html=True)

tab_check, tab_batch, tab_bench, tab_hist, tab_rules = st.tabs(
    ["Check claim", "Batch check", "Benchmark", "History & audit trail", "Rulebook"])

# --------------------------------------------------------------------------- check claim
with tab_check:
    samples = load_samples()
    form_col, res_col = st.columns([1, 2.1], gap="large")
    with form_col:
        st.markdown('<div class="k-eyebrow">Try a sample</div>', unsafe_allow_html=True)
        opts = ["(write my own)"] + [f'{r["claim"][:70]}' for _, r in samples.iterrows()]
        pick = st.selectbox("Sample claim", opts, label_visibility="collapsed")
        s = samples.iloc[opts.index(pick) - 1] if pick != opts[0] else None
        key = f"s{opts.index(pick)}"
        with st.form("check"):
            claim = st.text_area("Claim copy", value=s["claim"] if s is not None else "", height=110, key=key + "c",
                                 placeholder="e.g. 100% eco-friendly packaging")
            cc1, cc2 = st.columns(2)
            channels = ["Instagram ad", "Pack", "Website", "E-commerce listing", "TV script", "YouTube ad",
                        "LinkedIn post", "App banner", "Hoarding", "Brochure", "Other"]
            cats = ["Personal care", "Home care", "Food and beverage", "Fashion and lifestyle",
                    "Packaging and e-commerce", "Services and realty", "Other"]
            ch_def = channels.index(s["channel"]) if s is not None and s["channel"] in channels else 0
            ca_def = cats.index(s["category"]) if s is not None and s["category"] in cats else 0
            channel = cc1.selectbox("Channel", channels, index=ch_def, key=key + "ch")
            category = cc2.selectbox("Category", cats, index=ca_def, key=key + "ca")
            is_food = st.checkbox("Food or drink product (FSSAI applies)",
                                  value=(s is not None and s["is_food"] == "yes"), key=key + "f")
            evidence = st.text_input("Evidence you have (certificate, test report, audit)",
                                     value=s["evidence_supplied"] if s is not None else "", key=key + "e",
                                     placeholder="e.g. GRS certificate, batch 2026")
            visual = st.text_input("Visual note (imagery on the creative)",
                                   value=s["visual_note"] if s is not None else "", key=key + "v",
                                   placeholder="e.g. green leaf on bottle")
            go = st.form_submit_button("Check claim", type="primary", width="stretch")
        if go:
            if not claim.strip():
                st.warning("Paste a claim to check.")
            else:
                with st.spinner("Testing the claim against the rulebook..."):
                    r = run_check(claim.strip(), channel, category, evidence, visual, is_food, use_ai=use_ai)
                st.session_state["last"] = r
                log_history(r)
    with res_col:
        r = st.session_state.get("last")
        if r is None:
            st.markdown('<div class="k-card k-empty"><div class="big">Proof before publish.</div>'
                        'Paste a claim, add any evidence you hold, and Kasauti tests it against 11 checks drawn from '
                        'CCPA, ASCI and FSSAI rules. You get a verdict, the evidence to attach and a compliant rewrite.</div>',
                        unsafe_allow_html=True)
            st.markdown(flow_strip("Pass"), unsafe_allow_html=True)
        else:
            render_result(r)

# --------------------------------------------------------------------------- batch
with tab_batch:
    st.markdown("#### Check a whole campaign at once")
    st.caption("Upload a CSV with a **claim** column. Optional columns: channel, category, evidence_supplied, "
               "visual_note, is_food (yes/no).")
    tmpl = pd.DataFrame([{"claim": "Eco-friendly dishwash liquid.", "channel": "Pack", "category": "Home care",
                          "evidence_supplied": "", "visual_note": "Green leaf on bottle", "is_food": "no"}])
    st.download_button("Download CSV template", tmpl.to_csv(index=False), "kasauti_template.csv", "text/csv")
    up = st.file_uploader("Campaign CSV", type=["csv"])
    if up is not None:
        df = pd.read_csv(up, dtype=str).fillna("")
        df.columns = [c.strip().lower() for c in df.columns]
        if "claim" not in df.columns:
            st.error("The file needs a column named 'claim'.")
        else:
            st.write(f"{len(df)} claims loaded.")
            if st.button("Run batch check", type="primary"):
                bar = st.progress(0.0)
                rows, res = run_many(df, use_ai, bar)
                for x in res:
                    log_history(x)
                out = pd.DataFrame([{"claim": x.claim, "verdict": x.label, "score": x.score,
                                     "rules": ", ".join(sorted({f['rule'] for f in x.findings})),
                                     "summary": x.summary, "rewrite": x.rewrite, "engine": x.mode} for x in res])
                m1, m2, m3 = st.columns(3)
                for col, v in zip((m1, m2, m3), ("Verified", "Needs proof", "Risky")):
                    col.metric(v, int((out["verdict"] == v).sum()))
                st.dataframe(out, width="stretch", hide_index=True)
                st.download_button("Download results CSV", out.to_csv(index=False), "kasauti_batch_results.csv", "text/csv")

# --------------------------------------------------------------------------- benchmark
with tab_bench:
    st.markdown("#### How accurate is Kasauti?")
    st.caption("Runs the labelled claim sets from our research and compares Kasauti's verdict with the expected one. "
               "The main set (60) was used to build the rules; the holdout set (20) was never used for tuning, "
               "so it is the fair test.")
    b1, b2 = st.columns(2)
    which = b1.radio("Claim set", ["Holdout set (20, unseen)", "Main test set (60)"], horizontal=False)
    mode = b2.radio("Engine", ["AI + rules", "Rules only"] if ai_available() else ["Rules only"])
    if st.button("Run benchmark", type="primary"):
        df = load_set("claims_holdout_set.csv" if which.startswith("Holdout") else "claims_test_set.csv")
        bar = st.progress(0.0)
        rows, res = run_many(df, mode == "AI + rules", bar)
        exp = df["expected_verdict"].tolist()
        got = [x.verdict for x in res]
        acc = sum(a == b for a, b in zip(exp, got))
        labs = ["Pass", "Review", "Block"]
        k1, k2, k3 = st.columns(3)
        k1.metric("Accuracy", f"{acc}/{len(exp)} ({acc / len(exp):.0%})")
        blk = [i for i, a in enumerate(exp) if a == "Block"]
        k2.metric("Risky claims caught", f"{sum(got[i] == 'Block' for i in blk)}/{len(blk)}")
        k3.metric("Risky claims let through as Verified", sum(got[i] == "Pass" for i in blk))
        cm = pd.DataFrame([[sum(1 for a, b in zip(exp, got) if a == x and b == y) for y in labs] for x in labs],
                          index=[f"Expected {VERDICT_LABEL[x]}" for x in labs],
                          columns=[f"Kasauti {VERDICT_LABEL[y]}" for y in labs])
        st.markdown("**Confusion matrix**")
        st.dataframe(cm, width="stretch")
        detail = pd.DataFrame({"id": df["id"], "claim": df["claim"], "expected": [VERDICT_LABEL[x] for x in exp],
                               "kasauti": [VERDICT_LABEL[x] for x in got], "match": ["✓" if a == b else "✗" for a, b in zip(exp, got)],
                               "engine": [x.mode for x in res], "why": [x.summary for x in res]})
        st.dataframe(detail, width="stretch", hide_index=True)
        st.download_button("Download benchmark CSV", detail.to_csv(index=False), "kasauti_benchmark.csv", "text/csv")

# --------------------------------------------------------------------------- history
with tab_hist:
    hist = st.session_state.get("history", [])
    st.markdown("#### Audit trail for this session")
    st.caption("Every check is logged with its verdict and evidence, which supports the due-diligence defence for "
               "advertisers and endorsers under Section 21(5) of the Consumer Protection Act, 2019.")
    if not hist:
        st.info("No checks yet.")
    else:
        h = pd.DataFrame([{"checked_at": x.checked_at, "claim": x.claim, "verdict": x.label, "score": x.score,
                           "evidence_declared": x.inputs.get("evidence", ""), "rewrite": x.rewrite, "engine": x.mode}
                          for x in hist])
        st.dataframe(h, width="stretch", hide_index=True)
        st.download_button("Download audit log (CSV)", h.to_csv(index=False), "kasauti_audit_log.csv", "text/csv")

# --------------------------------------------------------------------------- rulebook
with tab_rules:
    st.markdown("#### The 11 checks behind Kasauti Green")
    st.caption("From the team's desk research on CCPA Greenwashing Guidelines 2024, ASCI Green Claims Guidelines 2024 "
               "and FSSAI Organic Food Regulations 2017.")
    st.dataframe(pd.DataFrame([{"Check": k, "What it looks for": v["name"], "Rule basis": v["basis"],
                                "Default without evidence": VERDICT_LABEL[v["default"]], "How to fix": v["fix"]}
                               for k, v in RULES.items()]), width="stretch", hide_index=True)
    st.markdown("**How the two layers work together**")
    st.markdown("1. **Rule engine** scans for known risky phrases (fast, explainable, works offline).  \n"
                "2. **AI layer (Claude or Gemini)** reads the claim like a compliance reviewer, catches synonyms and context, "
                "and writes a compliant rewrite.  \n"
                "3. **Safety net:** if the rules say Risky and the AI says Verified, the claim is held at Needs proof "
                "for a human.")

st.markdown('<div class="k-foot">Kasauti AI · Proof before publish. · Decision support, not legal advice.</div>',
            unsafe_allow_html=True)
