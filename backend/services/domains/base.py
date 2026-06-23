"""
Gedeeld protocol en datastructuren voor alle domeinservices.

Elke domeinservice implementeert DomainService en geeft DomainResult terug.
De interface is bewust klein zodat een domein later als MCP-server gepubliceerd
kan worden zonder de aanroepende code te hoeven aanpassen.

Toekomstige MCP-mapping:
  knowledge        → knowledge-mcp
  web_research     → web-research-mcp
  government_data  → government-data-mcp
  business_systems → business-systems-mcp
  domain_tools     → domain-tools-mcp
"""

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from models.user import User


@dataclass
class DomainResult:
    content: str
    source: str
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class DomainService(Protocol):
    """
    Standaard interface voor alle domeinservices.

    - search()  read-only; veilig voor automatische tool-calling door LLM
    - get()     read-only; ophalen van één resource op ID
    - execute() muterend; vereist user voor logging; standaard beperkt of
                achter human approval
    - list_capabilities()  beschrijft beschikbare acties (basis voor MCP list_tools)
    """

    async def search(self, query: str, **kwargs: Any) -> list[DomainResult]: ...

    async def get(self, resource_id: str, **kwargs: Any) -> DomainResult | None: ...

    async def execute(self, action: str, params: dict[str, Any], user: User) -> dict[str, Any]: ...

    def list_capabilities(self) -> list[str]: ...
