import asyncio
import re
from datetime import date
from urllib.parse import urlparse

from litellm import acompletion

from config import settings
from logger import logger
from services import app_settings

_TODAY = lambda: date.today().strftime("%d %B %Y")  # noqa: E731

_RESULT_QUERY_TERMS = {
    "resultaat", "resultaten", "uitslag", "uitslagen", "stand", "standen",
    "score", "scores", "wedstrijd", "wedstrijden", "programma", "schema",
    "ranking", "ranglijst", "klassement", "poule", "groep", "fixtures",
    "results", "standings", "schedule",
}

_WORLD_CUP_TERMS = {"wk", "world cup", "wereldkampioenschap", "world championship"}

_SPORT_TERMS = {
    "voetbal", "football", "soccer", "fifa", "darts", "pdc", "hockey",
    "cricket", "rugby", "handbal", "basketbal", "volleybal", "atletiek",
    "schaatsen", "wielrennen", "tennis", "snooker", "zwemmen", "f1",
    "formule 1", "vrouwen", "mannen", "club", "clubs",
}

_LARGE_DATA_TERMS = {
    "alle", "alles", "volledig", "volledige", "compleet", "complete",
    "geheel", "hele", "totaal", "tot nu toe", "overzicht", "lijst",
    "tabel", "dataset", "datacollectie", "data collectie", "data",
    "all", "complete", "full", "entire", "overview",
}

_SCOPED_DATA_TERMS = {
    "groep", "poule", "wedstrijd", "team", "land", "finale",
    "halve finale", "kwartfinale", "achtste finale", "tegen",
    "group", "match", "team", "final", "semi-final", "quarter-final",
}


async def rewrite_query(user_message: str) -> str:
    """Herschrijft een gebruikersvraag naar een compacte, datumspecifieke zoekopdracht."""
    try:
        response = await acompletion(
            model=await app_settings.get("query_model"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"Vandaag is {_TODAY()}. "
                        "Zet de gebruikersvraag om naar een korte, effectieve zoekopdracht voor een zoekmachine. "
                        "Voeg het jaar toe als de vraag over actuele of lopende gebeurtenissen gaat. "
                        "Geef alleen de zoekopdracht terug, geen uitleg, geen aanhalingstekens. Maximaal 10 woorden."
                    ),
                },
                {"role": "user", "content": user_message},
            ],
            max_tokens=30,
            temperature=0,
        )
        query = response.choices[0].message.content.strip().strip('"').strip("'")
        logger.info("query_rewrite", original=user_message[:80], rewritten=query)
        return query
    except Exception as e:
        logger.warning("query_rewrite_failed", error=str(e))
        return user_message


def is_result_query(user_message: str) -> bool:
    """Herken vragen waarbij volledigheid en verificatie belangrijk zijn."""
    text = user_message.lower()
    return any(term in text for term in _RESULT_QUERY_TERMS)


def is_ambiguous_world_cup_query(user_message: str) -> bool:
    """WK zonder sport/toernooi is te ambigu voor betrouwbare resultaten."""
    text = user_message.lower()
    has_world_cup = any(term in text for term in _WORLD_CUP_TERMS)
    has_results = is_result_query(text)
    has_sport = any(term in text for term in _SPORT_TERMS)
    return has_world_cup and has_results and not has_sport


def is_large_data_request(user_message: str) -> bool:
    """Herken brede datavragen waarvoor webzoekresultaten vaak onvolledig zijn."""
    text = user_message.lower()
    if not is_result_query(text):
        return False
    has_large_term = any(term in text for term in _LARGE_DATA_TERMS)
    has_world_cup = any(term in text for term in _WORLD_CUP_TERMS)
    has_scope = any(term in text for term in _SCOPED_DATA_TERMS)
    return (has_large_term or has_world_cup) and not has_scope


