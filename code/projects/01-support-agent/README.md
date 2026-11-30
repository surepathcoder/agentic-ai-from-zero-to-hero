# Project 1: Nova, the AI Support Agent

**Nova** is an AI support agent for a pretend online shop called **Northwind Gadgets**. Customers chat with Nova in the browser, and Nova **fixes their problems**, not just answers questions.

> *"My charger still hasn't arrived."*
>
> Nova finds the order, sees the package has been stuck for 8 days, and offers to open an investigation and refund the shipping cost. The customer clicks **Approve**, and Nova does both and emails a summary.

![Nova asks before it acts](docs/screenshots/04-approval.png)

## What Nova can do

- 📦 **Track orders**: shows every carrier scan and spots late or stuck packages
- 🔁 **Returns and warranty**: checks the shop's rules, then creates the return number
- 💸 **Credits and price match**: refunds shipping on late orders, submits price matches
- ✏️ **Change orders**: cancels within 1 hour, changes the address before shipping
- 🌐 **Search the web**: answers questions like *"Will this charger work with my MacBook?"* and shows its sources
- 🛍️ **Recommend products**: knows prices, stock, and what works with what
- 📞 **Bring in a person**: creates tickets, books callbacks, emails summaries
- 🧠 **Remember you**: saves your preferences, and you can delete them anytime

**Nova always asks first.** Anything that changes an order or money shows an **Approve / Decline** button. Nothing happens until you click.

## See it in action

| | |
|---|---|
| ![Start screen](docs/screenshots/02-welcome.png) **Start screen:** pick a problem or type your own | ![Stuck package](docs/screenshots/03-stuck-package.png) **Tracking:** Nova finds a stuck package |
| ![Problem solved](docs/screenshots/05-credit-and-investigation.png) **Solved:** investigation opened, $5.99 refunded, email sent | ![Web research](docs/screenshots/06-web-research.png) **Web research:** answer with checked sources |
| ![Product advice](docs/screenshots/07-product-advice.png) **Products:** out of stock? Nova suggests others | ![Return label](docs/screenshots/08-return-label.png) **Returns:** return number and shipping address |
| ![Staff tickets](docs/screenshots/09-staff-tickets.png) **Staff desk:** tickets and the full chat behind them | ![Agent activity](docs/screenshots/10-staff-activity.png) **Staff desk:** everything Nova did for customers |

These are real screenshots. All the customers and orders are made up.

## Try it in 3 steps

**1. Set up once.** Follow the [main README](../../../README.md) to install `uv` and add your free API keys to `code/.env`. You need a Gemini key; a Groq key is optional but recommended, because Nova switches to Groq when Gemini is busy.

**2. Start Nova:**

```bash
cd code/projects/01-support-agent
uv run python -m support_web
```

**3. Open <http://localhost:8000>** and click a demo account:

| Who | Email | Password |
|---|---|---|
| 🙋 Customer: Alex | `alex.morgan@example.com` | `northwind-demo` |
| 🧑‍💼 Support staff: Sam | `support@example.com` | `staff-demo` |

To stop, press `Ctrl+C`. To start over with fresh demo data, run `uv run python -m support_web.seed --reset`.

**Want to see the tools at work?** Run `uv run python -m support_web.demo`. It plays two conversations in the terminal and prints every step, every tool result, and every approval. Chapter 38 of the book walks through this output.

### Things to ask Nova (as Alex)

| Type this | What Nova does |
|---|---|
| *My charger order still hasn't arrived. What's going on?* | Tracks it, finds it stuck, offers an investigation and a refund |
| *Can I return the charger from ORD-1002? It works fine.* | Checks the rules, creates a return number after you approve |
| *My ORD-1005 earbuds work but I don't like them. Can I return them?* | Says no: opened earbuds can't be returned (hygiene rule) |
| *Will the VoltMax 65W charger fast-charge a MacBook Air M2?* | Searches the web and shows its sources |
| *Are the Pulse earbuds in stock? What else would you suggest?* | Checks the catalog and suggests alternatives |
| *I ordered bulbs a few minutes ago by mistake, cancel it.* | Cancels it (allowed within 1 hour) |
| *Can someone call me Thursday at 3 pm?* | Books a callback during support hours |
| *Remember that I prefer email.* | Saves it; you can delete it in the side panel |

Then sign in as **Sam** to see the tickets and everything Nova did.

## How it works

