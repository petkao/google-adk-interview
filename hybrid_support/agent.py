from typing import Literal

from google.adk import Workflow, Event
from google.adk.agents import LlmAgent
from google.adk.events.event_actions import EventActions
from google.genai import types
from pydantic import BaseModel


class CustomerIntent(BaseModel):

    intent: Literal[
        "refund",
        "replacement",
        "general_support"
    ]

    order_id: str | None = None


intent_agent = LlmAgent(
    name="intent_agent",
    model="gemini-flash-latest",
    instruction="""
    Extract the customer's intent and order ID.

    Supported intents:
    - refund
    - replacement
    - general_support

    If no order ID is provided, return null.

    Do not invent an order ID.
    Do not determine customer eligibility.
    """,
    output_schema=CustomerIntent
)


def validate_and_route(node_input: CustomerIntent):

    print("\n--- Validate and Route ---")
    print("Intent:", node_input.intent)
    print("Order ID:", node_input.order_id)

    if (
        node_input.intent in ["refund", "replacement"]
        and not node_input.order_id
    ):
        route = "missing_order"

    else:
        route = node_input.intent

    print("Routing decision:", route)

    return Event(
        actions=EventActions(route=route),
        output=node_input
    )


def refund_path(node_input: CustomerIntent):

    print("Executing refund_path")

    return f"Refund request for {node_input.order_id}"


def replacement_path(node_input: CustomerIntent):

    print("Executing replacement_path")

    return f"Replacement request for {node_input.order_id}"


def general_support_path(node_input: CustomerIntent):

    print("Executing general_support_path")

    return "General support request received."


def missing_order_path(node_input: CustomerIntent):

    print("Executing missing_order_path")

    return "Please provide your order ID."


root_agent = Workflow(
    name="hybrid_support",
    edges=[
        (
            "START",
            intent_agent,
            validate_and_route
        ),
        (
            validate_and_route,
            {
                "refund": refund_path,
                "replacement": replacement_path,
                "general_support": general_support_path,
                "missing_order": missing_order_path
            }
        )
    ]
)

# poetry run adk web --port 8000