"""
本地 SQLite 检索缓存：按 (source_type, query) 缓存 list[Evidence]
避免重复调用外部 API 触发 429 限流或消耗 Tavily 额度
"""
import hashlib
import json
import sqlite3
from pathlib import Path
from paperscope.models import Evidence, SourceType


class SearchCache:
    def __init__(self, db_path: str | Path = "data/cache.sqlite3") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS search_cache (
                    cache_key TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL,
                    query TEXT NOT NULL,
                    results_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    @staticmethod
    def _make_key(source_type: SourceType, query: str) -> str:
        normalized = f"{source_type}:{query.strip().lower()}"
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def get(self, source_type: SourceType, query: str) -> list[Evidence] | None:
        """若命中缓存返回 list[Evidence]，未命中返回 None"""
        key = self._make_key(source_type, query)
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT results_json FROM search_cache WHERE cache_key = ?", (key,)
            ).fetchone()
        if not row:
            return None
        raw_list = json.loads(row[0])
        return [Evidence.model_validate(item) for item in raw_list]

    def set(self, source_type: SourceType, query: str, evidences: list[Evidence]) -> None:
        """将检索结果序列化为 JSON 存入 SQLite"""
        if not evidences:
            return
        key = self._make_key(source_type, query)
        payload = json.dumps([ev.model_dump() for ev in evidences], ensure_ascii=False)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO search_cache (cache_key, source_type, query, results_json)
                VALUES (?, ?, ?, ?)
                """,
                (key, source_type, query.strip(), payload),
            )
            conn.commit()