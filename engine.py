"""Hybrid engine: rules (Layer 1) + AI (Layer 2: Claude or Gemini) -> one Kasauti result.

Decision policy
- AI available: Claude's verdict is final, because it reads meaning and catches synonyms.
- Safety net: if the rules say Block but Claude says Pass, the claim goes to Needs proof
  (Review) for a human to look at. A disagreement is never published silently.
- AI unavailable (no API key, network error): rules-only result, clearly labelled.
"""
import datetime as dt
import re
from dataclasses import dataclass, field
from typing import List, Optional

try:
    from .ai_engine import ai_available, check_ai, provider
except ImportError:  # files uploaded flat (no kasauti/ folder)
    from ai_engine import ai_available, check_ai, provider
try:
    from .rulebook import RULES, SCORE_BAND, SEVERITY, VERDICT_LABEL
except ImportError:  # files uploaded flat (no kasauti/ folder)
    from rulebook import RULES, SCORE_BAND, SEVERITY, VERDICT_LABEL
try:
    from .rules_engine import check_rules
except ImportError:  # files uploaded flat (no kasauti/ folder)
    from rules_engine import check_rules


@dataclass
class KasautiResult:
    claim: str
    verdict: str                 # Pass / Review / Block
    score: int
    summary: str
    findings: List[dict]
    missing_evidence: List[str]
    rewrite: str
    rewrite_note: str
    mode: str                    # "AI + rules" or "Rules only"
    rules_verdict: str
    ai_verdict: Optional[str] = None
    note: str = ""
    inputs: dict = field(default_factory=dict)
    checked_at: str = ""

    @property
    def label(self):
        return VERDICT_LABEL[self.verdict]


def _clamp(score, verdict):
    lo, hi = SCORE_BAND[verdict]
    try:
        s = int(score)
    except (TypeError, ValueError):
        s = (lo + hi) // 2
    return max(lo, min(hi, s))


def _rules_score(rr):
    if not rr.findings:
        return 95
    lo, hi = SCORE_BAND[rr.verdict]
    penalty = 6 * (len(rr.findings) - 1)
    return max(lo, {"Pass": 88, "Review": 68, "Block": 30}[rr.verdict] - penalty)


REPLACE = {  # rule -> replacement for the risky phrase (rules-only rewrite)
    "R1": "[specific, provable benefit, e.g. [x]% recycled-plastic bottle]",
    "R3": "[verified emissions fact, e.g. [x]% lower emissions than [year], verified by [body]]",
    "R6_food": "India Organic (NPOP) certified [certificate no.]",
    "R6": "[certifier, e.g. GOTS]-certified organic [licence no.]",
    "R7": "free from [named substance] (tested by [accredited lab])",
}
APPEND = {  # rule -> qualifier added to the claim
    "R2": " ([which part], to [standard] by [named lab or certifier])",
    "R4": " (plan with yearly targets published at [link], tracked by [independent body])",
    "R5": " (basis: [baseline], verified by [named body])",
    "R8": " ([quantified benefit, e.g. [x] kg paper saved per year])",
    "R9": " (by [certifying body], certificate [no.])",
}


def _template_rewrite(claim, findings, is_food=False):
    """Rules-only fallback: swap each risky phrase for a fill-in-the-blanks qualifier."""
    risky = [f for f in findings if f["verdict"] != "Pass"]
    if not risky:
        return claim, "No change needed."
    text = claim
    if any(f["rule"] == "R11" for f in risky):
        text = re.split(r"\*|scan (?:the )?qr|t&c", text, maxsplit=1, flags=re.I)[0].strip()
    if any(f["rule"] == "R5" and "vague" in f["issue"].lower() for f in risky):
        text = re.sub(r"(greener|more sustainable|better for the planet|eco[- ]?friendlier) than", 
                      "uses [x]% less [water / plastic / energy] than", text, count=1, flags=re.I)
    suffix = ""
    for f in risky:
        rule, phrase = f["rule"], f["phrase"]
        key = "R6_food" if rule == "R6" and is_food else rule
        if key in REPLACE and phrase and phrase != "*":
            text = re.sub(re.escape(phrase), REPLACE[key], text, count=1, flags=re.I)
        elif rule in APPEND and APPEND[rule] not in suffix:
            suffix += APPEND[rule]
    text = text.rstrip(". ") + suffix + "."
    text = text[:1].upper() + text[1:]
    note = ("Template rewrite from the rule engine: replace every [bracket] with a fact you can prove. "
            "Switch on the AI layer for a natural-sounding rewrite.")
    return text, note


def run_check(claim, channel="", category="", evidence="", visual_note="", is_food=False,
              use_ai=True, model=None, effort=None) -> KasautiResult:
    inputs = dict(claim=claim, channel=channel, category=category, evidence=evidence,
                  visual_note=visual_note, is_food=is_food)
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    rr = check_rules(claim, evidence, visual_note, is_food)
    rule_findings = [dict(rule=f.rule, verdict=f.verdict, phrase=f.phrase, issue=f.issue,
                          evidence_needed=f.evidence_needed) for f in rr.findings]
    hint = "; ".join(f"{f['rule']} {f['verdict']} on '{f['phrase']}'" for f in rule_findings)

    ai_error = ""
    if use_ai and ai_available():
        try:
            ai = check_ai(claim, channel, category, evidence, visual_note, is_food, hint, model=model, effort=effort)
            verdict, note = ai.verdict, ""
            if rr.verdict == "Block" and ai.verdict == "Pass":
                verdict = "Review"
                note = ("The AI and the rule engine disagree on this claim, so it is held at Needs proof "
                        "for a human reviewer.")
            findings = [f.model_dump() for f in ai.findings]
            if not findings and rule_findings and verdict != "Pass":
                findings = rule_findings
            return KasautiResult(
                claim=claim, verdict=verdict, score=_clamp(ai.score, verdict), summary=ai.summary,
                findings=findings, missing_evidence=ai.missing_evidence, rewrite=ai.rewrite,
                rewrite_note=ai.rewrite_note, mode=f"AI ({provider().title()}) + rules", rules_verdict=rr.verdict,
                ai_verdict=ai.verdict, note=note, inputs=inputs, checked_at=now)
        except Exception as e:  # network, auth, refusal: fall back to rules
            ai_error = f"AI layer unavailable ({type(e).__name__}); showing the rule-engine result."

    if rr.findings:
        worst = [f for f in rule_findings if SEVERITY[f["verdict"]] == SEVERITY[rr.verdict]]
        summary = worst[0]["issue"] + "."
    else:
        summary = "No environmental or organic claim detected by the rule engine."
    rewrite, rnote = _template_rewrite(claim, rule_findings, is_food)
    missing = list(dict.fromkeys(f["evidence_needed"] for f in rule_findings if f["verdict"] != "Pass" and f["evidence_needed"]))
    return KasautiResult(
        claim=claim, verdict=rr.verdict, score=_rules_score(rr), summary=summary, findings=rule_findings,
        missing_evidence=missing, rewrite=rewrite, rewrite_note=rnote, mode="Rules only",
        rules_verdict=rr.verdict, note=ai_error, inputs=inputs, checked_at=now)
