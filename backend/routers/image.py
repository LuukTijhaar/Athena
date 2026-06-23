from fastapi import APIRouter, Depends, HTTPException
from litellm import acompletion, aimage_generation, BadRequestError, AuthenticationError
from pydantic import BaseModel

from auth import get_current_user
from logger import logger
from models.user import User

router = APIRouter(prefix="/image", tags=["image"])


class ImageRequest(BaseModel):
    prompt: str
    size: str = "1024x1024"
    model: str = "gpt-image-1"
    context_messages: list[dict] | None = None  # recente gespreksgeschiedenis


class ImageResponse(BaseModel):
    url: str
    prompt: str
    revised_prompt: str
    model: str


async def _build_image_prompt(prompt: str, context_messages: list[dict] | None) -> str:
    """Herschrijft een vage gebruikersopdracht naar een concrete beeldprompt via context."""
    if not context_messages:
        return prompt

    # Bouw context op uit de laatste berichten (max 6, exclusief laatste user bericht)
    recent = context_messages[-7:-1] if len(context_messages) > 1 else []
    if not recent:
        return prompt

    context_text = "\n".join(
        f"{'Gebruiker' if m['role'] == 'user' else 'Assistent'}: {m['content'][:300]}"
        for m in recent
        if m.get("role") in ("user", "assistant")
    )

    try:
        response = await acompletion(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Jij schrijft beeldprompts voor een AI-afbeeldingsgenerator. "
                        "Gegeven een gesprekscontext en een verzoek, schrijf je een concrete, beschrijvende Engelse prompt "
                        "die het bedoelde onderwerp visueel goed weergeeft. "
                        "Geef alleen de beeldprompt terug, geen uitleg. Max 200 tekens."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Gesprekscontext:\n{context_text}\n\nVerzoek: {prompt}",
                },
            ],
            max_tokens=80,
            temperature=0.3,
        )
        revised = response.choices[0].message.content.strip().strip('"')
        logger.info("image_prompt_rewrite", original=prompt, revised=revised)
        return revised
    except Exception as e:
        logger.warning("image_prompt_rewrite_failed", error=str(e))
        return prompt


@router.post("", response_model=ImageResponse)
async def generate_image(
    body: ImageRequest,
    user: User = Depends(get_current_user),
) -> ImageResponse:
    final_prompt = await _build_image_prompt(body.prompt, body.context_messages)

    try:
        response = await aimage_generation(
            model=body.model,
            prompt=final_prompt,
            n=1,
            size=body.size,
        )
    except BadRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail="Ongeldige API key voor dit model.") from exc
    except Exception as exc:
        logger.warning("image_failed", reason=str(exc))
        raise HTTPException(status_code=502, detail=f"Afbeelding genereren mislukt: {exc}") from exc

    item = response.data[0]
    url = item.url or f"data:image/png;base64,{item.b64_json}"

    logger.info("image_generated", user_id=user.email, model=body.model, prompt=final_prompt[:80])
    return ImageResponse(url=url, prompt=body.prompt, revised_prompt=final_prompt, model=body.model)
