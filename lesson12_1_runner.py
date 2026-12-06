import asyncio

from dotenv import load_dotenv

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


load_dotenv("hybrid_support/.env")

APP_NAME = "support_app"
USER_ID = "customer_001"
SESSION_ID = "session_001"


agent = LlmAgent(
    name="support_agent",
    model="gemini-flash-latest",
    instruction="You are a helpful customer support agent."
)


async def main():

    # 1. Create Session Service
    session_service = InMemorySessionService()

    # 2. Create Session
    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID
    )

    print("Session ID:", session.id)
    print("Initial state:", session.state)

    # 3. Create Runner
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service
    )

    questions = [
        "My name is Peter.",
        "What is my name?",
        "I purchased a laptop yesterday.",
        "What product did I purchase?"
    ]

    for question in questions:

        print("\nUser:", question)

        message = types.Content(
            role="user",
            parts=[types.Part(text=question)]
        )

        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=SESSION_ID,
            new_message=message
        ):

            if event.is_final_response():
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            print("Agent:", part.text)

    # Retrieve the updated session
    session = await session_service.get_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID
    )

    print("\nSession state:", session.state)
    print("Total events:", len(session.events))

    for event in session.events:
        print(event.author, ":", event.content)

if __name__ == "__main__":
    asyncio.run(main())

# poetry run python lesson12_1_runner.py