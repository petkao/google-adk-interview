from google.adk import Event
import inspect

print("=== Event.create Signature ===")
print(inspect.signature(Event.create))

print("\n=== Event.create Documentation ===")
print(inspect.getdoc(Event.create))

print("\n=== Event.create Source Code ===")
print(inspect.getsource(Event.create))

# poetry run python lesson3_event_inspection.py