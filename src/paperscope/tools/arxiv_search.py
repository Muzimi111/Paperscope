"""
M1 垂直检索工具：arXiv 学术论文异步检索
"""
import asyncio
import hashlib
import xml.etree.ElementTree as ET
import httpx
from paperscope.models import Evidence

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}


async def search_arxiv(query: str, max_results: int = 3) -> list[Evidence]:
    """异步检索 arXiv 论文并统一转换为 list[Evidence]"""
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    # 遵守 arXiv 官方限速要求：每次真实网络请求间隔 3 秒（非阻塞等待）
    await asyncio.sleep(3.0)

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(ARXIV_API_URL, params=params)
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    evidences: list[Evidence] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        title_el = entry.find("atom:title", ATOM_NS)
        id_el = entry.find("atom:id", ATOM_NS)
        summary_el = entry.find("atom:summary", ATOM_NS)
        published_el = entry.find("atom:published", ATOM_NS)

        title = " ".join((title_el.text or "").split()) if title_el is not None else "Untitled arXiv Paper"
        url = (id_el.text or "").strip() if id_el is not None else ""
        abstract = " ".join((summary_el.text or "").split()) if summary_el is not None else ""
        published = (published_el.text or "")[:10] if published_el is not None else None

        authors = [
            a.find("atom:name", ATOM_NS).text.strip()
            for a in entry.findall("atom:author", ATOM_NS)
            if a.find("atom:name", ATOM_NS) is not None and a.find("atom:name", ATOM_NS).text
        ]

        if not url or len(abstract) < 10:
            continue

        short_hash = hashlib.md5(url.encode("utf-8")).hexdigest()[:6]
        evidences.append(
            Evidence(
                id=f"ARX-{short_hash}",
                source_type="arxiv",
                title=title,
                url=url,
                snippet=abstract[:800],  # 保留核心摘要原文，供后续 Citation Guard 比对
                published_at=published,
                reliability=0.95,        # 同行评议/预印本论文赋予最高基准可信度
                metadata={
                    "authors": ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else ""),
                },
            )
        )

    return evidences