"""Appendix A - Python essentials for agent builders.

Run it:  uv run python chapter-examples/appendix-a/python_essentials.py
Each region below matches a section of Appendix A.
"""

import json
from pathlib import Path

# region values
# Variables hold values. Python works out the type for you.
store_name = "Northwind Gadgets"  # str (text)
max_steps = 8  # int (whole number)
price = 19.99  # float (decimal number)
in_stock = True  # bool (True or False)
tracking = None  # None means "no value"

print(store_name, max_steps, price, in_stock, tracking)
# endregion

# region strings
order_id = "  ord-1001 "
clean_id = order_id.strip().upper()  # Remove spaces, make uppercase.
print(clean_id)

# An f-string puts values inside text. Note the f before the quote.
print(f"Order {clean_id} costs ${price:.2f}")

# Triple quotes make a multi-line string, often used for prompts.
instructions = """You are a support assistant.
Never guess."""
print(instructions.splitlines())
# endregion

# region lists
# A list is an ordered collection. Indexes start at 0.
tools = ["get_order_status", "search_policies"]
tools.append("get_tracking_events")  # Add to the end.
print(tools[0], tools[-1], len(tools))  # First, last, count.

for tool_name in tools:  # Loop over every item.
    print("-", tool_name)
# endregion

# region dicts
# A dict maps keys to values, like a small lookup table.
order = {"order_id": "ORD-1001", "status": "in_transit"}
print(order["status"])  # Read a value by key.
order["carrier"] = "FastShip"  # Add or change a key.
print(order.get("eta"))  # .get returns None if the key is missing.
print(order.get("eta", "unknown"))  # ...or a default you choose.

for key, value in order.items():
    print(f"{key} = {value}")
# endregion


# region functions
# A function is a named, reusable block of code.
# The ": str" and "-> dict" parts are type hints: they document types.
def get_order_status(order_id: str, verbose: bool = False) -> dict:
    """Return a fake order status."""
    if verbose:
        print(f"Looking up {order_id}...")
    return {"order_id": order_id, "status": "shipped"}


print(get_order_status("ORD-1001"))
print(get_order_status("ORD-1002", verbose=True))  # Keyword argument.

# ** unpacks a dict into keyword arguments. Agents use this to call
# a tool with the arguments the model chose.
args = {"order_id": "ORD-1003"}
print(get_order_status(**args))
# endregion

# region conditions
status = "in_transit"
if status == "delivered":
    print("Arrived")
elif status in {"in_transit", "processing"}:  # Is it in this set?
    print("On its way")
else:
    print("Unknown status")

# A while loop repeats while a condition is true.
attempt = 1
while attempt <= 3:
    print("attempt", attempt)
    attempt += 1
# endregion

# region comprehensions
# A list comprehension builds a list from a loop in one line.
words = ["returns", "shipping", "warranty"]
upper_words = [w.upper() for w in words]
short_words = [w for w in words if len(w) <= 7]
print(upper_words, short_words)
print(", ".join(words))  # Join a list of strings into one string.
# endregion

# region errors
# try/except catches errors so your program can keep going.
orders = {"ORD-1001": "shipped"}
try:
    print(orders["ORD-9999"])
except KeyError as error:
    print(f"Not found: {error}")

try:
    int("forty-two")
except ValueError as error:
    print(f"{type(error).__name__}: {error}")
# endregion


# region classes
# A class bundles data (attributes) with functions (methods).
class Conversation:
    def __init__(self, customer: str):
        # __init__ runs when you create an object. self is that object.
        self.customer = customer
        self.messages: list[str] = []

    def add(self, text: str) -> None:
        self.messages.append(text)

    def count(self) -> int:
        return len(self.messages)


chat = Conversation("Alex")  # Create an object (an "instance").
chat.add("Hi!")
chat.add("Where is my order?")
print(chat.customer, chat.count())
# endregion

# region json_files
# JSON converts between Python data and text. Path handles files.
data = {"facts": ["Name is Alex"], "count": 1}
text = json.dumps(data)  # Python -> JSON text
print(text)
print(json.loads(text)["facts"])  # JSON text -> Python

path = Path("example_memory.json")
path.write_text(json.dumps(data, indent=2), encoding="utf-8")
print(path.exists(), json.loads(path.read_text(encoding="utf-8")))
path.unlink()  # Delete the file again.
# endregion

# region walrus
# The walrus operator := assigns and tests in one step.
answers = iter(["hello", "quit"])  # Pretend these were typed.
while (text := next(answers)) != "quit":
    print("You typed:", text)
# endregion

# region async
import asyncio  # noqa: E402  (kept here so the section stands alone)
import time  # noqa: E402


async def fetch(name: str, seconds: float) -> str:
    # await pauses this function so others can run while it waits.
    await asyncio.sleep(seconds)  # Stands in for a slow API call.
    return f"{name} done"


async def main() -> None:
    start = time.perf_counter()
    # gather runs both "calls" at the same time.
    results = await asyncio.gather(fetch("orders", 1), fetch("tracking", 1))
    print(results, f"in {time.perf_counter() - start:.1f}s")


asyncio.run(main())  # Start the async world from normal code.
# endregion
