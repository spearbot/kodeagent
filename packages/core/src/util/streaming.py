from typing import AsyncGenerator, Callable
from ollama import AsyncClient


async def stream_model_response(
    client: AsyncClient,
    model: str,
    prompt: str,
    on_token: Callable[[str], None] | None = None,
    **kwargs
) -> AsyncGenerator[str, None]:
    full_response = ""

    async for chunk in await client.generate(
        model=model,
        prompt=prompt,
        stream=True,
        **kwargs
    ):
        token = chunk['response']
        full_response += token

        if on_token:
            on_token(token)

        yield token
