"""
Business-systems domain — interne bedrijfssystemen van een Athena-tenant.

Omvat: Simplicate (CRM, projecten, uren, offertes, facturen), toekomstige
interne tools.

Vertrouwensgrens: klantdata, commercieel gevoelige informatie, persoonsgegevens
van medewerkers. Vereist:
  - Strikte toegangscontrole (niet elke collega mag alles lezen)
  - Audit-logging van elke opvraging
  - Expliciete human approval voor schrijfacties (uren bijwerken, offerte aanmaken)
  - Verwerkersovereenkomst / AVG-compliance check voordat live gaat

Schrijfacties: standaard UITGESCHAKELD. Pas inschakelen na:
  1. Expliciete goedkeuring van gebruiker in UI (human-in-the-loop)
  2. Audit-log entry met user, actie, parameters en timestamp
  3. Review of de actie onomkeerbaar is (onomkeerbaar = altijd handmatig reviewen)

TODO (MCP): later als 'business-systems-mcp' publiceren, met aparte
read-only en read-write scopes.
"""

from typing import Any

from logger import logger
from models.user import User
from services.domains.base import DomainResult


class BusinessSystemsDomain:
    """
    Één ingang voor alle bedrijfssystemen.

    Elke methode logt de aanroep inclusief user — ook read-only calls,
    vanwege de gevoeligheid van klant- en projectdata.
    """

    async def search(
        self,
        query: str,
        resource_type: str = "project",
        **kwargs: Any,
    ) -> list[DomainResult]:
        logger.info(
            "business_systems_search",
            resource_type=resource_type,
            query_length=len(query),
        )
        # TODO: implementeer Simplicate adapter
        raise NotImplementedError(
            "Business-systems search nog niet geïmplementeerd. "
            f"Gevraagd type: {resource_type}. Zie TODO-adapters hieronder."
        )

    async def get(self, resource_id: str, **kwargs: Any) -> DomainResult | None:
        logger.info("business_systems_get", resource_id=resource_id)
        # TODO: ophalen van één resource (project, contact, uren-regel)
        raise NotImplementedError("get() voor business-systems nog niet geïmplementeerd")

    async def execute(self, action: str, params: dict[str, Any], user: User) -> dict[str, Any]:
        # Schrijfacties zijn standaard geblokkeerd.
        # Activeer per actie via ALLOWED_WRITE_ACTIONS na human-approval implementatie.
        ALLOWED_WRITE_ACTIONS: set[str] = set()  # uitbreiden per sprint
        if action not in ALLOWED_WRITE_ACTIONS:
            raise PermissionError(
                f"Schrijfactie '{action}' is niet toegestaan vanuit business-systems domain. "
                "Voeg human-approval UI toe voordat je deze actie inschakelt."
            )
        logger.warning(
            "business_systems_write",
            action=action,
            user=user.email,
            params_keys=list(params.keys()),
        )
        raise NotImplementedError(f"execute({action}) nog niet geïmplementeerd")

    def list_capabilities(self) -> list[str]:
        return [
            # TODO: "simplicate_projects"    — projecten opzoeken
            # TODO: "simplicate_contacts"    — CRM contacten / organisaties
            # TODO: "simplicate_hours_read"  — urenregistratie lezen
            # TODO: "simplicate_quotes"      — offertes opzoeken
            # TODO: "simplicate_invoices"    — facturen opzoeken
            # Write-actions (na human-approval implementatie):
            # TODO: "simplicate_hours_write" — uren bijwerken (onomkeerbaar = review)
            # TODO: "simplicate_quote_create"
        ]


# ── Adapter skeleton ───────────────────────────────────────────────────────────

# TODO: Simplicate-adapter
#
# class SimplicateAdapter:
#     """
#     Simplicate REST API v2.
#     Endpoint: https://{organisatie}.simplicate.nl/api/v2/
#     Auth: API key (header) via SIMPLICATE_API_KEY + SIMPLICATE_API_SECRET env vars.
#
#     Scope-model:
#       - Lees-rechten: alleen bevoegde gebruikers binnen de tenant
#       - Schrijfrechten: alleen na human-approval + audit-log entry
#
#     Rate limiting: Simplicate hanteert 60 req/min; cache veelgevraagde data.
#     """
#     BASE_URL = "https://{organisatie}.simplicate.nl/api/v2"
#
#     async def search_projects(self, query: str) -> list[DomainResult]: ...
#     async def get_project(self, project_id: str) -> DomainResult: ...
#     async def search_contacts(self, query: str) -> list[DomainResult]: ...
#     async def get_hours(self, project_id: str, date_from: str, date_to: str) -> list[DomainResult]: ...
