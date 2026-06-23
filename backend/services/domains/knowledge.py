"""
Knowledge domain — interne kennisbronnen van bind.

Omvat: Weaviate kennisbank, OneDrive, SharePoint, Teams, intranet.

Vertrouwensgrens: deze bronnen vallen onder bind-privacy en Azure AD-rechten.
Ze horen NIET bij web-research, ook al zijn sommige publiek toegankelijk
binnen de organisatie.

TODO (MCP): later als 'knowledge-mcp' publiceren via MCP server transport.
"""

from typing import Any

from models.user import User
from services.domains.base import DomainResult
from services import rag


class KnowledgeDomain:
    """
    Wraps services/rag.py (Weaviate) en services/graph.py (Microsoft Graph).

    Routers en chat.py importeren deze class — niet rag.py of graph.py direct.
    """

    async def search(
        self,
        query: str,
        collection: str = "BindKennisbank",
        limit: int = 5,
        **kwargs: Any,
    ) -> list[DomainResult]:
        chunks = await rag.search(query, collection=collection, limit=limit)
        return [
            DomainResult(
                content=c.content,
                source=c.source,
                confidence=c.score,
                metadata={"collection": collection},
            )
            for c in chunks
        ]

    async def get(self, resource_id: str, **kwargs: Any) -> DomainResult | None:
        # TODO: ophalen van één document uit Weaviate op UUID
        raise NotImplementedError("get() nog niet geïmplementeerd voor knowledge")

    async def execute(self, action: str, params: dict[str, Any], user: User) -> dict[str, Any]:
        # Schrijfacties (upload naar kennisbank) gaan via routers/documents.py
        # en worden hier niet aangeboden — kennisbank is read-only vanuit LLM-context.
        raise PermissionError(f"Schrijfactie '{action}' niet toegestaan vanuit knowledge domain")

    def list_capabilities(self) -> list[str]:
        return [
            "search_kennisbank",
            # TODO: "search_sharepoint" via graph.py DriveAdapter
            # TODO: "search_teams_messages" via graph.py TeamsAdapter
            # TODO: "search_intranet"
        ]


# TODO (Graph API adapters):
#
# class GraphDriveAdapter:
#     """Zoeken in OneDrive / SharePoint via Microsoft Graph."""
#     async def search(self, query: str, user_token: str) -> list[DomainResult]: ...
#
# class GraphTeamsAdapter:
#     """Ophalen van Teams-berichten en kanaalinhoud."""
#     async def search(self, query: str, user_token: str) -> list[DomainResult]: ...
#
# Beide adapters worden onderdeel van KnowledgeDomain als sub-sources.
# Ze gebruiken services/graph.py en vereisen een delegated user token (niet app-only).
