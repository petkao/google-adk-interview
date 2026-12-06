import asyncio

from dotenv import load_dotenv

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai import types


load_dotenv("hybrid_support/.env")

APP_NAME = "support_app"
USER_ID = "customer_001"
SESSION_ID = "session_001"


# 1. Define tool
def save_customer_name(
    name: str,
    tool_context: ToolContext
) -> dict:

    print("Executing save_customer_name")

    tool_context.state["customer_name"] = name

    print("State updated:", name)

    return {
        "status": "success",
        "customer_name": name
    }


# 2. Define agent
agent = LlmAgent(
    name="support_agent",
    model="gemini-flash-latest",
    instruction="""
    You are a customer support agent.
    Whenever the customer provides their name,
    call save_customer_name to store it.
    """,
    tools=[save_customer_name]
)


async def main():

    # 3. Create session
    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID
    )

    # 4. Create Runner
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service
    )

    # 5. Create message
    message = types.Content(
        role="user",
        parts=[types.Part(text="My name is Peter.")]
    )

    # 6. Execute agent
    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=message
    ):

        print("\nEvent author:", event.author)

        print("Tool calls:", event.get_function_calls())

        print("Tool responses:",
              event.get_function_responses())

        print("State delta:", event.actions.state_delta)

    # 7. Retrieve updated session
    session = await session_service.get_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID
    )

    print("\nFinal session state:", session.state)


if __name__ == "__main__":
    asyncio.run(main())

# poetry run python lesson12_3_context.py