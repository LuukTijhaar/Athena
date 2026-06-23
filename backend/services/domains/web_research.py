"""
Web-research domain — externe, publieke onderzoeksbronnen.

Omvat: Tavily (web search + deep search), Consensus (wetenschappelijke literatuur),
news API's, company research.

Vertrouwensgrens: externe bronnen. Nooit intern bind-materiaal hier plaatsen.
Resultaten zijn publiek opvraagbaar; geen Azure AD-rechten vereist.

TODO (MCP): later als 'web-research-mcp' publiceren.
"""

from typing import Any

from models.user import User
from services.domains.base import DomainResult


class WebResearchDomain:
    """
    Facade over services/search.py (Tavily web/deep search).

    Routers en chat.py importeren deze class — niet search.py direct.

    search() retourneert DomainResult (standaard interface voor MCP-compatibiliteit).
    Overige methoden zijn proxies met de originele returntypes, zodat chat.py
    de raw dict-resultaten kan gebruiken voor context-opbouw.
    """

    # ── Standaard DomainService interface ─────────────────────────────────────

    async def search(
        self,
        query: str,
        deep: bool = False,
        max_results: int = 5,
        **kwargs: Any,
    ) -> list[DomainResult]:
        from services import search as _search

        if deep:
            results, _ = await _search.deep_search(query)
        else:
            results, _ = await _search.web_search(query, max_results=max_results)

        return [
            DomainResult(
                content=r.get("content", ""),
                source=r.get("url", ""),
                confidence=r.get("score", 0.8),
                metadata={"title": r.get("title", ""), "deep": deep},
            )
            for r in results
        ]

    async def get(self, resource_id: str, **kwargs: Any) -> DomainResult | None:
        raise NotImplementedError("get() voor web-research nog niet geïmplementeerd")

    async def execute(self, action: str, params: dict[str, Any], user: User) -> dict[str, Any]:
        raise PermissionError("Web-research domain ondersteunt geen schrijfacties")

    def list_capabilities(self) -> list[str]:
        return [
            "web_search",
            "deep_search",
            # TODO: "consensus_search"  — Consensus API voor wetenschappelijke bronnen
            # TODO: "news_search"       — nieuws via Tavily of NewsAPI
            # TODO: "company_research"  — company info via externe data-API
        ]

    # ── Proxy-methoden voor chat.py ───────────────────────────────────────────

    async def web_search(
        self,
        query: str,
        max_results: int = 4,
        min_score: float = 0.5,
        news_mode: bool = False,
        days: int = 14,
        full_content: bool = False,
    ) -> tuple[list[dict], str | None]:
        from services import search as _search
        return await _search.web_search(
            query, max_results=max_results, min_score=min_score,
            news_mode=news_mode, days=days, full_content=full_content,
        )

    async def deep_search(
        self,
        query: str,
        n_queries: int = 3,
        full_content: bool = False,
    ) -> tuple[list[dict], str | None]:
        from services import search as _search
        return await _search.deep_search(query, n_queries=n_queries, full_content=full_content)

    async def run_parallel_search(
        self,
        queries: list[str],
        use_news: bool = False,
        days: int = 14,
        full_content: bool = False,
        max_results_per_query: int = 3,
        top_n: int = 6,
        min_score: float = 0.5,
    ) -> tuple[list[dict], str | None]:
        from services import search as _search
        return await _search.run_parallel_search(
            queries, use_news=use_news, days=days, full_content=full_content,
            max_results_per_query=max_results_per_query, top_n=top_n, min_score=min_score,
        )

    async def generate_sub_queries(
        self,
        user_message: str,
        n: int = 3,
        result_mode: bool | None = None,
    ) -> tuple[list[str], bool]:
        from services import search as _search
        return await _search.generate_sub_queries(user_message, n=n, result_mode=result_mode)

    async def rewrite_query(self, user_message: str) -> str:
        from services import search as _search
        return await _search.rewrite_query(user_message)

    async def check_clarification(self, user_message: str) -> str | None:
        from services import search as _search
        return await _search.check_clarification(user_message)

    async def extract_full_content(self, urls: list[str]) -> dict[str, str]:
        from services import search as _search
        return await _search.extract_full_content(urls)

    # ── Synchrone helpers ─────────────────────────────────────────────────────

    def is_result_query(self, user_message: str) -> bool:
        from services import search as _search
        return _search.is_result_query(user_message)

    def is_large_data_request(self, user_message: str) -> bool:
        from services import search as _search
        return _search.is_large_data_request(user_message)

    def build_data_table_instructions(self, user_message: str) -> str:
        from services import search as _search
        return _search.build_data_table_instructions(user_message)

    def build_large_data_scope_message(self, user_message: str) -> str:
        from services import search as _search
        return _search.build_large_data_scope_message(user_message)


# TODO (Consensus adapter):
#
# class ConsensusAdapter:
#     """Wetenschappelijke literatuurzoekopdrachten via Consensus API."""
#     BASE_URL = "https://api.consensus.app/..."
#     async def search(self, query: str) -> list[DomainResult]: ...
#
# Voeg toe als sub-source van WebResearchDomain.
# API key via CONSENSUS_API_KEY environment variable.
