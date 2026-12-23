"""Cache service supporting Redis exact-match caching, in-memory fallback, and semantic cache."""

import hashlib
import json
import math
from typing import Any, Optional

import redis.asyncio as redis_async

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class CacheService:
    """Exact-match and embedding-similarity cache backed by Redis with safe local fallback."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._redis: Optional[redis_async.Redis] = None
        self._local_exact: dict[str, str] = {}
        self._semantic_entries: list[dict[str, Any]] = []
        self._stats = {"hits": 0, "misses": 0, "semantic_hits": 0}
        self._redis_available: Optional[bool] = None

    async def _get_redis(self) -> Optional[redis_async.Redis]:
        if self._redis_available is False:
            return None
        if self._redis is None:
            try:
                client = redis_async.from_url(
                    self.settings.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=1.0,
                    socket_timeout=1.0,
                )
                await client.ping()
                self._redis = client
                self._redis_available = True
            except Exception:
                self._redis_available = False
                return None
        return self._redis

    async def ping(self) -> bool:
        client = await self._get_redis()
        if not client:
            return False
        try:
            return bool(await client.ping())
        except Exception:
            return False

    @staticmethod
    def build_exact_cache_key(
        model: str,
        messages: list[dict[str, Any]],
        parameters: Optional[dict[str, Any]] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        model_config: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Build canonical SHA-256 cache key incorporating model, messages, request params,
        tool definitions, and model config. Prevents cross-model or cross-param collisions.
        """
        payload = {
            "model": model,
            "messages": messages,
            "parameters": parameters or {},
            "tools": tools or [],
            "model_config": model_config or {},
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return f"llm_cache:exact:{digest}"

    async def get_exact(self, key: str) -> Optional[dict[str, Any]]:
        client = await self._get_redis()
        raw: Optional[str] = None
        if client:
            try:
                raw = await client.get(key)
            except Exception:
                raw = self._local_exact.get(key)
        else:
            raw = self._local_exact.get(key)

        if raw is None:
            self._stats["misses"] += 1
            return None

        self._stats["hits"] += 1
        return json.loads(raw)

    async def set_exact(self, key: str, value: dict[str, Any], ttl_seconds: int = 3600) -> None:
        encoded = json.dumps(value, default=str)
        self._local_exact[key] = encoded
        client = await self._get_redis()
        if client:
            try:
                await client.set(key, encoded, ex=ttl_seconds)
            except Exception as exc:
                logger.warning("redis_set_failed", error=str(exc))

    def search_semantic(
        self,
        model: str,
        embedding: list[float],
        threshold: float = 0.92,
    ) -> Optional[dict[str, Any]]:
        best_score = -1.0
        best_entry: Optional[dict[str, Any]] = None
        for entry in self._semantic_entries:
            if entry["model"] != model:
                continue
            score = cosine_similarity(embedding, entry["embedding"])
            if score >= threshold and score > best_score:
                best_score = score
                best_entry = entry
        if best_entry is not None:
            self._stats["semantic_hits"] += 1
            return {
                "response": best_entry["response"],
                "similarity": round(best_score, 4),
                "matched_query": best_entry["query_text"],
            }
        return None

    def add_semantic(
        self,
        model: str,
        query_text: str,
        embedding: list[float],
        response: dict[str, Any],
    ) -> None:
        self._semantic_entries.append(
            {
                "model": model,
                "query_text": query_text,
                "embedding": embedding,
                "response": response,
            }
        )

    def clear_local(self) -> None:
        self._local_exact.clear()
        self._semantic_entries.clear()
        self._stats = {"hits": 0, "misses": 0, "semantic_hits": 0}

    def get_stats(self) -> dict[str, int]:
        return dict(self._stats)
