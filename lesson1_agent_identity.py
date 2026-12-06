from google.adk import Agent
from google.adk.agents import LlmAgent

print("Agent:", Agent)
print("LlmAgent:", LlmAgent)

print("Same class:", Agent is LlmAgent)

from google.adk.agents import BaseAgent
from google.adk.workflow import BaseNode
from google.adk import Workflow

print(
    "LlmAgent inherits BaseAgent:",
    issubclass(LlmAgent, BaseAgent)
)

print(
    "BaseAgent inherits BaseNode:",
    issubclass(BaseAgent, BaseNode)
)

print(
    "Workflow inherits BaseNode:",
    issubclass(Workflow, BaseNode)
)

# poetry run python lesson1_agent_identity.py