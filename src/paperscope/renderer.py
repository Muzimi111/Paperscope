"""将 ResearchReport 与 Evidence 列表渲染为可分享的 Markdown 文档"""
from paperscope.models import Evidence, ResearchReport


def render_report_to_markdown(report: ResearchReport, evidences: list[Evidence]) -> str:
    ev_map = {ev.id: ev for ev in evidences}
    lines: list[str] = [
        f"# {report.title}",
        "",
        f"> **核心摘要 (TL;DR)**：{report.tldr}",
        "",
    ]

    for sec in report.sections:
        lines.append(f"## {sec.heading}")
        lines.append("")
        for claim in sec.claims:
            # 把 [ARX-xxx] 转换成可点击的 Markdown 链接提示
            cite_links = []
            for cid in claim.cited_evidence_ids:
                if cid in ev_map:
                    cite_links.append(f"[{cid}]({ev_map[cid].url})")
                else:
                    cite_links.append(f"[{cid}]")
            cite_suffix = f" （来源：{' | '.join(cite_links)}）" if cite_links else ""
            lines.append(f"- {claim.text}{cite_suffix}")
        lines.append("")

    if report.open_questions:
        lines.append("## 尚未证实 / 建议人工核验的问题 (Open Questions)")
        lines.append("")
        for oq in report.open_questions:
            lines.append(f"- ❓ {oq}")
        lines.append("")

    # 末尾附上完整的证据溯源表
    lines.append("## 底层证据溯源表 (Evidence Appendix)")
    lines.append("")
    lines.append("| 编号 | 数据源 | 可信度 | 标题与原文链接 | 原文逐字摘录 (Snippet) |")
    lines.append("| :--- | :--- | :---: | :--- | :--- |")
    for ev in evidences:
        safe_snippet = ev.snippet.replace("\n", " ").replace("|", "\\|")[:140] + "..."
        safe_title = ev.title.replace("|", "\\|")
        lines.append(
            f"| `{ev.id}` | {ev.source_type.upper()} | {ev.reliability} | [{safe_title}]({ev.url}) | {safe_snippet} |"
        )

    return "\n".join(lines)