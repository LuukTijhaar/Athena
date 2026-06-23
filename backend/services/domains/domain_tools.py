"""
Domain-tools — specialistische berekenings- en simulatietools voor Athena.

Omvat: PV*SOL (solar energie simulaties), solar calculators, energie-berekeningen,
gebiedsontwikkeling-tools, specialistische outputformaten.

Vertrouwensgrens: technische inputs en outputs kunnen vertrouwelijk zijn
(projectspecifieke energieberekeningen, klantlocaties). Log zonder
ruwe projectdata.

Bijzonderheden:
  - Inputvalidatie is kritischer dan bij andere domeinen: fout invoer → fout
    technisch advies. Validate altijd vóór execute().
  - Outputs kunnen grote datastructuren zijn (tijdreeksen, grafieken als base64).
    Overweeg caching per input-hash.
  - Sommige tools vereisen lokale software (PV*SOL COM-interface) of externe
    licenties — documenteer afhankelijkheden per adapter.

TODO (MCP): later als 'domain-tools-mcp' publiceren.
"""

from typing import Any

from logger import logger
from models.user import User
from services.domains.base import DomainResult


class DomainToolsDomain:
    """
    Één ingang voor specialistische berekenings- en simulatietools.

    execute() is hier de primaire methode (berekeningen zijn acties, geen zoekopdrachten).
    search() geeft beschikbare templates of voorbeeldresultaten.
    """

    async def search(
        self,
        query: str,
        tool: str = "auto",
        **kwargs: Any,
    ) -> list[DomainResult]:
        # search() retourneert beschikbare berekeningstypen of voorbeeldoutput
        # TODO: implementeer tool-discovery
        raise NotImplementedError(
            "Domain-tools search nog niet geïmplementeerd. "
            f"Gevraagde tool: {tool}. Zie list_capabilities() voor beschikbare tools."
        )

    async def get(self, resource_id: str, **kwargs: Any) -> DomainResult | None:
        # resource_id = bijv. een eerder opgeslagen berekenings-UUID
        raise NotImplementedError("get() voor domain-tools nog niet geïmplementeerd")

    async def execute(
        self,
        action: str,
        params: dict[str, Any],
        user: User,
    ) -> dict[str, Any]:
        """
        Voer een specialistische berekening of simulatie uit.

        Valideer altijd params vóór delegatie naar de adapter.
        Log de aanroep zonder ruwe klantdata.
        """
        logger.info(
            "domain_tools_execute",
            action=action,
            user=user.email,
            param_keys=list(params.keys()),
        )
        # TODO: dispatcher naar de juiste adapter op basis van action
        raise NotImplementedError(
            f"execute({action}) nog niet geïmplementeerd in domain-tools. "
            "Zie TODO-adapters hieronder."
        )

    def list_capabilities(self) -> list[str]:
        return [
            # TODO: "pvsol_simulate"          — PV*SOL energiesimulatie
            # TODO: "solar_yield_estimate"    — snelle yieldberekening zonder PV*SOL
            # TODO: "energy_label_estimate"   — energielabel schatting op basis van kenmerken
            # TODO: "co2_footprint"           — CO2-berekening project/locatie
            # TODO: "subsidy_eligibility"     — subsidiemogelijkheden op basis van parameters
        ]


# ── Adapter skeleton ───────────────────────────────────────────────────────────

# TODO: PV*SOL-adapter
#
# class PVSOLAdapter:
#     """
#     PV*SOL simulaties via COM-interface of REST API (indien beschikbaar).
#
#     Vereisten:
#       - PV*SOL Premium geïnstalleerd op de server of een dedicated Windows VM
#       - COM-interface via win32com of een tussenliggende REST-wrapper
#
#     Input: locatie (lat/lon of postcode), systeemgrootte (kWp), oriëntatie,
#            hellingshoek, module-type, omvormer-type.
#     Output: jaarlijkse opbrengst (kWh), vermogensprofiel (tijdreeks),
#             financial summary, simulatierapport (PDF base64).
#
#     Inputvalidatie: controleer ranges (kWp 0.1–10000, hoek 0–90, etc.)
#     vóór aanroep; geef bruikbare foutmelding bij ongeldige waarden.
#
#     Cache resultaten per input-hash (simulaties zijn duur en deterministisch).
#     """
#     async def simulate(self, params: dict) -> dict: ...
#
#
# TODO: SolarYieldAdapter
#
# class SolarYieldAdapter:
#     """
#     Snelle yieldschatting via PVGIS (EU Joint Research Centre) REST API.
#     Endpoint: https://re.jrc.ec.europa.eu/api/v5_2/PVcalc
#     Geen API key vereist (publiek). Geen PV*SOL licentie nodig.
#     Gebruik als fallback of snelle pre-berekening.
#     """
#     async def estimate(self, lat: float, lon: float, kwp: float, tilt: int, azimuth: int) -> DomainResult: ...
