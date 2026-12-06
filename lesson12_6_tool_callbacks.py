import asyncio

from dotenv import load_dotenv

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import BaseTool, ToolContext
from google.genai import types


load_dotenv("hybrid_support/.env")

APP_NAME = "support_app"
USER_ID = "customer_001"

REFUND_LIMIT = 100


# 1. Business tool
def issue_refund(
    order_id: str,
    amount: float
) -> dict:

    """Issue a simulated refund for an order."""

    print("[Tool] Executing issue_refund")
    print("Order ID:", order_id)
    print("Amount:", amount)

    return {
        "status": "success",
        "order_id": order_id,
        "amount": amount
    }


# 2. Before-tool callback
def before_tool(
    tool: BaseTool,
    args: dict,
    tool_context: ToolContext
) -> dict | None:

    print("\n[Callback] Before tool")
    print("Tool name:", tool.name)
    print("Arguments:", args)

    if tool.name == "issue_refund":

        amount = args.get("amount")

        if not isinstance(amount, (int, float)) or amount <= 0:

            print("[Policy] Invalid amount")

            return {
                "status": "rejected",
                "reason": "Invalid refund amount"
            }

        if amount > REFUND_LIMIT:

            print("[Policy] Refund blocked")

            return {
                "status": "approval_required",
                "reason": "Refund exceeds $100 limit"
            }

    print("[Policy] Tool execution allowed")

    return None


# 3. After-tool callback
def after_tool(
    tool: BaseTool,
    args: dict,
    tool_context: ToolContext,
    tool_response: dict
) -> dict | None:

    print("\n[Callback] After tool")
    print("Tool name:", tool.name)
    print("Tool response:", tool_response)

    return None


# 4. Register agent and callbacks
agent = LlmAgent(
    name="support_agent",
    model="gemini-flash-latest",
    instruction="""
    You are a customer support agent.

    When the customer requests a refund
    and provides an order ID and amount,
    call issue_refund.

    Report the actual tool result.

    Never claim a refund succeeded
    unless the tool returns success.
    """,
    tools=[issue_refund],
    before_tool_callback=before_tool,
    after_tool_callback=after_tool
)


# 5. Main program
async def main():

    session_service = InMemorySessionService()

    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service
    )

    questions = [
        "Refund $50 for order ORD-1001.",
        "Refund $250 for order ORD-1002."
    ]

    for index, question in enumerate(questions):

        session_id = f"session_{index + 1}"

        await session_service.create_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id=session_id
        )

        print("\n" + "=" * 50)
        print("User:", question)

        message = types.Content(
            role="user",
            parts=[types.Part(text=question)]
        )

        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=message
        ):

            if event.is_final_response():
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            print("Agent:", part.text)


if __name__ == "__main__":
    asyncio.run(main())

# poetry run python lesson12_6_tool_callbacks.py