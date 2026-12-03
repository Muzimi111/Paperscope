"""
M1 垂直检索工具：GitHub 开源仓库活跃度异步检索
"""
import hashlib
import os
import httpx
from paperscope.models import Evidence

GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"


async def search_github(query: str, max_results: int = 3) -> list[Evidence]:
    """异步检索 GitHub 仓库的 Star 数、最近更新与维护活跃度"""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PaperScope-Agent",
    }
    # 如果在 .env 配置了 GITHUB_TOKEN，可把限额从 10次/分钟 提升到 30次/分钟
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    params = {
        "q": query,
        "sort": "stars",
        "order": "desc",
        "per_page": max_results,
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(GITHUB_SEARCH_URL, headers=headers, params=params)
        resp.raise_for_status()
        data = resp.json()

    evidences: list[Evidence] = []
    for repo in data.get("items", []):
        full_name = repo.get("full_name", "unknown/repo")
        url = repo.get("html_url", "")
        desc = (repo.get("description") or "No repository description provided.").strip()
        stars = int(repo.get("stargazers_count", 0))
        open_issues = int(repo.get("open_issues_count", 0))
        language = repo.get("language") or "Unknown"
        pushed_at = (repo.get("pushed_at") or "")[:10] or None

        # 构造信息密度极高的原文摘录（保证长度 >= 10 且自带量化指标）
        snippet = (
            f"Repository {full_name} ({language}) has {stars:,} stars and {open_issues:,} open issues. "
            f"Last pushed at {pushed_at or 'unknown'}. Description: {desc}"
        )

        short_hash = hashlib.md5(url.encode("utf-8")).hexdigest()[:6]
        evidences.append(
            Evidence(
                id=f"GH-{short_hash}",
                source_type="github",
                title=f"GitHub: {full_name}",
                url=url,
                snippet=snippet[:600],
                published_at=pushed_at,
                reliability=0.85,
                metadata={
                    "stars": stars,
                    "open_issues": open_issues,
                    "language": language,
                },
            )
        )

    return evidences