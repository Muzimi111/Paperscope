"""
M1 确定性规则路由与统一异步检索分发器
"""
import asyncio
import hashlib
import os
from tavily import TavilyClient
from paperscope.models import Evidence, SourceType
from paperscope.tools.arxiv_search import search_arxiv
from paperscope.tools.cache import SearchCache
from paperscope.tools.github_search import search_github

_DEFAULT_CACHE = SearchCache()


def route_query(question: str) -> SourceType:
    """
    确定性规则路由：100% 可测、可回归、0 额外推理延迟
    """
    q = question.lower()
    if any(k in q for k in ["论文", "arxiv", "paper", "提出", "算法原理", "survey", "综述", "实验结果"]):
        return "arxiv"
    if any(k in q for k in ["github", "开源", "star", "维护", "issue", "仓库", "活跃度", "源码"]):
        return "github"
    if any(k in q for k in ["官方文档", "docs", "api", "配置", "部署", "参数"]):
        return "docs"
    return "web"


async def _search_tavily(query: str, source_type: SourceType, max_results: int = 3) -> list[Evidence]:
    """用 asyncio.to_thread 将同步的 TavilyClient 包装为非阻塞异步调用"""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return []

    def _sync_call():
        client = TavilyClient(api_key=api_key)
        return client.search(query=query, max_results=max_results, include_raw_content=False)

    res = await asyncio.to_thread(_sync_call)
    evidences: list[Evidence] = []
    reliability = 0.90 if source_type == "docs" else 0.65

    for item in res.get("results", []):
        url = (item.get("url") or "").strip()
        content = " ".join((item.get("content") or "").split())
        title = (item.get("title") or "Web Result").strip()
        if not url.startswith(("http://", "https://")) or len(content) < 10:
            continue

        short_hash = hashlib.md5(url.encode("utf-8")).hexdigest()[:6]
        prefix = "DOC" if source_type == "docs" else "WEB"
        evidences.append(
            Evidence(
                id=f"{prefix}-{short_hash}",
                source_type=source_type,
                title=title,
                url=url,
                snippet=content[:800],
                published_at=None,
                reliability=reliability,
            )
        )
    return evidences


async def vertical_search(
    query: str,
    source_override: SourceType | None = None,
    max_results: int = 3,
    cache: SearchCache | None = None,
) -> tuple[SourceType, list[Evidence], str | None]:
    """
    统一垂直检索入口：
    1. 确定目标源（支持人工或 Supervisor 显式指定 source_override）
    2. 查 SQLite 本地缓存，命中则 0ms 直接返回
    3. 未命中则异步请求对应数据源（带异常捕获，不崩溃主图）
    4. 写入缓存并返回 (实际使用的数据源, 证据列表, 错误提示或None)
    """
    target_source = source_override or route_query(query)
    active_cache = cache or _DEFAULT_CACHE

    # 1. 优先读缓存
    cached = active_cache.get(target_source, query)
    if cached is not None:
        return target_source, cached, None

    # 2. 缓存未命中，调用真实外部接口
    try:
        if target_source == "arxiv":
            evidences = await search_arxiv(query, max_results=max_results)
        elif target_source == "github":
            evidences = await search_github(query, max_results=max_results)
        else:
            evidences = await _search_tavily(query, target_source, max_results=max_results)

        # 3. 写入缓存
        if evidences:
            active_cache.set(target_source, query, evidences)
        return target_source, evidences, None

    except Exception as e:
        # 12-Factor #9：返回可读错误，不炸毁并发任务
        return target_source, [], f"{target_source} 检索失败 ({type(e).__name__}: {e})"