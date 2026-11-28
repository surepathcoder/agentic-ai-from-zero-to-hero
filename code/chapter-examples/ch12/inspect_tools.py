"""Chapter 12 - See what the model sees, and call tools directly.

Runs offline: no API key needed.
"""

import json

from northwind_tools import TOOLS, get_order_status, search_policies

# region inspect
for t in TOOLS:
    print(f"name: {t.name}")
    print(f"description: {t.description}")
    print(f"args: {json.dumps(t.args)}\n")
# endregion

# region invoke
# A tool is still callable from your own code, with a dict of arguments.
print(get_order_status.invoke({"order_id": "ORD-1001"}))
print(get_order_status.invoke({"order_id": "ORD-9999"}))
print(search_policies.invoke({"topic": "warranty"}))
# endregion
