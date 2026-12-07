"""Kasauti Green rulebook: the 11 checks (R1-R11) from the team's desk research.

Each check maps Indian rules (CCPA Greenwashing Guidelines 2024, ASCI Green Claims
Guidelines 2024, FSSAI Organic Food Regulations 2017) to a default verdict.
"""

# Internal verdict codes and the brand labels shown to users.
VERDICT_LABEL = {"Pass": "Verified", "Review": "Needs proof", "Block": "Risky"}
VERDICT_COLOUR = {"Pass": "#2E7D4F", "Review": "#F39C28", "Block": "#C03935"}
VERDICT_ICON = {"Pass": "✓", "Review": "!", "Block": "✕"}
SEVERITY = {"Pass": 0, "Review": 1, "Block": 2}

# Score bands for the Kasauti Score (0-100). Higher = safer to publish.
SCORE_BAND = {"Pass": (80, 100), "Review": (50, 79), "Block": (0, 49)}

RULES = {
    "R1": {
        "name": "Generic or absolute eco term",
        "basis": "CCPA Greenwashing Guidelines 2024, cl. 5(a); ASCI Green Claims rule 1",
        "default": "Block",
        "fix": "Replace the generic word with the specific, measurable benefit and the part of the product it covers, and keep the proof on file.",
    },
    "R2": {
        "name": "Specific technical claim",
        "basis": "CCPA 2024, cl. 6(5); ASCI rule 10",
        "default": "Block",
        "fix": "State the scope (which part), the standard or test (e.g. IS 17088, OECD 301B) and who tested or certified it.",
    },
    "R3": {
        "name": "Carbon or climate claim",
        "basis": "CCPA 2024, cl. 6(5) and 7; ASCI rules 8 and 9",
        "default": "Block",
        "fix": "Say what was measured (scope 1/2/3, product or company), how much was reduced versus offset, and name the verifier.",
    },
    "R4": {
        "name": "Future or aspirational claim",
        "basis": "CCPA 2024, cl. 7; ASCI rule 8",
        "default": "Review",
        "fix": "Link the target to a published plan with interim milestones and an independent progress check.",
    },
    "R5": {
        "name": "Comparative claim",
        "basis": "CCPA 2024, cl. 6(4); ASCI rule 2",
        "default": "Review",
        "fix": "Name what is compared (water, plastic, energy), against what baseline, by how much, and keep the verification.",
    },
    "R6": {
        "name": "\"Organic\" claim",
        "basis": "FSSAI Organic Food Regulations 2017, reg. 3-5; CCPA 2024, cl. 8",
        "default": "Block",
        "fix": "On food, show NPOP (India Organic) or PGS-India certification and the Jaivik Bharat logo. On non-food, name the certifier (e.g. GOTS, OCS) and licence number.",
    },
    "R7": {
        "name": "\"Natural\", \"pure\" or \"free-of\" claim",
        "basis": "CCPA 2024, cl. 5(a) and Annexure (\"chemical-free\"); ASCI rule 5",
        "default": "Review",
        "fix": "Drop \"chemical-free\" (nothing is). Name the specific substance left out and confirm with a test report.",
    },
    "R8": {
        "name": "Scope or benefit not stated",
        "basis": "CCPA 2024, cl. 6(3); ASCI rule 4",
        "default": "Review",
        "fix": "Say which part (product, pack, process) and quantify the benefit.",
    },
    "R9": {
        "name": "Certification or seal without a named body",
        "basis": "CCPA 2024, cl. 5(c); ASCI rule 6",
        "default": "Review",
        "fix": "Name the certifying body and give the certificate or licence number.",
    },
    "R10": {
        "name": "Green imagery tied to a claim",
        "basis": "CCPA 2024, cl. 2(1)(f)(ii); ASCI rule 7",
        "default": "Review",
        "fix": "Remove nature imagery (leaves, globes, oceans, recycling loops) unless the claim it suggests is proven.",
    },
    "R11": {
        "name": "Disclaimer or QR used to rescue an absolute claim",
        "basis": "ASCI rule 1; CCPA 2024, cl. 6(6)",
        "default": "Block",
        "fix": "Put the qualifier in the main claim itself. A QR code can add detail, but cannot fix an absolute headline.",
    },
}


def rulebook_text() -> str:
    """Plain-text rulebook used inside the AI prompt."""
    lines = []
    for rid, r in RULES.items():
        lines.append(f"{rid} {r['name']} | basis: {r['basis']} | default if no evidence: {r['default']} | fix: {r['fix']}")
    return "\n".join(lines)
