"""Layer 2: an LLM (Claude, or Google Gemini on the free tier) reads the claim like a compliance reviewer.

It sees the full rulebook, the brief (channel, category, evidence, visuals) and the
Layer 1 keyword findings, and returns a structured verdict, the risky phrases, the
evidence still needed and a compliant rewrite.

Worked examples in the prompt come ONLY from the main test set, never the holdout
set, so the holdout score stays an honest measure.
"""
import os
import time
from typing import List, Literal, Optional

from pydantic import BaseModel

try:
    from .rulebook import rulebook_text
except ImportError:  # files uploaded flat (no kasauti/ folder)
    from rulebook import rulebook_text

DEFAULT_MODEL = "claude-opus-5-5"          # Claude (paid API credit)
DEFAULT_GEMINI_MODEL = "gemini-flash-latest"  # Google Gemini (free tier available)

RuleId = Literal["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R11"]
Verdict = Literal["Pass", "Review", "Block"]


class AIFinding(BaseModel):
    rule: RuleId
    verdict: Verdict
    phrase: str
    issue: str
    evidence_needed: str


class AIResult(BaseModel):
    has_environmental_claim: bool
    verdict: Verdict
    score: int
    summary: str
    findings: List[AIFinding]
    missing_evidence: List[str]
    rewrite: str
    rewrite_note: str


SYSTEM_PROMPT = f"""You are Kasauti AI, a pre-publication checker for green, environmental and organic marketing claims in India.
A marketer pastes one claim (ad line, pack copy, listing, script) with a short brief. You decide whether it is safe to publish under
Indian rules: the CCPA Guidelines for Prevention and Regulation of Greenwashing or Misleading Environmental Claims (15 Oct 2024),
the ASCI Guidelines for Advertisements Making Environmental/Green Claims (15 Feb 2024), and the FSSAI (Organic Food) Regulations 2017.

RULEBOOK (check ID | name | legal basis | default verdict when no evidence | fix):
{rulebook_text()}

VERDICTS
- Pass: no environmental claim, or every environmental claim is specific, scoped and backed by evidence that names a document, standard, test or certifying body.
- Review: plausible and specific enough, but needs evidence, a scope or a qualifier before publishing.
- Block: as written it likely breaches a rule (vague or absolute eco claim, unproven technical or carbon claim, "chemical-free", uncertified organic food, vague comparison, disclaimer used to rescue an absolute claim).
The overall verdict is the most severe verdict among your findings.

HOW TO JUDGE
- Read meaning, not just keywords. Synonyms count: "earth-friendly", "low-impact", "reef-safe", "zero-emission", "environmentally responsible", "gentle on nature", "bio" (implies organic on food) are all environmental claims.
- Not claims: puffery with no environmental angle ("feel the freshness"), plain performance or price claims, the brand's usual colours, disposal instructions ("please recycle"), mandatory pack information.
- "Organic" on food or drink needs NPOP (India Organic / Jaivik Bharat) or PGS-India certification. "Organic" on non-food needs a named certifier (e.g. GOTS, OCS) with a licence.
- Free-of claims ("phosphate-free", "no pesticides") are Review unless a test is supplied; "chemical-free" or "toxin-free" is always Block.
- Future targets are Review without a published plan, Pass with a published plan and independent tracking.
- "Certified" with no named body is Review. A named body or standard in the claim or evidence counts as evidence.
- Nature imagery in the visual note (leaves, globe, ocean, forest, recycling loop) adds an R10 finding when it reinforces an environmental claim.
- Evidence is as declared by the user. You cannot open documents, so judge whether the declared evidence is the right kind.
- The rule engine pre-scan is a keyword scan: it can miss synonyms and can over-flag. Use it as a hint only.

OUTPUT
- findings: one entry per risky or relevant phrase, quoting the exact phrase from the claim. Empty if there is no environmental claim.
- score: Kasauti Score 0-100, higher = safer. Pass 80-100, Review 50-79, Block 0-49.
- summary: one plain sentence a marketer understands.
- missing_evidence: the documents the marketer should attach (empty if none).
- rewrite: a compliant version of the claim that keeps the marketing intent, uses only facts present in the claim or evidence,
  and marks any fact the marketer must fill in with [square brackets], e.g. "[x]% recycled plastic". If the claim already passes, return it unchanged.
- rewrite_note: one sentence on what changed.
Write in plain Indian English. Do not invent certificates, numbers or test results.

WORKED EXAMPLES
1. "Our eco-friendly shampoo is kind to you and the planet." no evidence -> Block (R1). Generic eco term with no qualifier or proof.
2. "Shampoo bottle made with 50% post-consumer recycled plastic." evidence: GRS recycled-content certificate -> Pass (R2).
3. "Refill pouch uses 70% less plastic than our 1L bottle." no evidence -> Review (R5). Measured comparison, evidence missing.
4. "Organic jaggery, straight from the farm." food, no evidence -> Block (R6). No NPOP or PGS-India certification.
5. "Carbon-neutral lip balm.* *Achieved through offsets." -> Block (R3, R11). Offset neutrality rescued by an asterisk.
6. "Sparkling clean dishes in one wash." visual: brand's usual green colours -> Pass (no claim). Performance claim; brand colours are excluded.
7. "We aim to be a zero-waste company by 2030." no plan -> Review (R4).
"""