def build_large_data_scope_message(user_message: str) -> str:
    """Gebruikersbericht als Tavily niet geschikt is voor een brede datasetvraag."""
    subject = "deze data"
    if any(term in user_message.lower() for term in _WORLD_CUP_TERMS):
        subject = "WK-resultaten"

    return (
        f"Voor een compleet overzicht van {subject} gebruik ik liever geen gewone webzoekopdracht, "
        "omdat zoekresultaten dan snel onvolledig of tegenstrijdig worden. "
        "Maak de vraag specifieker, of lever een officiele databron/bestand aan dat ik kan verwerken. "
        "Noem bij een WK-vraag ook de sport of het toernooi.\n\n"
        "Ik kan wel gericht zoeken naar bijvoorbeeld een specifieke groep, wedstrijd, team of datum.\n"
        "[[Specifieke groep | Specifieke wedstrijd | Team/land | Bestand uploaden]]"
    )


def build_data_table_instructions(user_message: str) -> str:
    """Promptregels voor feitelijke zoekresultaten die als tabel moeten worden getoond."""
    if not is_result_query(user_message):
        return ""

    return (
        "\n\nExtra regels voor uitslagen, standen, scores en andere feitdata:\n"
        "- Begin met een kort data-overzicht in een GitHub-Flavored Markdown tabel zodra er meerdere records zijn.\n"
        "- Kies kolommen die bij de vraag passen: bij standen bijv. Pos, Team, Pnt, W, G, V, DV, DT, DS; "
        "bij wedstrijden bijv. Datum, Fase/Groep, Team 1, Score, Team 2, Bron.\n"
        "- Zet in de tabel alleen feiten die expliciet in de bronnen staan; vul ontbrekende waarden niet aan vanuit modelkennis.\n"
        "- Gebruik 'onbekend' of laat een cel leeg als een bron een waarde niet geeft.\n"
        "- Voeg per rij een bronverwijzing toe met [1], [2] enz. als de bron per record duidelijk is.\n"
        "- Behandel een zoekmachine-samenvatting als orientatie, niet als bewijsbron.\n"
        "- Als de bronnen geen volledige dataset tonen, zeg direct boven of onder de tabel dat het overzicht mogelijk onvolledig is.\n"
        "- Geef na de tabel hooguit een korte duiding met de belangrijkste punten."
    )


def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc.removeprefix("www.").lower()
    except Exception:
        return ""


def _rank_result(result: dict) -> tuple[int, float]:
    domain = _domain(result.get("url", ""))
    text = f"{result.get('title', '')} {result.get('content', '')}".lower()
    authority = 0
    if any(part in domain for part in ("fifa.com", "uefa.com", "pdc.tv", "worlddartsfederation.com")):
        authority += 4
    if any(part in domain for part in ("espn.", "bbc.", "skysports.", "theguardian.com", "nos.nl")):
        authority += 2
    if any(term in text for term in ("results", "fixtures", "standings", "schedule", "uitslagen", "standen")):
        authority += 1
    return authority, float(result.get("score", 0))


