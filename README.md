# Kasauti AI · Proof before publish.

**Kasauti Green** is an AI guardrail that checks green, environmental and organic marketing claims
against Indian rules **before** they are published:

- CCPA Guidelines for Prevention and Regulation of Greenwashing or Misleading Environmental Claims, 2024
- ASCI Guidelines for Advertisements Making Environmental/Green Claims, 2024
- FSSAI (Organic Food) Regulations, 2017

Built by Team Maneki Neko (Anvesha Sanjai Singh, Tanay Bhardwaj, Mihir Dhanavade) for RTC 2026.

## What it does

Claim → Test → Evidence → Verdict → Rewrite

1. **Claim**: paste ad copy, pack text or a listing, with channel, category, any evidence and a note on the visuals.
2. **Test**: 11 checks (R1-R11) drawn from the rules above.
3. **Evidence**: shows what proof is declared and what must be attached.
4. **Verdict**: Verified / Needs proof / Risky, plus a Kasauti Score out of 100.
5. **Rewrite**: a compliant version that keeps the marketing intent.

Other screens: **Batch check** (a whole campaign as CSV), **Benchmark** (accuracy on our labelled claim sets),
**History & audit trail** (downloadable log), **Rulebook**.

## How the AI works

| Layer | What | Why |
|---|---|---|
| 1. Rule engine (`kasauti/rules_engine.py`) | Keyword and pattern checks for R1-R11 | Fast, explainable, works offline |
| 2. AI layer (`kasauti/ai_engine.py`): Google Gemini (free tier) or Claude | Reads the claim like a compliance reviewer, returns a structured verdict, risky phrases, evidence list and rewrite | Catches synonyms and context the rules miss |
| Safety net (`kasauti/engine.py`) | If rules say Risky but AI says Verified, the claim is held at Needs proof | A human sees every disagreement |

Set `GEMINI_API_KEY` (free) or `ANTHROPIC_API_KEY` in Secrets. Without a key the app runs in **rules-only mode**, so a demo never breaks.

Rule engine alone (measured): 58/60 on the main test set, but only 7/20 on the unseen holdout set
(it let 8 of 12 risky claims through). Run the Benchmark tab with the AI layer on to get the hybrid score.

## Run on your laptop

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then paste your API key in it
streamlit run app.py
```

Score from the command line: `python evaluate.py` (or `python evaluate.py --rules-only`).

## Files

```
app.py                     Streamlit app (UI)
kasauti/rulebook.py        R1-R11: names, legal basis, defaults, fixes
kasauti/rules_engine.py    Layer 1 rule engine
kasauti/ai_engine.py       Layer 2 Claude prompt and structured output
kasauti/engine.py          Hybrid decision policy and Kasauti Score
kasauti/report.py          Downloadable claim report
evaluate.py                Accuracy on the labelled sets
data/                      Labelled claim sets (60 main + 20 holdout)
assets/logo.svg            Kasauti mark
.streamlit/config.toml     Brand theme
```

Deployment: see [DEPLOY.md](DEPLOY.md).

Kasauti AI is decision support, not legal advice.
