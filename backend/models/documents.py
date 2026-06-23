from pydantic import BaseModel


class DocumentChunk(BaseModel):
    content: str
    source: str
    score: float


class SearchRequest(BaseModel):
    query: str
    collection: str = "BindKennisbank"
    limit: int = 5


class SearchResponse(BaseModel):
    results: list[DocumentChunk]


class IngestRequest(BaseModel):
    file_id: str  # OneDrive file ID via Graph API
    collection: str = "BindKennisbank"


class IngestResponse(BaseModel):
    chunks_indexed: int
    source: str


class UploadResponse(BaseModel):
    chunks_indexed: int
    source: str
    collection: str
