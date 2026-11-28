# Agentic AI: From Zero to Hero

### Official Companion Code Repository

Welcome! This repository contains the companion source code for **[Agentic AI: From Zero to Hero](https://github.com/surepathcoder/agentic-ai-from-zero-to-hero)** by **Michael Sistoni**.

The book teaches you how to understand, build, test, and deploy intelligent AI agents — starting with the fundamentals and progressing to complete real-world projects.

You do not need to be an AI expert to get started. Follow the instructions below and build along with the book.

---

## 📚 What's Inside?

The repository is organized into two main sections:

```text
agentic-ai-from-zero-to-hero/
│
├── README.md
│
└── code/
    ├── chapter-examples/
    │   ├── ch05/
    │   ├── ch06/
    │   ├── ch07/
    │   └── ...
    │
    ├── projects/
    │   └── ...
    │
    ├── pyproject.toml
    ├── uv.lock
    └── ...
```

| Folder | What's inside |
|---|---|
| `chapter-examples/` | Practical code examples organized by book chapter |
| `projects/` | Three complete projects developed in Part VIII |
| `pyproject.toml` | Project configuration and dependencies |
| `uv.lock` | Exact dependency versions used for the project |

**Tip:** Code listings in the book include their corresponding file paths. For example:

`code/chapter-examples/ch09/mini_agent.py`

Use those paths to find the matching examples.

---

## ⚙️ Requirements

Before running the examples, install:

- **Python 3.13**
- **uv** — Python project and package manager
- **Git** — to clone the repository
- An internet connection
- An AI provider API key for examples that call an AI model

You do not need to install every Python package manually. The project uses `uv` to install the required dependencies.

---

## 🚀 Step 1: Download the Repository

Open your terminal or command prompt and run:

```bash
git clone https://github.com/surepathcoder/agentic-ai-from-zero-to-hero.git
```

Enter the downloaded repository:

```bash
cd agentic-ai-from-zero-to-hero
```

Then enter the code directory:

```bash
cd code
```

All the following setup commands should be run from inside this `code/` directory.

---

## 🐍 Step 2: Install Python and uv

Make sure Python 3.13 is installed.

Install `uv` using the instructions for your operating system.

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS and Linux:**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Check that uv is installed:

```bash
uv --version
```

---

## 📦 Step 3: Install Project Dependencies

From inside the `code/` directory, run:

```bash
uv sync
```

This installs the project's dependencies using the versions recorded in `uv.lock`.

You should use `uv run` when executing Python scripts so they run inside the project's environment.

For example:

```bash
uv run python chapter-examples/ch05/hello_llm.py
```

---

## 🔑 Step 4: Configure Your API Keys

The book uses **Google Gemini** as its default AI provider and **Groq** as an alternative.

You need an API key to run examples that communicate with these providers.

### Google Gemini

1. Visit [Google AI Studio](https://aistudio.google.com/apikey).
2. Sign in with your Google account.
3. Create an API key.
4. Copy your key.

### Groq

1. Visit [Groq Console](https://console.groq.com/keys).
2. Create an API key.
3. Copy your key.

### Create your `.env` file

Inside the `code/` directory, create a file named:

```text
.env
```

Add your API keys:

```env
GOOGLE_API_KEY=your_google_api_key_here
GROQ_API_KEY=your_groq_api_key_here

MODEL=google_genai:gemini-3.5-flash-lite
```

Replace the example values with your actual API keys.

**Important:** Never share your API keys or commit your `.env` file to GitHub. Make sure `.env` is included in `.gitignore`.

Google Gemini is the default model. Groq is optional unless you are running examples that use it.

---

## ✅ Step 5: Check Your Setup

After installing the dependencies and configuring your environment, run:

```bash
uv run python chapter-examples/ch05/check_setup.py
```

This script checks your Python environment and API configuration.

If everything is configured correctly, you should see successful checks for Python, your `.env` file, and your configured AI providers.

---

## ▶️ Step 6: Run the Chapter Examples

The examples are organized by chapter.

For example, to run the Chapter 9 mini agent:

```bash
uv run python chapter-examples/ch09/mini_agent.py
```

To run a different example, find its file path in the book and use the same pattern:

```bash
uv run python path/to/example.py
```

**Learning recommendation:** Try typing the examples yourself before looking at the repository solution. Then compare your code with the provided version. This helps you understand how each agent works instead of simply copying code.

---

## 🧪 Step 7: Run the Tests

The repository includes automated tests for checking the examples.

From inside `code/`, run:

```bash
uv run pytest -q
```

To run tests for a particular chapter:

```bash
uv run pytest chapter-examples/ch09
```

To check code quality with Ruff:

```bash
uv run ruff check chapter-examples
```

The tests use fake models and mocked services where appropriate, so the offline test suite does not require real AI API calls.

---

## 🤖 Switching AI Providers

From Part III onward, many examples use the `MODEL` setting to choose the AI provider.

The default configuration is:

```env
MODEL=google_genai:gemini-3.5-flash-lite
```

For Groq, use:

```env
MODEL=groq:openai/gpt-oss-20b
```

The book also explains how to configure OpenAI and Anthropic for compatible LangChain examples.

**Note:** Part II contains provider-specific examples using the Gemini and Groq SDKs directly. Changing `MODEL` does not automatically switch those raw-SDK examples.

---

## 🛠️ Troubleshooting

Having problems? Start here.

| Problem | What to check |
|---|---|
| `ModuleNotFoundError` | Run `uv sync` and execute scripts using `uv run python ...` |
| API key not provided | Check that `.env` exists and the key name is correct |
| Model not found | Check the model name and the provider's currently available models |
| Error 429 | You may have reached the provider's rate limit. Wait and try again |
| Tests cannot find a module | Run tests from inside the `code/` directory |
| Unexpected dependency errors | Run `uv sync` to restore the locked package versions |

For more troubleshooting guidance, see **Appendix C: Troubleshooting Guide** in the book.

---

## 🔐 Security and Responsible Use

Please follow these precautions:

- Never commit API keys, passwords, or other secrets.
- Do not send private customer information to free-tier AI services.
- Check the current terms and privacy policies of your AI provider.
- Be aware that free-tier providers may impose usage limits.
- Set spending limits when experimenting with paid APIs.

The examples use fictional business data. Do not assume they are ready to handle real customer information without additional security, testing, and deployment work.

---

## 📖 Get the Book

This repository is designed to be used alongside:

**This source-code repository contains no PDF files. The PDF edition of the book will be published separately through Amazon KDP.**

**Agentic AI: From Zero to Hero**  
*A Practical Guide to Understanding, Building, and Deploying Intelligent AI Agents*

Read the book, run the examples, complete the exercises, and experiment with your own ideas.

---

## 👨‍💻 Author

**Michael Sistoni**

GitHub: [@surepathcoder](https://github.com/surepathcoder)

Repository: [agentic-ai-from-zero-to-hero](https://github.com/surepathcoder/agentic-ai-from-zero-to-hero)

---

**Happy building!**

*Learn. Build. Experiment. Deploy.*


## License

The source code is released under the [MIT License](LICENSE). The book's text is
copyright © 2026 Michael Sistoni, all rights reserved.
