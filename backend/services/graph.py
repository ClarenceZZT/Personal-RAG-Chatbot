"""LangGraph RAG workflow.

Graph structure:
    START  -->  retrieve  -->  generate  -->  END

- **retrieve**: queries the selected knowledge base (skipped when no KB is
  selected).
- **generate**: builds a prompt with the retrieved context (if any), the
  user question, and an optional image, then streams the LLM response.
"""

from __future__ import annotations

import logging
from typing import AsyncIterator, Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from backend.services.knowledge_base import query_knowledge_base
from backend.services.llm import get_chat_model

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# State schema
# ------------------------------------------------------------------

class GraphState(TypedDict):
    """State that flows through the graph."""
    question: str
    image: Optional[str]           # base64-encoded image (or None)
    kb_name: Optional[str]         # knowledge-base collection name
    model_provider: str            # "openai" | "qwen"
    model_name: str                # e.g. "gpt-4o-mini"
    retrieved_context: str         # concatenated context from KB
    answer: str                    # final generated answer


# ------------------------------------------------------------------
# Node implementations
# ------------------------------------------------------------------

def retrieve(state: GraphState) -> dict:
    """Retrieve relevant context from the knowledge base."""
    kb_name = state.get("kb_name")
    question = state["question"]

    if not kb_name:
        logger.info("No knowledge base selected, skipping retrieval")
        return {"retrieved_context": ""}

    logger.info("Retrieving context from KB '%s' for question: '%s'", kb_name, question[:80])
    try:
        docs = query_knowledge_base(kb_name, question, n_results=5)
        context = "\n\n---\n\n".join(d.page_content for d in docs)
        logger.info(
            "Retrieved %d documents from KB '%s', total context length=%d chars",
            len(docs),
            kb_name,
            len(context),
        )
    except Exception as exc:
        logger.error("Error retrieving from KB '%s': %s", kb_name, exc, exc_info=True)
        context = ""

    return {"retrieved_context": context}


def generate(state: GraphState) -> dict:
    """Generate answer using LLM (non-streaming -- for the compiled graph).

    Streaming is handled separately via ``astream_answer``.
    """
    logger.info(
        "Generating answer: provider=%s, model=%s",
        state["model_provider"],
        state["model_name"],
    )
    llm = get_chat_model(
        state["model_provider"],
        state["model_name"],
        streaming=False,
    )

    messages = _build_messages(state)
    logger.debug("Sending %d messages to LLM", len(messages))
    response = llm.invoke(messages)
    logger.info("LLM response received, length=%d chars", len(response.content))
    return {"answer": response.content}


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _build_messages(state: GraphState) -> list:
    """Construct the message list for the LLM."""
    messages: list = []

    # System prompt
    system_text = (
        "你是一个专业的AI助手，能够回答任何领域的问题。"
        "请基于提供的上下文信息来回答用户的问题。"
        "如果上下文中没有相关信息，请基于你的知识回答，并说明这不是来自知识库的内容。"
        "请用中文回答。"
    )
    messages.append(SystemMessage(content=system_text))

    # Retrieved context
    context = state.get("retrieved_context", "")
    if context:
        logger.debug("Including retrieved context (%d chars) in messages", len(context))
        messages.append(
            SystemMessage(
                content=f"以下是从知识库中检索到的相关内容：\n\n{context}"
            )
        )

    # User message (optionally multimodal)
    image = state.get("image")
    if image:
        logger.info("Including image in user message (base64 length=%d)", len(image))
        content_parts: list[dict] = [
            {"type": "text", "text": state["question"]},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{image}"},
            },
        ]
        messages.append(HumanMessage(content=content_parts))
    else:
        messages.append(HumanMessage(content=state["question"]))

    logger.debug("Built %d messages for LLM", len(messages))
    return messages


# ------------------------------------------------------------------
# Build the compiled graph
# ------------------------------------------------------------------

def _build_graph() -> StateGraph:
    workflow = StateGraph(GraphState)
    workflow.add_node("retrieve", retrieve)
    workflow.add_node("generate", generate)

    workflow.set_entry_point("retrieve")
    workflow.add_edge("retrieve", "generate")
    workflow.add_edge("generate", END)

    return workflow


graph = _build_graph().compile()
logger.info("LangGraph RAG workflow compiled: retrieve -> generate -> END")


# ------------------------------------------------------------------
# Streaming helper (used by the chat API)
# ------------------------------------------------------------------

async def astream_answer(state: GraphState) -> AsyncIterator[str]:
    """Run retrieval, then stream the LLM answer token-by-token.

    This bypasses the compiled graph's ``generate`` node and instead
    calls the LLM in streaming mode so that FastAPI can forward tokens
    via SSE.
    """
    logger.info(
        "astream_answer started: question='%s', kb=%s, model=%s/%s",
        state["question"][:80],
        state.get("kb_name"),
        state["model_provider"],
        state["model_name"],
    )

    # Step 1: retrieve
    retrieve_result = retrieve(state)
    state = {**state, **retrieve_result}

    # Step 2: stream generation
    llm = get_chat_model(
        state["model_provider"],
        state["model_name"],
        streaming=True,
    )

    messages = _build_messages(state)
    logger.info("Starting LLM streaming generation")

    token_count = 0
    async for chunk in llm.astream(messages):
        if chunk.content:
            token_count += 1
            yield chunk.content

    logger.info("Streaming complete, yielded %d token chunks", token_count)
