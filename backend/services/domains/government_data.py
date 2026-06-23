"""
Government-data domain — Nederlandse overheids-API's en open datasets.

Omvat: BAG (adressen), CBS (statistieken), Kadaster, RDW (voertuigen),
data.overheid.nl, subsidieregister, API-register.overheid.nl.

Architectuur: één domeinlaag met losse adapters per API-familie.
Niet: honderden losse services. Wel: één government-data service die
intern delegeert naar de juiste adapter.

Vertrouwensgrens: publieke overheidsdata — geen privacygevoelig materiaal,
tenzij anders vermeld (bijv. Kadaster persoonsgegevens vereist aparte toestemming).

TODO (MCP): later als 'government-data-mcp' publiceren.
"""

from typing import Any

from models.user import User
from services.domains.base import DomainResult


class GovernmentDataDomain:
    """
    Één ingang voor alle overheids-API's.

    Gebruik 'source' parameter om de juiste adapter te selecteren,
    of laat leeg voor automatische selectie op basis van query-type.
    """

    async def search(
        self,
        query: str,
        source: str = "auto",
        **kwargs: Any,
    ) -> list[DomainResult]:
        # TODO: implementeer adapter-selectie en delegatie
        raise NotImplementedError(
            "Government-data search nog niet geïmplementeerd. "
            f"Gevraagde bron: {source}. Zie TODO-adapters hieronder."
        )

    async def get(self, resource_id: str, **kwargs: Any) -> DomainResult | None:
        # resource_id = bijv. "BAG:0344200000003825" of "KVK:12345678"
        # TODO: ophalen van één specifieke registratie
        raise NotImplementedError("get() voor government-data nog niet geïmplementeerd")

    async def execute(self, action: str, params: dict[str, Any], user: User) -> dict[str, Any]:
        # Overheids-API's zijn read-only; meldingen (bijv. WABO) komen later
        raise PermissionError("Government-data domain ondersteunt voorlopig geen schrijfacties")

    def list_capabilities(self) -> list[str]:
        return [
            # TODO: "bag_search"            — adressen, panden, verblijfsobjecten
            # TODO: "bag_get"               — één BAG-object op identificatiecode
            # TODO: "cbs_statistics"        — open data via CBS StatLine OData API
            # TODO: "kadaster_perceel"      — perceelinformatie (BRK)
            # TODO: "rdw_voertuig"          — kentekenregister
            # TODO: "subsidie_search"       — subsidieregister.nl
            # TODO: "overheid_regelgeving"  — wetten.overheid.nl / KOOP
            # TODO: "kvk_bedrijf"           — KvK Handelsregister (betaald)
        ]


# ── Adapter skeletons (implementeer per sprint) ────────────────────────────────

# TODO: BAG-adapter
#
# class BAGAdapter:
#     """
#     Basisregistratie Adressen en Gebouwen via PDOK/Kadaster API.
#     Endpoint: https://api.bag.kadaster.nl/lvbag/individuelebevragingen/v2/
#     Auth: API key via BAG_API_KEY env var.
#     Read-only. Adressen zijn niet privacygevoelig.
#     """
#     async def zoek_adres(self, postcode: str, huisnummer: int) -> DomainResult: ...
#     async def get_pand(self, pand_id: str) -> DomainResult: ...


# TODO: CBS-adapter
#
# class CBSAdapter:
#     """
#     CBS Open Data via StatLine OData v4 API.
#     Endpoint: https://odata4.cbs.nl/CBS/{dataset}/Observations
#     Geen API key vereist (publiek). Rate limiting toepassen.
#     """
#     async def get_statistiek(self, dataset: str, filters: dict) -> DomainResult: ...


# TODO: Kadaster-adapter
#
# class KadasterAdapter:
#     """
#     BRK Bevragingen voor perceelinformatie.
#     Endpoint: https://api.kadaster.nl/brk/v2/
#     Auth: OAuth2 client credentials via KADASTER_CLIENT_ID/SECRET.
#     Let op: persoonsgegevens (eigenaar) vereisen aparte verwerkersovereenkomst.
#     """
#     async def get_perceel(self, perceelcode: str) -> DomainResult: ...


# TODO: RDW-adapter
#
# class RDWAdapter:
#     """
#     Open Data RDW via data.overheid.nl Socrata API.
#     Endpoint: https://opendata.rdw.nl/resource/m9d7-ebf2.json
#     Geen API key (publiek). Kenteken opzoeken.
#     """
#     async def get_voertuig(self, kenteken: str) -> DomainResult: ...
