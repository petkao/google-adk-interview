import asyncio
import time

from dotenv import load_dotenv

from google.adk.agents import LlmAgent
from google.adk.agents.run_config import (
    RunConfig,
    StreamingMode
)
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


load_dotenv("hybrid_support/.env")

APP_NAME = "support_app"
USER_ID = "customer_001"

QUESTION = (
    "Explain the five major benefits of "
    "artificial intelligence in retail. "
    "Use approximately 200 words."
)


agent = LlmAgent(
    name="support_agent",
    model="gemini-flash-latest",
    instruction="You are a helpful AI assistant."
)


async def test_streaming(
    runner,
    session_service,
    session_id,
    streaming_mode
):

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=session_id
    )

    run_config = RunConfig(
        streaming_mode=streaming_mode
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part(text=QUESTION)
        ]
    )

    print("\n" + "=" * 60)
    print("Streaming mode:", streaming_mode)
    print("=" * 60)

    start_time = time.perf_counter()

    first_text_time = None
    event_count = 0
    partial_count = 0

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=session_id,
        new_message=message,
        run_config=run_config
    ):

        event_count += 1

        elapsed = time.perf_counter() - start_time

        if event.partial:
            partial_count += 1

        text = ""

        if event.content and event.content.parts:

            for part in event.content.parts:

                if part.text and not part.thought:
                    text += part.text

        if text and first_text_time is None:
            first_text_time = elapsed

        print(f"\n--- Event {event_count} ---")
        print(f"Elapsed: {elapsed:.3f} seconds")
        print("Author:", event.author)
        print("Partial:", event.partial)
        print("Final response:", event.is_final_response())
        print("Text:", repr(text))

    total_time = time.perf_counter() - start_time

    print("\n--- Execution Summary ---")
    print("Streaming mode:", streaming_mode)
    print("Total events:", event_count)
    print("Partial events:", partial_count)

    if first_text_time is not None:
        print(
            f"Time to first text: "
            f"{first_text_time:.3f} seconds"
        )
    else:
        print("No text received.")

    print(f"Total execution time: {total_time:.3f} seconds")

    session = await session_service.get_session(
    app_name=APP_NAME,
    user_id=USER_ID,
    session_id=session_id
    )

    print("\n--- Session Events ---")

    for event in session.events:
        print("Author:", event.author)
        print("Content:", event.content)


async def main():

    session_service = InMemorySessionService()

    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service
    )

    await test_streaming(
        runner,
        session_service,
        "session_none",
        StreamingMode.NONE
    )

    await test_streaming(
        runner,
        session_service,
        "session_sse",
        StreamingMode.SSE
    )


if __name__ == "__main__":
    asyncio.run(main())

# poetry run python lesson12_6_1_streaming.py
    