"""Chapter 7 - Validate the model's JSON yourself and retry on mistakes.

This technique works with any provider. We use Groq here.
"""

from typing import Literal

from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, Field, ValidationError

load_dotenv()
client = Groq()


class ProductReview(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"]
    rating: int = Field(ge=1, le=5, description="Star rating from 1 to 5.")
    mentions_shipping: bool


SYSTEM = (
    "Extract data from product reviews. Reply with JSON only, "
    "matching this JSON schema:\n"
    f"{ProductReview.model_json_schema()}"
)


def extract_review(review: str, max_attempts: int = 3) -> ProductReview:
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": review},
    ]
    for attempt in range(1, max_attempts + 1):
        completion = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=messages,
            response_format={"type": "json_object"},  # JSON mode
        )
        raw = completion.choices[0].message.content
        try:
            return ProductReview.model_validate_json(raw)
        except ValidationError as error:
            print(
                f"Attempt {attempt} failed validation: "
                f"{error.error_count()} error(s)"
            )
            # Show the model its mistake so it can correct it.
            messages.append({"role": "assistant", "content": raw})
            feedback = (
                f"That JSON was invalid:\n{error}\n"
                "Reply with corrected JSON only."
            )
            messages.append({"role": "user", "content": feedback})
    raise RuntimeError(f"No valid output after {max_attempts} attempts")


if __name__ == "__main__":
    result = extract_review(
        "Great sound and battery life. Box arrived crushed, but the "
        "headphones were fine. Four stars."
    )
    print(result)