async def generate_sub_queries(user_message: str, n: int = 3, result_mode: bool | None = None) -> tuple[list[str], bool]:
    """Genereert n gerichte sub-zoekopdrachten en bepaalt of nieuws-modus nodig is.

    Returns: (queries, use_news_mode)
    """
    today = _TODAY()
    if result_mode is None:
        result_mode = is_result_query(user_message)
    try:
        result_instructions = ""
        if result_mode:
            result_instructions = (
                "Dit is een feitenvraag over uitslagen, standen, scores of schema's. "
                "Genereer zoekopdrachten die volledige datasets vinden, niet alleen nieuwsartikelen. "
                "Gebruik termen als official results, fixtures, standings, schedule, scores, all matches. "
                "Maak minimaal een zoekopdracht gericht op een officiele bron of organisator als die uit de vraag blijkt. "
            )
        response = await acompletion(
            model=await app_settings.get("query_model"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"De datum van vandaag is {today}. Dit is de werkelijke huidige datum — "
                        "evenementen die gepland stonden voor 2026 kunnen nu al BEZIG of AFGELOPEN zijn. "
                        f"Genereer precies {n} verschillende, gerichte Engelstalige zoekopdrachten "
                        "om de vraag van de gebruiker grondig te onderzoeken. "
                        f"{result_instructions}"
                        "BELANGRIJK: zoek naar de ACTUELE situatie op basis van de datum van vandaag. "
                        "Als de gebruiker vraagt om resultaten of standen van een lopend evenement, "
                        "zoek dan naar 'results', 'standings', 'scores' — NIET naar 'qualifications', "
                        "'preparations' of 'preview'. "
                        "Gebruik altijd het correcte jaar in de zoekopdracht. "
                        "Geef elke zoekopdracht op een aparte regel (zonder nummering of aanhalingstekens), "
                        "dan op de LAATSTE regel: 'NIEUWS: ja' of 'NIEUWS: nee' "
                        "(nieuws=ja als de vraag gaat over gebeurtenissen van de afgelopen weken)."
                    ),
                },
                {"role": "user", "content": user_message},
            ],
            max_tokens=200,
            temperature=0.2,
        )
        lines = [l.strip() for l in response.choices[0].message.content.strip().split("\n") if l.strip()]

        use_news = False
        if lines and lines[-1].upper().startswith("NIEUWS"):
            use_news = "JA" in lines[-1].upper()
            lines = lines[:-1]

        def _clean(q: str) -> str:
            q = re.sub(r"^\d+[.)]\s*", "", q)   # verwijder "1." / "1)"
            q = q.strip("\"'").strip()            # verwijder aanhalingstekens
            return q

        queries = [_clean(q) for q in lines if _clean(q)][:n]
        logger.info("deep_search_queries", queries=queries, news_mode=use_news)
        return queries, use_news
    except Exception as e:
        logger.warning("sub_query_generation_failed", error=str(e))
        return [user_message], False


_BLOCKED_DOMAINS = {
    "instagram.com", "facebook.com", "twitter.com", "x.com",
    "tiktok.com", "youtube.com", "pinterest.com",
}


def _is_useful_source(r: dict) -> bool:
    url = r.get("url", "")
    domain = url.split("/")[2] if url.count("/") >= 2 else ""
    domain = domain.removeprefix("www.")
    return domain not in _BLOCKED_DOMAINS


async def web_search(
    query: str,
    max_results: int = 4,
    min_score: float = 0.5,
    news_mode: bool = False,
    days: int = 14,
    full_content: bool = False,
) -> tuple[list[dict], str | None]:
    """Zoekt via Tavily. Geeft (resultaten, tavily_answer) terug.

    tavily_answer is een AI-synthese van Tavily over alle gevonden bronnen.
    """
    if not settings.tavily_api_key:
        logger.warning("web_search_skipped", reason="TAVILY_API_KEY not set")
        return [], None

    try:
        from tavily import AsyncTavilyClient
        client = AsyncTavilyClient(api_key=settings.tavily_api_key)

        kwargs: dict = {
            "max_results": max_results + 5,
            "search_depth": "advanced",
            "include_answer": True,
        }
        if news_mode:
            kwargs["topic"] = "news"
            kwargs["days"] = days

        result = await client.search(query, **kwargs)
        tavily_answer: str | None = result.get("answer") or None
        results = [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
                "score": round(r.get("score", 0), 3),
            }
            for r in result.get("results", [])
            if r.get("score", 0) >= min_score and _is_useful_source(r)
        ]
        if is_result_query(query):
            results.sort(key=_rank_result, reverse=True)
        else:
            results.sort(key=lambda x: x["score"], reverse=True)
        logger.info("web_search_done", query=query, news_mode=news_mode, kept=len(results), has_answer=bool(tavily_answer))
        return results[:max_results], tavily_answer
    except Exception as e:
        logger.error("web_search_error", error=str(e))
        return [], None


