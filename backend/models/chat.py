from pydantic import BaseModel


class Message(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    model: str
    use_rag: bool = False
    rag_collection: str = "BindKennisbank"
    attachment_text: str | None = None
    attachment_name: str | None = None
    attachment_image: str | None = None  # base64
    attachment_mime: str | None = None   # image/jpeg etc.
    project_id: str | None = None
    gpt_id: str | None = None
    use_web_search: bool = False
    deep_search: bool = False
    use_code_interpreter: bool = False


class ChatResponse(BaseModel):
    message: Message
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
