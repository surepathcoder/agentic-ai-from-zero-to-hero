"""Chapter 5 - Check that your workshop is ready.

Run:  uv run python chapter-examples/ch05/check_setup.py
It checks Python, your .env file, your keys, and makes one tiny call to
each provider. It never prints your keys.
"""

import os
import sys

from dotenv import find_dotenv, load_dotenv


def check(label: str, ok: bool, hint: str = "") -> bool:
    print(f"[{'OK' if ok else 'FAIL'}] {label}")
    if not ok and hint:
        print(f"       -> {hint}")
    return ok


# region try_gemini
def try_gemini() -> bool:
    from google import genai

    try:
        client = genai.Client()
        reply = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents="Reply with the word: ready",
        )
        return check(f"Gemini answered: {reply.text.strip()!r}", True)
    except Exception as error:  # Show any problem in a friendly way.
        return check(
            "Gemini call", False, f"{type(error).__name__}: {error}"
        )


# endregion


def try_groq() -> bool:
    from groq import Groq

    try:
        client = Groq()
        reply = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {
                    "role": "user",
                    "content": "Reply with the word: ready",
                }
            ],
        )
        text = reply.choices[0].message.content.strip()
        return check(f"Groq answered: {text!r}", True)
    except Exception as error:
        return check("Groq call", False, f"{type(error).__name__}: {error}")


def main() -> None:
    check(
        f"Python {sys.version.split()[0]}",
        sys.version_info >= (3, 11),
        "Install Python 3.11 or newer (uv python install 3.13).",
    )

    env_path = find_dotenv(usecwd=True)
    check(
        ".env file found",
        bool(env_path),
        "Copy .env.example to .env inside the code/ folder.",
    )
    load_dotenv(env_path)

    has_google = check(
        "GOOGLE_API_KEY is set",
        bool(os.getenv("GOOGLE_API_KEY")),
        "Create a free key at https://aistudio.google.com/apikey",
    )
    has_groq = check(
        "GROQ_API_KEY is set (optional)",
        bool(os.getenv("GROQ_API_KEY")),
        "Optional. Create a free key at https://console.groq.com/keys",
    )

    if has_google:
        try_gemini()
    if has_groq:
        try_groq()


if __name__ == "__main__":
    main()
