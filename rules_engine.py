"""Layer 1: fast keyword-and-pattern checks (R1-R11).

Ported from the team's pilot checker (v0.1, 4 Dec 2026), which scored 58/60 on the
main test set. It is precise on known phrasings but misses synonyms
("earth-friendly", "reef-safe", "zero-emission"), which is why Layer 2 (Claude) exists.
"""
import re
from dataclasses import dataclass, field

try:
    from .rulebook import RULES, SEVERITY
except ImportError:  # files uploaded flat (no kasauti/ folder)
    from rulebook import RULES, SEVERITY

R1 = [r"eco[- ]?friendly", r"\bgreen(er)?\b", r"sustainabl[ey]", r"planet[- ]friendly", r"good for the planet",
      r"minimal impact", r"kind to (nature|the planet)", r"\bconscious\b", r"eco[- ]conscious", r"cruelty[- ]free",
      r"safe for the environment", r"environment(ally)? (safe|friendly)", r"doesn'?t cost the earth", r"\bclean\b(?! dishes)"]
R2 = [r"biodegrad\w*", r"compostable", r"recyclable", r"\brecycled\b", r"plastic[- ]free", r"non[- ]toxic", r"\bdegradable",
      r"refillable", r"renewable"]
R3 = [r"carbon[- ]neutral", r"carbon[- ]free", r"net[- ]zero", r"climate[- ]positive", r"plastic[- ](positive|neutral)",
      r"carbon[- ]negative", r"\boffset\w*"]
R4 = [r"by 20\d\d", r"\bwe'?ll be\b", r"\bwill be\b", r"\baim to\b", r"committed to", r"on our way to"]
R5_VAGUE = [r"\bgreener than\b", r"more sustainable than", r"better for the planet than", r"eco[- ]friendlier"]
R5_MEASURED = [r"\d+\s?% (less|fewer|lower|more)"]
R6 = [r"\borganic(ally)?\b"]
R7_BLOCK = [r"chemical[- ]free", r"free from all chemicals", r"toxin[- ]free"]
R7_REVIEW = [r"100% natural", r"\bpure\b", r"\ball[- ]natural\b"]
R8 = [r"save[sd]? trees", r"saves? the planet", r"plants? a tree"]
R9 = [r"\bcertified\b", r"\bapproved\b", r"eco[- ]label"]
R11 = [r"\*", r"scan (the )?qr", r"t&c"]
NAMED_BODIES = (r"\b(npop|pgs[- ]india|jaivik|india organic|gots|fsc|grs|oecd|is \d+|iso \d+|cipet|igbc|"
                r"rainforest alliance|accredited lab|third[- ]party|independent auditor|auditor)")
FOOD_ORGANIC_BODIES = r"\b(npop|pgs[- ]india|jaivik|india organic)"
EVIDENCE_WORDS = r"(certificate|certified by|report|audit|verified|verification|licence|meter data|test|roadmap)"
SCOPE_WORDS = r"(;|\bonly\b|\bnot\b|outer|inner|bottle|fabric|box|pouch|cap|where )"
IMAGERY = r"(leaf|leaves|globe|earth|ocean|forest|recycling)"


@dataclass
class Finding:
    rule: str
    verdict: str
    phrase: str
    issue: str
    evidence_needed: str = ""


@dataclass
class RulesResult:
    verdict: str
    findings: list = field(default_factory=list)

    @property
    def rules(self):
        return sorted({f.rule for f in self.findings}, key=lambda r: int(r[1:]))


def _first(pats, text):
    for p in pats:
        m = re.search(p, text)
        if m:
            return m.group(0)
    return None


def check_rules(claim: str, evidence: str = "", visual_note: str = "", is_food: bool = False) -> RulesResult:
    c = (claim or "").lower()
    ev = (evidence or "").lower()
    vis = (visual_note or "").lower()
    has_ev = bool(re.search(EVIDENCE_WORDS, ev)) or bool(re.search(NAMED_BODIES, c))
    named = bool(re.search(NAMED_BODIES, c + " " + ev))
    scoped = bool(re.search(SCOPE_WORDS, c))
    out = []

    def add(rule, verdict, phrase, issue):
        out.append(Finding(rule, verdict, phrase, issue, RULES[rule]["fix"] if verdict != "Pass" else ""))

    if (p := _first(R1, c)):
        add("R1", "Pass" if (has_ev and named) else "Block", p,
            "Generic eco term" + ("; backed by a named body" if has_ev and named else " with no qualifier or proof"))
    if (p := _first(R2, c)):
        v = "Pass" if has_ev else ("Review" if scoped else "Block")
        add("R2", v, p, {"Pass": "Technical claim with evidence", "Review": "Technical claim is scoped but no evidence attached",
                          "Block": "Technical claim with no scope or scientific evidence"}[v])
    if (p := _first(R3, c)):
        add("R3", "Pass" if has_ev else "Block", p, "Carbon or climate claim" + ("" if has_ev else " without verified evidence"))
    if (p := _first(R4, c)):
        add("R4", "Pass" if has_ev else "Review", p, "Future target" + (" with a published plan" if has_ev else " with no published plan"))
    if (p := _first(R5_VAGUE, c)):
        add("R5", "Block", p, "Vague comparison: what is compared is not stated")
    elif (p := _first(R5_MEASURED, c)):
        add("R5", "Pass" if has_ev else "Review", p, "Measured comparison" + (" with verification" if has_ev else " but no evidence attached"))
    if (p := _first(R6, c)):
        ok = bool(re.search(FOOD_ORGANIC_BODIES, c + " " + ev)) if is_food else (named and has_ev)
        add("R6", "Pass" if ok else "Block", p,
            ("Organic food claim" if is_food else "Organic claim") + (" with valid certification" if ok else " with no recognised certification"))
    if (p := _first(R7_BLOCK, c)):
        add("R7", "Block", p, "\"Chemical-free\" style claims are misleading per the CCPA Annexure")
    elif (p := _first(R7_REVIEW, c)):
        add("R7", "Pass" if has_ev else "Review", p, "\"Natural\" or \"pure\" claim" + ("" if has_ev else " needs a qualifier and proof"))
    if (p := _first(R8, c)):
        add("R8", "Pass" if has_ev else "Review", p, "Environmental benefit is not quantified")
    if (p := _first(R9, c)) and not named:
        add("R9", "Review", p, "Certification claimed but no certifying body named")
    env_claim = any(f.rule in ("R1", "R2", "R3") for f in out)
    if vis and (m := re.search(IMAGERY, vis)) and out:
        add("R10", "Review", m.group(0), "Nature imagery reinforces an environmental claim")
    if env_claim and (p := _first(R11, c)) and not has_ev:
        add("R11", "Block", p, "Asterisk, T&C or QR used to qualify an absolute claim")

    if not out:
        return RulesResult("Pass", [])
    worst = max(out, key=lambda f: SEVERITY[f.verdict]).verdict
    return RulesResult(worst, out)
