"""Email bodies: current summary on top, full report below."""


def compose(
    summary_lines: list[str], sections: list[tuple[str, list[str]]]
) -> str:
    """Build the plain-text body: CURRENT SUMMARY, then FULL REPORT sections."""
    lines = ["CURRENT SUMMARY", "===============", *summary_lines, "", "FULL REPORT", "==========="]
    for title, rows in sections:
        lines.append(f"--- {title} ---")
        lines.extend(rows or ["none"])
        lines.append("")
    return "\n".join(lines)
