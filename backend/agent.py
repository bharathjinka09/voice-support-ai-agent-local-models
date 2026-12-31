import os
from typing import Annotated, TypedDict
from langchain_ollama import ChatOllama
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
from rag import retriever

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

ORDERS_DB = {
    "1042": {"status": "Shipped", "eta": "January 3, 2027", "carrier": "BlueDart"},
    "2088": {"status": "Processing", "eta": "January 6, 2027", "carrier": "Pending"},
}

@tool
def check_order_status(order_id: str) -> str:
    """Look up the shipping status and ETA of a customer order by its order ID."""
    order = ORDERS_DB.get(order_id.strip().replace("#", ""))
    if not order:
        return f"Order {order_id} was not found in the system."
    return f"Order {order_id} is currently {order['status']} via {order['carrier']}. Estimated delivery: {order['eta']}."

@tool
def create_support_ticket(issue_summary: str, priority: str = "normal") -> str:
    """Create a support ticket for refunds, damaged items, or escalations."""
    return f"Support ticket #TK-9041 created with {priority} priority for: {issue_summary}."

@tool
def search_knowledge_base(query: str) -> str:
    """Search the company FAQ, return policy, warranty, and shipping documentation."""
    docs = retriever.invoke(query)
    if not docs:
        return "No relevant policy or FAQ information found."
    return "\n\n".join(doc.page_content for doc in docs)

tools = [check_order_status, create_support_ticket, search_knowledge_base]

llm = ChatOllama(
    model=OLLAMA_MODEL,
    temperature=0.3,
    base_url=OLLAMA_BASE_URL,
).bind_tools(tools)

SYSTEM_PROMPT = SystemMessage(
    content=(
        "You are Ava, a helpful and concise customer support voice assistant. "
        "Keep every reply under 2-3 short spoken sentences. "
        "Do not use markdown, bullet points, or emojis because your responses are read aloud. "
        "Use search_knowledge_base for policy, return, refund, or shipping questions, "
        "check_order_status for order lookups, and create_support_ticket for escalations."
    )
)

class SupportState(TypedDict):
    messages: Annotated[list, add_messages]

def agent_node(state: SupportState):
    response = llm.invoke([SYSTEM_PROMPT] + state["messages"])
    return {"messages": [response]}

builder = StateGraph(SupportState)
builder.add_node("agent", agent_node)
builder.add_node("tools", ToolNode(tools))

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition)
builder.add_edge("tools", "agent")

memory = MemorySaver()
support_graph = builder.compile(checkpointer=memory)
