# Agentic AI: From Zero to Hero

### Official companion code

This repository contains every runnable example, sample file, and project from the book **Agentic AI: From Zero to Hero** by **Michael Sistoni**.

You don't need to be an AI expert. If you can run a Python script, follow the steps below and you'll have the first example working in about 10 minutes.

<a href="https://surepath6.gumroad.com/l/agentic-ai-from-zero-to-hero"><img src="assets/cover.jpg" alt="Agentic AI: From Zero to Hero book cover" width="200" align="right"></a>

### 📖 Get the book

The code is free. The book explains it: why each piece works, what breaks in production, and how to fix it, with 62 diagrams across 413 pages.

- Build an agent from scratch, then with LangChain and LangGraph
- RAG with verified citations, memory, planning, and human approval
- MCP, security, evals, tracing, and deployment with FastAPI and Docker
- Three complete projects: support agent, research agent, multi-agent business assistant

**[Get the ebook (EPUB + PDF) on Gumroad →](https://surepath6.gumroad.com/l/agentic-ai-from-zero-to-hero)**

<br clear="right">

---

## ⚡ Quick start

Already have Git and uv? These commands get you running:

```bash
git clone https://github.com/surepathcoder/agentic-ai-from-zero-to-hero.git
cd agentic-ai-from-zero-to-hero/code
uv sync
```

Then copy the settings file and add your free Gemini key (see [Step 4](#-step-4-add-your-api-key)):

```bash
cp .env.example .env            # macOS / Linux / Git Bash
copy .env.example .env          # Windows Command Prompt or PowerShell
```

Check everything works:

```bash
uv run python chapter-examples/ch05/check_setup.py
```

New to any of this? Follow the full steps below instead.

---

## 📚 What's inside

```text
agentic-ai-from-zero-to-hero/
└── code/                     ← run every command from here
    ├── chapter-examples/     one folder per chapter: ch05, ch06, ... ch37
    ├── projects/             the three complete projects (Part VIII)
    ├── data/                 fictional sample data (Northwind Gadgets)
    ├── .env.example          settings template: copy it to .env
    ├── pyproject.toml        dependencies
    ├── uv.lock               exact versions the book was tested with
    ├── Dockerfile            container image (Chapter 36)
    └── compose.yaml          app + services (Chapter 36)
```

Every code listing in the book shows its file path, for example `code/chapter-examples/ch09/mini_agent.py`. Use that path to find the file here.

---

## ⚙️ What you need

| Tool | Needed for | Install |
|---|---|---|
| **Git** | Downloading this repository | [git-scm.com](https://git-scm.com/downloads) (or use **Code → Download ZIP** on GitHub) |
| **uv** | Installing Python and all packages | Step 2 below |
| **A free Gemini API key** | Every example that calls a model | Step 4 below |
| **Docker Desktop** | Only Chapters 25, 35, 36 and Project 3 | [docker.com](https://www.docker.com/products/docker-desktop/) |

You do **not** need to install Python yourself. If Python 3.13 isn't on your computer, `uv` downloads it automatically and keeps it separate from any other Python you have.

You do **not** need a paid account. The book uses free tiers (Gemini, with Groq as a backup).

---

## 🚀 Step 1: Download the code

```bash
git clone https://github.com/surepathcoder/agentic-ai-from-zero-to-hero.git
cd agentic-ai-from-zero-to-hero/code
```

No Git? On the GitHub page, click **Code → Download ZIP**, unzip it, and open a terminal in the `code` folder.

> **Important:** run every command in this README from inside the `code/` folder.

> **Windows tip:** keep the folder somewhere short, such as `C:\Users\you\agentic-ai` or your `Downloads` folder. Very deep folders (for example inside OneDrive) can exceed Windows' 260-character path limit and cause confusing `FileNotFoundError`s during the tests.

---

## 🐍 Step 2: Install uv

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS and Linux:**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Close your terminal and open a new one**, then check:

```bash
uv --version
```

If you see `uv: command not found` (or "not recognized"), the new terminal step was skipped. Open a fresh terminal and try again.

---

## 📦 Step 3: Install the packages

From the `code/` folder:

```bash
uv sync
```

This creates a private environment in `code/.venv` and installs the exact versions from `uv.lock`, the same versions the book was tested with. The first run takes a minute or two.

Always run scripts with `uv run`, so they use that environment:

```bash
uv run python chapter-examples/ch05/hello_llm.py
```

---

## 🔑 Step 4: Add your API key

1. Copy the settings template:

   ```bash
   cp .env.example .env      # macOS / Linux / Git Bash
   copy .env.example .env    # Windows
   ```

2. Get a **free Gemini key** at [Google AI Studio](https://aistudio.google.com/apikey) (sign in → **Create API key** → copy it).
3. *(Optional)* Get a free **Groq** key at [console.groq.com/keys](https://console.groq.com/keys). It's a backup provider for when you hit Gemini's rate limit.
4. Open `.env` in a text editor and replace the placeholder values:

   ```env
   GOOGLE_API_KEY=paste-your-gemini-key-here
   GROQ_API_KEY=paste-your-groq-key-here
   MODEL=google_genai:gemini-3.5-flash-lite
   ```

   No quotes and no spaces around `=`.

> **Windows tip:** make sure the file is named exactly `.env`, not `.env.txt`. In File Explorer, turn on **View → File name extensions** to check.

> **Keep your key secret.** `.env` is already in `.gitignore`, so Git won't upload it. Never paste your key into code, screenshots, or GitHub issues.

The other settings in `.env` (`API_KEYS`, `RESEARCH_USER_AGENT`, `LANGSMITH_*`) are only for later chapters. The book tells you when to fill them in.

---

## ✅ Step 5: Check your setup

```bash
uv run python chapter-examples/ch05/check_setup.py
```

When everything works, you'll see:

```text
[OK] Python 3.13.6
[OK] .env file found
[OK] GOOGLE_API_KEY is set
[OK] GROQ_API_KEY is set (optional)
[OK] Gemini answered: 'Ready'
[OK] Groq answered: 'ready'
```

Your Python patch version may differ. If a line says `[FAIL]`, it tells you what to fix. Also see **Troubleshooting** below.

> **Windows users, do this once:** model answers often contain characters the old Windows console encoding can't print, which causes `UnicodeEncodeError`. Avoid it by running this in PowerShell before you start:
>
> ```powershell
> $env:PYTHONUTF8 = "1"
> ```
>
> To make it permanent, add a user environment variable `PYTHONUTF8` with the value `1` (Start → "Edit environment variables for your account").

---

## ▶️ Step 6: Run the examples

Use the file path from the book's listing caption:

```bash
uv run python chapter-examples/ch09/mini_agent.py
```

Chapters with their own folder can also be run from that folder, as the book sometimes shows:

```bash
cd chapter-examples/ch09
uv run python mini_agent.py
```

**Model answers vary.** Your output won't match the book word for word. That's normal for language models. What should match is the *behavior*: which tool was called, which source was cited, whether the agent asked for approval.

### Run these first

A few examples use data created by an earlier one. If you skip around, run the setup script first:

| Before you run… | Run this once |
|---|---|
| Ch 24 `search_index.py`, `rag_chain.py`, Ch 26, Ch 31 | `uv run python chapter-examples/ch24/build_index.py` |
| Ch 27 `sql_agent.py`, Ch 29 | `uv run python chapter-examples/ch27/create_db.py` |
| Ch 25 | Start Docker Desktop, then `cd chapter-examples/ch25` and `docker compose up -d` |
| Ch 35 | Start Docker Desktop, then `cd chapter-examples/ch35` and `docker compose up -d` |
| Ch 36 | Start Docker Desktop, set `API_KEYS` in `.env`, then `docker compose up -d --build` from `code/` |

Examples that build on an earlier chapter's code (for example, Ch 10 uses Ch 9's agent) find that code automatically. You don't need to copy files between folders.

### What each part needs

| Part | Chapters | API key | Docker |
|---|---|---|---|
| II. Building Your First Agent | 5–10 | ✅ | — |
| III. LangChain Agents | 11–16 | ✅ | — |
| IV. LangGraph | 17–22 | ✅ | — |
| V. Knowledge, Databases, and MCP | 23–29 | ✅ | Ch 25 only |
| VI. Trustworthy Agents | 30–33 | ✅ | — |
| VII. Deploying Agents | 34–37 | ✅ | Ch 35, 36 |
| VIII. Real-World Projects | 38–40 | ✅ | Project 3 only |

Part I (Chapters 1–4) is concepts only: no code to run.

---

## 🏗️ The three projects

Each project has its own README with step-by-step commands.

<a href="code/projects/01-support-agent"><img src="code/projects/01-support-agent/docs/screenshots/04-approval.png" alt="Nova, the AI support agent from Project 1" width="720"></a>

| Project | Chapter | What it does | Folder |
|---|---|---|---|
| **1. Nova, AI support agent** (web app) | 38 | A full web app: customers chat with Nova, which tracks orders, starts returns, refunds late shipping, searches the web, and asks for approval before every action. Staff desk included. | [`code/projects/01-support-agent`](code/projects/01-support-agent) |
| **2. Research agent** | 39 | Plans searches, gathers sources from Wikipedia and arXiv, writes a cited report, and checks every citation. | [`code/projects/02-research-agent`](code/projects/02-research-agent) |
| **3. Multi-agent business assistant** | 40 | A supervisor and an analyst agent, a supplier connected over MCP, role permissions, human approval before purchases, and an audit log. Needs Docker. | [`code/projects/03-business-assistant`](code/projects/03-business-assistant) |

---

## 🧪 Run the tests (no API key needed)

The tests use fake models, so they run offline and cost nothing:

```bash
uv run pytest -q
```

Run one chapter's tests:

```bash
uv run pytest chapter-examples/ch09
```

If these pass, your installation is fine. Any remaining problem is with your key, network, or provider limits.

---

## 🤖 Switching AI providers

From Part III onward, the examples read the model from the `MODEL` line in `.env`.

| Provider | `MODEL` value | Notes |
|---|---|---|
| Google Gemini (default) | `google_genai:gemini-3.5-flash-lite` | Free tier |
| Groq | `groq:openai/gpt-oss-20b` | Free tier; good backup when Gemini says 429 |

Appendix B shows how to switch to OpenAI or Anthropic Claude. Those need their own (paid) key and package, and weren't part of the book's testing.

**Note:** Part II (Chapters 5–10) calls the provider SDKs directly, so changing `MODEL` doesn't affect those files. Chapters 6 and 8 have separate Gemini and Groq files; Chapters 9 and 10 use Gemini.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `uv: command not found` / not recognized | Close and reopen your terminal after installing uv. |
| `ModuleNotFoundError` | Run `uv sync` in `code/`, and start scripts with `uv run python ...`, not just `python ...`. |
| `No API key was provided` / `api_key client option must be set` | `.env` is missing, misnamed (`.env.txt`), in the wrong folder (it belongs in `code/`), or the key name is misspelled. |
| `UnicodeEncodeError: 'charmap' codec ...` (Windows) | Run `$env:PYTHONUTF8 = "1"` in PowerShell (see Step 5). |
| Error `429` / quota exceeded | You hit the free-tier rate limit. Wait a minute, or switch to Groq with `MODEL=groq:openai/gpt-oss-20b`. |
| Model not found / `404` | Providers retire models. Check the provider's current model list and update `MODEL` in `.env`. |
| Empty search results or "I don't know" answers (Ch 24, 26, 31) | Build the index first: `uv run python chapter-examples/ch24/build_index.py`. |
| `no such table` (Ch 27, 29) | Run `chapter-examples/ch27/create_db.py` first. |
| `connection refused` (Ch 25, 35, Project 3) | Start Docker Desktop and run `docker compose up -d` in that example's folder. |
| `FileNotFoundError` inside `.venv` (Windows) | The folder path is too long. Move the repository to a shorter folder, delete `code/.venv`, and run `uv sync` again. |
| `port is already allocated` | Another container uses that port. Run `docker ps`, then `docker compose down` in the other folder. |
| Different output from the book | Expected: model answers vary. Check the behavior, not the exact words. |

Still stuck? See **Appendix C: Troubleshooting** in the book. If you think the code has a bug, [open an issue](https://github.com/surepathcoder/agentic-ai-from-zero-to-hero/issues) with:

- the command you ran
- the full error message
- your operating system and the output of `uv --version`

**Remove your API keys from anything you paste.**

---

## 🔐 Security and responsible use

- Never commit API keys, passwords, or other secrets.
- Don't send private or customer data to free-tier AI services. Providers may use free-tier prompts to improve their products.
- Set spending limits if you switch to a paid API.
- The examples use **fictional** data (Northwind Gadgets). Add the security, testing, and deployment work from Parts VI and VII before using any of it with real users.

---

## 📖 The book

**Agentic AI: From Zero to Hero**
*A Practical Guide to Understanding, Building, and Deploying Intelligent AI Agents*
by Michael Sistoni. Available on Amazon in ebook and paperback.

This repository has the code only. The explanations, diagrams, and exercises are in the book.

---

## 👨‍💻 Author

**Michael Sistoni** · GitHub [@surepathcoder](https://github.com/surepathcoder)

---

## 📄 License

The source code is released under the [MIT License](LICENSE): use it, change it, and build on it freely. The book's text is copyright © 2026 Michael Sistoni, all rights reserved.

**Happy building!**
