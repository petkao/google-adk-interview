from google.adk import Workflow, Event
from google.adk.events.event_actions import EventActions
from google.genai import types
from pydantic import BaseModel

from support_agent.tools import ORDERS


class OrderResult(BaseModel):
    order_id: str
    found: bool
    eligible: bool = False
    reason: str = ""
    days_since_delivery: int = 0


def lookup_order(node_input: str) -> OrderResult:

    print("Node 1: lookup_order")

    order_id = node_input.strip().upper()
    order = ORDERS.get(order_id)

    if order is None:
        return OrderResult(
            order_id=order_id,
            found=False,
            reason="Order not found"
        )

    return OrderResult(
        order_id=order_id,
        found=True,
        days_since_delivery=order["days_since_delivery"]
    )


def check_eligibility(node_input: OrderResult):

    print("Node 2: check_eligibility")

    if not node_input.found:
        node_input.eligible = False

    elif node_input.days_since_delivery <= 30:
        node_input.eligible = True
        node_input.reason = "Within replacement window"

    else:
        node_input.eligible = False
        node_input.reason = "Replacement window expired"

    route = (
        "eligible"
        if node_input.eligible
        else "ineligible"
    )

    print(f"Routing decision: {route}")

    return Event(
        actions=EventActions(
            route=route
        ),
        output=node_input
    )


def replacement_path(node_input: OrderResult):

    print("Node 3A: replacement_path")

    return Event(
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    text=f"Order {node_input.order_id} "
                         "is eligible for replacement."
                )
            ]
        )
    )


def rejection_path(node_input: OrderResult):

    print("Node 3B: rejection_path")

    return Event(
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    text=f"Order {node_input.order_id}: "
                         f"{node_input.reason}"
                )
            ]
        )
    )


root_agent = Workflow(
    name="support_workflow",
    edges=[
        (
            "START",
            lookup_order,
            check_eligibility
        ),
        (
            check_eligibility,
            {
                "eligible": replacement_path,
                "ineligible": rejection_path
            }
        )
    ]
)

# poetry run adk web --port 8000