import asyncio

from dotenv import load_dotenv

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.memory import InMemoryMemoryService
from google.adk.tools import load_memory
from google.genai import types


load_dotenv("hybrid_support/.env")

APP_NAME = "support_app"
USER_ID = "customer_001"


agent = LlmAgent(
    name="support_agent",
    model="gemini-flash-latest",
    instruction="""
    You are a customer support agent.
    Use the load_memory tool when asked about
    information from previous conversations.
    Do not invent customer information.
    """,
    tools=[load_memory]
)


async def main():

    # 1. Create services
    session_service = InMemorySessionService()
    memory_service = InMemoryMemoryService()

    # 2. Create Runner
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service,
        memory_service=memory_service
    )

    # 3. Create first session
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="session_001"
    )

    # 4. First conversation
    await ask(
        runner,
        "session_001",
        "My name is Peter. I purchased a Dell laptop."
    )

    # 5. Retrieve completed session
    session = await session_service.get_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="session_001"
    )

    # 6. Add session to Memory Service
    await memory_service.add_session_to_memory(
        session
    )

    print("\nSession added to memory.")

    # 7. Create a different session
    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="session_002"
    )

    # 8. Retrieve information from previous session
    await ask(
        runner,
        "session_002",
        "What laptop did I purchase?"
    )


async def ask(runner, session_id, question):

    print("\nSession:", session_id)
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

        if event.get_function_calls():
            print("Tool calls:",
                  event.get_function_calls())

        if event.is_final_response():
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        print("Agent:", part.text)


if __name__ == "__main__":
    asyncio.run(main())