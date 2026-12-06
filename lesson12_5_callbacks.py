import asyncio

from dotenv import load_dotenv

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


load_dotenv("hybrid_support/.env")

APP_NAME = "support_app"
USER_ID = "customer_001"
SESSION_ID = "session_001"


# 1. Before agent callback
def before_agent(callback_context: CallbackContext):

    print("[Callback] Before agent")
    print("Agent:", callback_context.agent_name)

    return None


# 2. Before model callback
def before_model(
    callback_context: CallbackContext,
    llm_request: LlmRequest
):

    print("[Callback] Before model")
    print("Model:", llm_request.model)

    return None


# 3. After model callback
def after_model(
    callback_context: CallbackContext,
    llm_response: LlmResponse
):

    print("[Callback] After model")

    return None


# 4. After agent callback
def after_agent(callback_context: CallbackContext):

    print("[Callback] After agent")

    return None


# 5. Register callbacks
agent = LlmAgent(
    name="support_agent",
    model="gemini-flash-latest",
    instruction="You are a helpful support agent.",

    before_agent_callback=before_agent,
    before_model_callback=before_model,
    after_model_callback=after_model,
    after_agent_callback=after_agent
)


async def main():

    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID
    )

    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service
    )

    message = types.Content(
        role="user",
        parts=[types.Part(text="Hello. My name is Peter.")]
    )

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=message
    ):

        print("\n--- EVENT RECEIVED ---")

        print("Event type:", type(event))

        print("Author:", event.author)

        print("Function calls:", event.get_function_calls())

        print("Function responses:", event.get_function_responses())

        print("Is final response:", event.is_final_response())

        print("Content:", event.content)

        print("State delta:", event.actions.state_delta)


if __name__ == "__main__":
    asyncio.run(main())

# poetry run python lesson12_5_callbacks.py