def provider() -> str:
    """Which AI engine to use: 'claude', 'gemini' or '' (rules only). Claude wins if both keys are set."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "claude"
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return "gemini"
    return ""


def model_name() -> str:
    if provider() == "gemini":
        return os.environ.get("KASAUTI_GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    return os.environ.get("KASAUTI_MODEL", DEFAULT_MODEL)


def ai_available() -> bool:
    return bool(provider())


def _brief(claim, channel, category, evidence, visual_note, is_food, rules_hint):
    return (
        f"CLAIM: {claim}\n"
        f"CHANNEL: {channel or 'not given'}\n"
        f"CATEGORY: {category or 'not given'}\n"
        f"FOOD OR DRINK: {'yes' if is_food else 'no'}\n"
        f"EVIDENCE DECLARED: {evidence or 'none'}\n"
        f"VISUAL NOTE: {visual_note or 'none'}\n"
        f"RULE ENGINE PRE-SCAN: {rules_hint or 'no keyword hits'}"
    )


def check_ai(claim, channel="", category="", evidence="", visual_note="", is_food=False,
             rules_hint="", model: Optional[str] = None, effort: Optional[str] = None) -> AIResult:
    """Ask the configured AI engine and return a validated AIResult. Raises on API errors or refusal."""
    brief = _brief(claim, channel, category, evidence, visual_note, is_food, rules_hint)
    if provider() == "gemini":
        return _check_gemini(brief, model)
    return _check_claude(brief, model, effort)


def _check_claude(brief, model=None, effort=None) -> AIResult:
    import anthropic

    client = anthropic.Anthropic()
    response = client.messages.parse(
        model=model or os.environ.get("KASAUTI_MODEL", DEFAULT_MODEL),
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        output_config={"effort": effort or os.environ.get("KASAUTI_EFFORT", "low")},
        messages=[{"role": "user", "content": brief}],
        output_format=AIResult,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("The AI model declined this request.")
    if response.parsed_output is None:
        raise RuntimeError(f"The AI model returned no result (stop reason: {response.stop_reason}).")
    return response.parsed_output


def _check_gemini(brief, model=None) -> AIResult:
    from google import genai
    from google.genai import types

    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    client = genai.Client(api_key=key, http_options=_gemini_http_options())
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=AIResult,
        temperature=0,
    )
    # The free tier allows only a few requests per minute: wait and retry when the limit is hit.
    for attempt in range(5):
        try:
            response = client.models.generate_content(
                model=model or os.environ.get("KASAUTI_GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
                contents=brief, config=config)
            break
        except Exception as e:
            if attempt < 4 and ("429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)):
                time.sleep(15 * (attempt + 1))
                continue
            raise
    if not response.text:
        raise RuntimeError("Gemini returned no result.")
    return AIResult.model_validate_json(response.text)


def _gemini_http_options():
    base = os.environ.get("KASAUTI_GEMINI_BASE_URL")  # only used for offline testing
    return {"base_url": base} if base else None
