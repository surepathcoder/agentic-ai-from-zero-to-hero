"""The tools the web app adds to the book's four.

Same rule as the book: business rules live in code. The model chooses
which tool to call; these functions decide what is allowed.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

from support_web.tools.account import make_account_tools
from support_web.tools.care import make_care_tools
from support_web.tools.orders import make_order_tools
from support_web.tools.web import make_web_tools


def make_extra_tools(
    db_path: Path, today: Callable[[], date] = date.today, web_tools=None
):
    return (
        make_order_tools(db_path, today)
        + make_care_tools(db_path, today)
        + make_account_tools(db_path)
        + (make_web_tools() if web_tools is None else web_tools)
    )
