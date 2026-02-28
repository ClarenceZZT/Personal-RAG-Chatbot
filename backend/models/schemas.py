from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


# -------- Knowledge Base --------

class KnowledgeBaseCreate(BaseModel):
    """Request body for creating a knowledge base.

    ``name`` is a free-form display name (supports any language / spaces).
    The service layer maps it to a ChromaDB-compatible internal identifier.
    """
    name: str = Field(..., min_length=1, max_length=200, description="知识库名称（支持中文、空格等任意字符）")
    embedding_provider: str = Field(..., description="Embedding 提供者: openai / qwen")
    embedding_model: str = Field(..., description="Embedding 模型名称")


class KnowledgeBaseInfo(BaseModel):
    """Response model for a knowledge base."""
    name: str
    embedding_provider: str
    embedding_model: str
    document_count: int = 0


class DocumentInfo(BaseModel):
    """Response model for a document in a knowledge base."""
    filename: str
    page_range: Optional[str] = None
    chunk_count: int = 0


# -------- Chat --------

class ChatRequest(BaseModel):
    """Request body for chat."""
    message: str = Field(..., description="用户消息内容")
    image: Optional[str] = Field(None, description="Base64 编码的图片数据")
    kb_name: Optional[str] = Field(None, description="知识库名称（可选）")
    model_provider: str = Field("openai", description="模型提供者: openai / qwen")
    model_name: str = Field("gpt-4o-mini", description="模型名称")


# -------- Models --------

class ProviderModels(BaseModel):
    """Available models for one provider."""
    chat: list[str]
    embedding: list[str]


class AvailableModelsResponse(BaseModel):
    """Response listing all available models, keyed by provider name."""
    model_config = {"extra": "allow"}

    openai: ProviderModels
    qwen: ProviderModels
    gemini: ProviderModels
