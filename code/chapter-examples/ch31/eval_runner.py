"""Chapter 31 - Evaluate the Chapter 26 agent on a fixed set of questions.

Checks per case:
  code checks:  found_answer, required facts, citations verified,
                expected chunk cited
  LLM judge:    is the answer faithful to the retrieved text? (1-5)
"""

import json
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_chroma import Chroma
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ch24"))
sys.path.insert(0, str(HERE.parent / "ch26"))
from agentic_rag import (  # noqa: E402
    CHROMA_DIR,
    build_agent,
    retrieved_chunks,
    verify_citations,
)
from knowledge import get_embeddings  # noqa: E402

# A DIFFERENT model judges, so the agent doesn't grade its own work.
JUDGE_MODEL = "groq:openai/gpt-oss-20b"


# region judge
class Verdict(BaseModel):
    score: int = Field(ge=1, le=5, description="5 = fully supported.")
    reason: str = Field(description="One short sentence.")


def judge_faithfulness(judge, question, answer, evidence) -> Verdict:
    # json_schema mode uses the provider's native structured output, which
    # was more reliable than tool calling for this judge model.
    structured = judge.with_structured_output(Verdict, method="json_schema")
    try:
        return structured.invoke(
            "You grade a support answer. Score 5 if every claim is "
            "supported by the evidence, 1 if it contradicts or invents "
            "facts. Saying 'I don't know' when the evidence lacks the "
            "answer deserves 5.\n\n"
            f"Question: {question}\nAnswer: {answer}\n\n"
            f"Evidence:\n{evidence}"
        )
    except Exception as error:  # A broken judge must not stop the run.
        return Verdict(score=1, reason=f"Judge failed: {error}"[:200])


# endregion


# region checks
def code_checks(case: dict, reply, chunks: dict) -> dict:
    cited = {c.chunk_id for c in reply.citations}
    text = reply.answer.lower()
    acceptable = set(case["acceptable_chunks"])
    return {
        "found_ok": reply.found_answer == case["found"],
        "facts_ok": all(f.lower() in text for f in case["must_include"]),
        "citations_ok": not verify_citations(reply, chunks),
        # At least one cited chunk must be one we expect (if any).
        "chunk_ok": not acceptable or bool(cited & acceptable),
    }


# endregion


# region run
def main() -> None:
    load_dotenv()
    store = Chroma(
        collection_name="northwind_docs",
        embedding_function=get_embeddings(),
        persist_directory=str(CHROMA_DIR),
    )
    agent = build_agent(store)
    judge = init_chat_model(JUDGE_MODEL)
    cases = json.loads((HERE / "eval_cases.json").read_text())

    passed = 0
    for case in cases:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": case["question"]}]},
            config={"recursion_limit": 10},
        )
        reply = result["structured_response"]
        chunks = retrieved_chunks(result["messages"])
        checks = code_checks(case, reply, chunks)
        verdict = judge_faithfulness(
            judge,
            case["question"],
            reply.answer,
            "\n".join(chunks.values()),
        )
        ok = all(checks.values()) and verdict.score >= 4
        passed += ok
        failed = [name for name, good in checks.items() if not good]
        status = "PASS" if ok else "FAIL"
        note = f"failed: {failed}" if failed else ""
        print(f"{status}  {case['id']:<18} judge={verdict.score} {note}")
        if not ok:
            print(f"      answer: {reply.answer[:100]}")
            print(f"      judge:  {verdict.reason}")
    print(f"\n{passed}/{len(cases)} cases passed")


if __name__ == "__main__":
    main()
# endregion
