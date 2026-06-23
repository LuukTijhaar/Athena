import asyncio
from datetime import date

from litellm import acompletion

from config import settings
from logger import logger

_TODAY = lambda: date.today().strftime("%d %B %Y")  # noqa: E731


async def rewrite_query(user_message: str) -> str:
    """Herschrijft een gebruikersvraag naar een compacte, datumspecifieke zoekopdracht."""
    try:
        response = await acompletion(
            model="gpt-4o-mini",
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


async def generate_sub_queries(user_message: str, n: int = 3) -> tuple[list[str], bool]:
    """Genereert n gerichte sub-zoekopdrachten en bepaalt of nieuws-modus nodig is.

    Returns: (queries, use_news_mode)
    """
    try:
        response = await acompletion(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"Vandaag is {_TODAY()}. "
                        f"Genereer precies {n} verschillende, gerichte zoekopdrachten om een vraag grondig te onderzoeken. "
                        "Maak elke zoekopdracht zo specifiek mogelijk — voeg het jaar toe als de vraag over actuele of lopende gebeurtenissen gaat. "
                        "Onderscheid duidelijk tussen 'lopend toernooi/actuele stand' en 'kwalificaties' of 'voorbereiding'. "
                        "Geef elke zoekopdracht op een aparte regel, dan op de LAATSTE regel: 'NIEUWS: ja' of 'NIEUWS: nee' "
                        "(nieuws=ja als de vraag gaat over actuele/recente gebeurtenissen van de afgelopen weken)."
                    ),
                },
                {"role": "user", "content": user_message},
            ],
            max_tokens=150,
            temperature=0.4,
        )
        lines = [l.strip() for l in response.choices[0].message.content.strip().split("\n") if l.strip()]

        use_news = False
        if lines and lines[-1].upper().startswith("NIEUWS"):
            use_news = "JA" in lines[-1].upper()
            lines = lines[:-1]

        queries = [q.strip("-").strip() for q in lines][:n]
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
) -> list[dict]:
    """Zoekt via Tavily, filtert op score en blokkeert sociale media.

    news_mode=True gebruikt topic='news' met recente artikelen (laatste `days` dagen).
    """
    if not settings.tavily_api_key:
        logger.warning("web_search_skipped", reason="TAVILY_API_KEY not set")
        return []

    try:
        from tavily import AsyncTavilyClient
        client = AsyncTavilyClient(api_key=settings.tavily_api_key)

        kwargs: dict = {"max_results": max_results + 5}
        if news_mode:
            kwargs["topic"] = "news"
            kwargs["days"] = days

        result = await client.search(query, **kwargs)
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
        results.sort(key=lambda x: x["score"], reverse=True)
        logger.info("web_search_done", query=query, news_mode=news_mode, kept=len(results))
        return results[:max_results]
    except Exception as e:
        logger.error("web_search_error", error=str(e))
        return []


async def run_parallel_search(queries: list[str], use_news: bool = False, days: int = 14) -> list[dict]:
    """Voert parallelle zoekopdrachten uit op basis van vooraf gegenereerde queries."""
    results_per_query = await asyncio.gather(
        *[web_search(q, max_results=3, min_score=0.5, news_mode=use_news, days=days) for q in queries],
        return_exceptions=True,
    )
    seen_urls: set[str] = set()
    all_results: list[dict] = []
    for results in results_per_query:
        if isinstance(results, Exception):
            continue
        for r in results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                all_results.append(r)
    all_results.sort(key=lambda x: x.get("score", 0), reverse=True)
    top = all_results[:6]
    logger.info("deep_search_done", total_sources=len(top))
    return top


async def deep_search(user_message: str, n_queries: int = 3) -> list[dict]:
    """Convenience wrapper voor niet-streaming gebruik."""
    queries, use_news = await generate_sub_queries(user_message, n=n_queries)
    return await run_parallel_search(queries, use_news=use_news)
