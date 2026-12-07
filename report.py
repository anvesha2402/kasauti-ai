"""Audit-trail report for a single check (downloadable Markdown)."""
try:
    from .rulebook import RULES, VERDICT_LABEL
except ImportError:  # files uploaded flat (no kasauti/ folder)
    from rulebook import RULES, VERDICT_LABEL


def to_markdown(r) -> str:
    i = r.inputs
    lines = [
        "# Kasauti AI claim report",
        "",
        f"Checked: {r.checked_at}  |  Mode: {r.mode}  |  Module: Kasauti Green",
        "",
        "## Claim",
        f"> {r.claim}",
        "",
        f"- Channel: {i.get('channel') or '-'}",
        f"- Category: {i.get('category') or '-'}",
        f"- Food or drink: {'yes' if i.get('is_food') else 'no'}",
        f"- Evidence declared: {i.get('evidence') or 'none'}",
        f"- Visual note: {i.get('visual_note') or 'none'}",
        "",
        "## Verdict",
        f"**{VERDICT_LABEL[r.verdict]}**, Kasauti Score {r.score}/100",
        "",
        r.summary,
    ]
    if r.note:
        lines += ["", f"_Note: {r.note}_"]
    lines += ["", "## Tests applied"]
    if r.findings:
        for f in r.findings:
            rule = RULES.get(f["rule"], {})
            lines.append(f"- **{f['rule']} {rule.get('name', '')}** ({VERDICT_LABEL[f['verdict']]}) on \"{f['phrase']}\": "
                         f"{f['issue']}. Basis: {rule.get('basis', '-')}.")
    else:
        lines.append("- No environmental or organic claim found.")
    lines += ["", "## Evidence to attach"]
    lines += [f"- {m}" for m in r.missing_evidence] or ["- None"]
    lines += ["", "## Suggested rewrite", f"> {r.rewrite}", "", r.rewrite_note, "",
              "---", "Kasauti AI is a decision-support tool, not legal advice. Keep the evidence on file before publishing."]
    return "\n".join(lines)
