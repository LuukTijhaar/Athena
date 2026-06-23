from litellm import acompletion
from litellm.utils import completion_cost, cost_per_token

from logger import logger
from models.chat import ChatResponse, Message


async def chat_completion(
    messages: list,
    model: str,
    user_id: str,
) -> ChatResponse:
    response = await acompletion(
        model=model,
        messages=messages,
        metadata={"user_id": user_id},
    )

    choice = response.choices[0]
    usage = response.usage
    cost = completion_cost(completion_response=response)

    logger.info(
        "llm_call",
        user_id=user_id,
        model=model,
        input_tokens=usage.prompt_tokens,
        output_tokens=usage.completion_tokens,
        cost_usd=cost,
    )

    return ChatResponse(
        message=Message(role="assistant", content=choice.message.content),
        model=response.model,
        input_tokens=usage.prompt_tokens,
        output_tokens=usage.completion_tokens,
        cost_usd=cost,
    )


async def stream_chat_completion(messages: list, model: str, user_id: str):
    """Async generator: yields {"content": str} chunks, then {"done": True, ...stats}."""
    response = await acompletion(
        model=model,
        messages=messages,
        stream=True,
        stream_options={"include_usage": True},
        metadata={"user_id": user_id},
    )

    input_tokens = 0
    output_tokens = 0
    final_model = model

    async for chunk in response:
        if chunk.choices and chunk.choices[0].delta.content:
            yield {"content": chunk.choices[0].delta.content}
        if chunk.model:
            final_model = chunk.model
        if hasattr(chunk, "usage") and chunk.usage:
            if chunk.usage.prompt_tokens:
                input_tokens = chunk.usage.prompt_tokens
            if chunk.usage.completion_tokens:
                output_tokens = chunk.usage.completion_tokens

    cost = 0.0
    try:
        in_cost, out_cost = cost_per_token(model=final_model, prompt_tokens=input_tokens, completion_tokens=output_tokens)
        cost = in_cost + out_cost
    except Exception:
        pass

    logger.info(
        "llm_stream",
        user_id=user_id,
        model=final_model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost,
    )

    yield {"done": True, "model": final_model, "input_tokens": input_tokens, "output_tokens": output_tokens, "cost_usd": cost}
