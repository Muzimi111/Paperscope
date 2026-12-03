"""
PaperScope 核心数据契约（Pydantic v2）
贯穿检索层(M1) -> RAG精排 -> 引用核验(M2) -> 报告渲染(M3)
"""
from typing import Literal
from pydantic import BaseModel, Field, field_validator

SourceType = Literal["arxiv", "github", "docs", "web"]
VerificationStatus = Literal["supported", "partial", "unsupported"]


class Evidence(BaseModel):
    """所有垂直数据源统一输出的标准化证据对象"""
    id: str = Field(description="全局唯一编号，如 E1, E2")
    source_type: SourceType = Field(description="数据源类别")
    title: str = Field(min_length=2, description="论文标题、仓库名或网页标题")
    url: str = Field(description="可点击访问的原始链接")
    snippet: str = Field(description="原文逐字摘录（用于 Citation Guard 比对核验）")
    published_at: str | None = Field(default=None, description="发表或最后更新日期")
    reliability: float = Field(default=0.6, ge=0.0, le=1.0, description="来源基准可信度")
    metadata: dict[str, str | int | float] = Field(
        default_factory=dict,
        description="扩展元数据，如 GitHub 的 stars/open_issues 或 arXiv 作者列表",
    )

    @field_validator("url")
    @classmethod
    def check_url(cls, v: str) -> str:
        clean = v.strip()
        if not clean.startswith(("http://", "https://")):
            raise ValueError(f"非法 URL（缺少 http/https 前缀）: {clean}")
        return clean

    @field_validator("snippet")
    @classmethod
    def check_snippet(cls, v: str) -> str:
        clean = v.strip()
        if len(clean) < 10:
            raise ValueError("snippet 原文摘录过短（至少 10 个字符）")
        return clean


class Claim(BaseModel):
    """报告中的单条核心论断及其绑定的证据下标"""
    text: str = Field(description="带有 [E1] 风格引用的陈述句")
    cited_evidence_ids: list[str] = Field(
        default_factory=list,
        description="该论断引用的 Evidence ID 列表，如 ['E1', 'E3']",
    )


class ReportSection(BaseModel):
    """报告单个章节"""
    heading: str = Field(description="章节标题")
    claims: list[Claim] = Field(description="该章节下的核心论断列表")


class ResearchReport(BaseModel):
    """M3 最终结构化输出报告"""
    title: str = Field(description="报告主标题")
    tldr: str = Field(description="3 句话以内的核心结论摘要")
    sections: list[ReportSection] = Field(description="分章节正文内容")
    open_questions: list[str] = Field(
        default_factory=list,
        description="受限于当前检索证据，尚未完全证实或需人工确认的开放问题",
    )


class CitationVerdict(BaseModel):
    """M2 Citation Guard 单条引用核验结果"""
    claim_text: str = Field(description="被核验的论断原文")
    evidence_id: str = Field(description="对应的证据 ID")
    status: VerificationStatus = Field(description="supported(完全支持) / partial(部分支持) / unsupported(无依据)")
    quoted_text: str = Field(description="从原文 snippet 中提取的直接支撑原句；若不支持则留空")
    reason: str = Field(description="判定理由（一句话说明）")