async def run_parallel_search(
    queries: list[str],
    use_news: bool = False,
    days: int = 14,
    full_content: bool = False,
    max_results_per_query: int = 3,
    top_n: int = 6,
    min_score: float = 0.5,
) -> tuple[list[dict], str | None]:
    """Voert parallelle zoekopdrachten uit. Geeft (resultaten, gecombineerde_answers) terug."""
    responses = await asyncio.gather(
        *[
            web_search(
                q,
                max_results=max_results_per_query,
                min_score=min_score,
                news_mode=use_news,
                days=days,
                full_content=full_content,
            )
            for q in queries
        ],
        return_exceptions=True,
    )
    seen_urls: set[str] = set()
    all_results: list[dict] = []
    answers: list[str] = []
    for i, resp in enumerate(responses):
        if isinstance(resp, Exception):
            continue
        results, answer = resp
        if answer:
            answers.append(f"[Zoekopdracht: {queries[i]}]\n{answer}")
        for r in results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                all_results.append(r)
    if any(is_result_query(q) for q in queries):
        all_results.sort(key=_rank_result, reverse=True)
    else:
        all_results.sort(key=lambda x: x.get("score", 0), reverse=True)
    top = all_results[:top_n]
    combined_answer = "\n\n".join(answers) if answers else None
    logger.info("deep_search_done", total_sources=len(top), has_answers=bool(combined_answer))
    return top, combined_answer


async def deep_search(user_message: str, n_queries: int = 3, full_content: bool = False) -> tuple[list[dict], str | None]:
    """Convenience wrapper voor niet-streaming gebruik."""
    result_mode = is_result_query(user_message)
    if result_mode:
        n_queries = max(n_queries, 5)
    queries, use_news = await generate_sub_queries(user_message, n=n_queries, result_mode=result_mode)
    return await run_parallel_search(
        queries,
        use_news=use_news,
        full_content=full_content,
        max_results_per_query=5 if result_mode else 3,
        top_n=10 if result_mode else 6,
        min_score=0.35 if result_mode else 0.5,
    )


async def check_clarification(user_message: str) -> str | None:
    """Geeft verhelderende vragen terug als het verzoek te vaag is, anders None."""
    if is_large_data_request(user_message):
        return build_large_data_scope_message(user_message)

    if is_ambiguous_world_cup_query(user_message):
        return (
            "Welk WK bedoel je precies? Noem de sport of het toernooi, dan kan ik gericht naar "
            "volledige uitslagen en standen zoeken.\n"
            "[[Voetbal | Darts | Hockey | Andere sport]]"
        )

    try:
        response = await acompletion(
            model=await app_settings.get("clarification_model"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"Vandaag is {_TODAY()}. "
                        "Beoordeel of dit verzoek specifiek genoeg is om direct gericht te zoeken en uit te voeren. "
                        "Als het verzoek te vaag of te breed is, stel dan 1 tot 3 korte verhelderende vragen "
                        "met meerkeuzeopties of ja/nee-opties zodat de gebruiker snel kan antwoorden. "
                        "Voorbeelden van vage verzoeken: 'alle resultaten', 'maak een overzicht', "
                        "'zoek alles op', 'print de standen'. "
                        "Als het verzoek voldoende specifiek is, antwoord dan ALLEEN met het woord: OK"
                    ),
                },
                {"role": "user", "content": user_message},
            ],
            max_tokens=200,
            temperature=0,
        )
        answer = response.choices[0].message.content.strip()
        return None if answer.upper() == "OK" else answer
    except Exception as e:
        logger.warning("clarification_check_failed", error=str(e))
        return None


async def extract_full_content(urls: list[str]) -> dict[str, str]:
    """Haalt volledige paginatekst op via Tavily extract voor de gegeven URLs."""
    if not settings.tavily_api_key or not urls:
        return {}
    try:
        from tavily import AsyncTavilyClient
        client = AsyncTavilyClient(api_key=settings.tavily_api_key)
        # Tavily extract accepteert max 20 URLs per call
        result = await client.extract(urls=urls[:20])
        extracted = {}
        for r in result.get("results", []):
            raw = r.get("raw_content", "")
            if raw:
                # Verwijder markdown-link-spam van navigatie-elementen
                cleaned = re.sub(r"\[!?[^\]]{0,60}\]\([^)]{0,200}\)", "", raw)
                cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
                extracted[r["url"]] = cleaned
        logger.info("extract_done", requested=len(urls), extracted=len(extracted))
        return extracted
    except Exception as e:
        logger.warning("extract_full_content_failed", error=str(e))
        return {}
