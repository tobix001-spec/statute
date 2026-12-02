"""Statute's answer step: generate -> check -> repair once -> strip anything still uncited.

Prompt rules alone did not stop the 7B model writing uncited sentences (see
src/prompts/ITERATION_LOG.md, v2), so the citation rule is enforced here in code.
"""
from __future__ import annotations

from statute.checks import DISCLAIMER, check_answer
from statute.prompting import ABSTAIN, PROMPTS, ask, build_messages


def _strip(text: str, remove: list[str]) -> str:
    """Delete the given sentences; if no legal content is left, fall back to abstaining."""
    for sentence in remove:
        text = text.replace(sentence, "")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    body = [line for line in lines if line != DISCLAIMER]
    return "\n".join((body or [ABSTAIN]) + [DISCLAIMER])


def answer(question: str, passages: list[str], version: str = "v1", repair: bool = True) -> dict:
    n = len(passages)
    messages = build_messages(question, passages, version)
    first = ask(messages)
    checks = check_answer(first["answer"], n)
    result: dict = {**first, "first_answer": first["answer"], "repaired": False, "stripped": []}

    if repair and checks["uncited_sentences"]:
        problems = "\n".join(f"- {s}" for s in checks["uncited_sentences"])
        feedback = (PROMPTS / "repair_v1.md").read_text(encoding="utf-8").replace("{problems}", problems)
        retry = ask(messages + [{"role": "assistant", "content": first["answer"]},
                                {"role": "user", "content": feedback}])
        retry_checks = check_answer(retry["answer"], n)
        result.update(repaired=True, retry_answer=retry["answer"],
                      prompt_tokens=first["prompt_tokens"] + retry["prompt_tokens"],
                      answer_tokens=first["answer_tokens"] + retry["answer_tokens"],
                      seconds=first["seconds"] + retry["seconds"])
        # Keep the retry only if it is no worse (Q0041, Day 5) AND cites no passage the first answer didn't:
        # on Day 7 repairs swapped correct sources for wrong ones (Q0008 P3,P4 -> P5; Q0054 NI -> E&W).
        new_labels = set(retry_checks["cited_labels"]) - set(checks["cited_labels"])
        if (len(retry_checks["uncited_sentences"]) <= len(checks["uncited_sentences"])
                and not retry_checks["bad_labels"] and not new_labels):
            result["answer"], checks = retry["answer"], retry_checks
        else:
            result["repair_rejected"] = True

    if checks["uncited_sentences"]:                      # last resort: never show an uncited claim
        result["stripped"] = checks["uncited_sentences"]
        result["answer"] = _strip(result["answer"], checks["uncited_sentences"])
        checks = check_answer(result["answer"], n)

    result["checks"] = checks
    return result
