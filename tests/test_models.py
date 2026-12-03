import pytest
from pydantic import ValidationError
from paperscope.models import CitationVerdict, Evidence, ResearchReport, ReportSection, Claim


def test_evidence_valid_creation():
    ev = Evidence(
        id="E1",
        source_type="arxiv",
        title="GraphRAG Survey",
        url="https://arxiv.org/abs/2404.16130",
        snippet="GraphRAG builds a hierarchical knowledge graph to improve global sensemaking.",
        reliability=0.95,
        metadata={"authors": "Edge et al."},
    )
    assert ev.id == "E1"
    assert ev.reliability == 0.95


def test_evidence_rejects_invalid_url_and_short_snippet():
    with pytest.raises(ValidationError) as exc_info:
        Evidence(
            id="E2",
            source_type="github",
            title="Qdrant",
            url="github.com/qdrant/qdrant",  # 缺少 https://
            snippet="too short",             # 少于 10 字
            reliability=1.2,                 # 超出 1.0
        )
    assert exc_info.value.error_count() == 3


def test_research_report_serialization():
    report = ResearchReport(
        title="2026 向量数据库选型报告",
        tldr="中小团队优先推荐 Qdrant，单机轻量且运维成本低。",
        sections=[
            ReportSection(
                heading="架构对比",
                claims=[Claim(text="Qdrant 基于 Rust 实现，单机内存占用显著低于分布式集群 [E1]。", cited_evidence_ids=["E1"])],
            )
        ],
        open_questions=["百亿级规模下的跨机房多活延迟尚未实测"],
    )
    json_str = report.model_dump_json()
    assert "Qdrant" in json_str
    assert "open_questions" in json_str