```mermaid
flowchart LR
    A["🙋 Customer<br/>asks a question"] --> B["🤖 Nova thinks<br/>and picks tools"]
    B --> C["🔧 Tools look things up<br/>orders, policies, web"]
    C --> B
    B --> D{"Does it change<br/>something?"}
    D -- yes --> E["✅ Customer clicks<br/>Approve"]
    E --> F["⚙️ Tool runs<br/>shop rules checked in code"]
    F --> B
    D -- no --> G["💬 Answer with<br/>cards and sources"]
```

What keeps Nova safe and reliable:

1. **The rules are code, not instructions.** Return windows, fees, the 1-hour cancel limit and similar rules are written in Python. Nova can ask, but the code decides.
2. **You approve every action.** Nova pauses and waits for your click.
3. **Sources are checked.** Every quote is compared with the real text Nova read. Quotes that don't match are marked "not found in source".
4. **Customers only see their own data.** Who you are comes from your login, never from the AI.
5. **Web pages can't give orders.** Text on a website is treated as information only.
6. **It doesn't get stuck.** There's a limit on steps per question, repeated searches are blocked, and it switches to a backup AI when the first one is busy.

<details>
<summary><b>For developers: the 20 tools</b></summary>

| Tool | Needs approval | Rule checked in code |
|---|---|---|
| `search_help` | | Searches the help center (from the book) |
| `get_my_order` | | Only your own orders (from the book) |
| `check_return_eligibility` | | 30-day window, opened earbuds, $6 fee (from the book) |
| `escalate_to_human` | | Creates a ticket (from the book) |
| `list_my_orders` | | Your 10 latest orders |
| `track_order` | | Carrier scans, expected date, days late, days without a scan |
| `cancel_order` | ✅ | Within 1 hour of ordering |
| `change_shipping_address` | ✅ | Before shipping; US or Canada only |
| `claim_late_delivery_credit` | ✅ | More than 3 business days late; once per order |
| `report_lost_package` | ✅ | No scan for 7+ days |
| `start_return` | ✅ | The book's return rule; one return number per order |
| `start_warranty_claim` | ✅ | Within 1 year; not accidental damage |
| `request_price_match` | ✅ | Within 14 days; major retailer; lower price |
| `schedule_callback` | ✅ | Mon–Fri, 8 a.m.–7:30 p.m. Eastern |
| `email_me_summary` | | Only to the email on the account |
| `remember_preference` | | Refuses card numbers and passwords |
| `get_my_account` | | Profile, credits, tickets, memory |
| `search_products` | | Catalog with stock and ratings |
| `web_search` | | Free search; results marked untrusted |
| `read_webpage` | | Public sites only (blocks local and private addresses) |

</details>

<details>
<summary><b>For developers: files</b></summary>

```text
01-support-agent/
├── support_data.py, support_tools.py,     ← the book's code (Chapter 38),
│   support_agent.py, support_chat.py         unchanged
├── support_web/                           ← the web app
│   ├── main.py        web server: login, chat, staff desk
│   ├── agent.py       Nova: instructions, safety guards, one chat turn
│   ├── tools/         the 16 new tools (orders, care, account, web)
│   ├── seed.py        demo data: 50 customers, 300 orders
│   ├── security.py    passwords, sessions, rate limits
│   └── static/        the web pages (HTML, CSS, JavaScript)
├── tests/             42 offline tests for the app
├── Dockerfile, compose.yaml
└── docs/screenshots/  the pictures above
```

</details>

<details>
<summary><b>For developers: tests, Docker, settings</b></summary>

**Tests** run offline with no API key, using a fake AI:

```bash
uv run pytest -q          # 53 tests: the book's 11 + 42 for the app
```

**Docker:** run `docker compose up --build` in this folder, then open <http://localhost:8000>.

**Optional settings** in `code/.env`:

| Setting | What it does |
|---|---|
| `SUPPORT_MODEL` | Use a different AI model for this app (default: your `MODEL`) |
| `FALLBACK_MODEL` | Backup AI when the main one is busy (default: Groq, if you have a key) |
| `CHAT_PER_MINUTE` | Messages per customer per minute (default 10) |
| `SECURE_COOKIES=1` | Turn on when the site runs on HTTPS |

**The book's terminal version** still works: `uv run python support_data.py && uv run python support_chat.py --demo`.

**Free API keys have limits.** If both AIs are busy, Nova says *"try again in a minute"*. To go further, see Part VII of the book: PostgreSQL, Redis, HTTPS, and tracing.

</details>
