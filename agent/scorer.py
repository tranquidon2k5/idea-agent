import json
import os

from agent.llm import call_llm

_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "prompts", "scoring.txt")


def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()


def score_idea(idea: dict, model: str = None) -> dict:
    """
    Chấm điểm feasibility, impact, clarity. Tính total trong Python.
    """
    system_prompt = _load_prompt()
    user_message = (
        f"Title: {idea.get('title', '')}\n"
        f"Problem: {idea.get('problem', '')}\n"
        f"Approach: {idea.get('proposed_approach', '')}\n"
        f"Expected Contribution: {idea.get('expected_contribution', '')}\n"
        f"Difficulty: {idea.get('difficulty', '')}"
    )

    raw = call_llm(system_prompt, user_message, model=model, max_tokens=300, expect_json=True)

    try:
        result = json.loads(raw)
        feasibility = int(result.get("feasibility", 5))
        impact = int(result.get("impact", 5))
        clarity = int(result.get("clarity", 5))
        summary = result.get("summary", "")
    except (json.JSONDecodeError, ValueError, TypeError):
        feasibility, impact, clarity, summary = 5, 5, 5, "Parse error — using defaults"

    novelty_score = idea.get("novelty", {}).get("novelty_score", 0.5)
    novelty_10 = round(novelty_score * 10, 1)

    total = round(
        novelty_10  * 0.35
        + feasibility * 0.25
        + impact      * 0.25
        + clarity     * 0.15,
        2,
    )

    return {
        "novelty": novelty_10,
        "feasibility": feasibility,
        "impact": impact,
        "clarity": clarity,
        "total": total,
        "summary": summary,
    }


def rank_ideas(ideas: list[dict], model: str = None) -> list[dict]:
    """
    Chấm điểm tất cả ideas, sort descending theo total score.
    Gắn idea["score"] = score_result.
    """
    for i, idea in enumerate(ideas, 1):
        print(f"  Scoring [{i}/{len(ideas)}]: {idea.get('title', '')[:60]}...")
        idea["score"] = score_idea(idea, model=model)
        print(f"    Total: {idea['score']['total']}/10")

    ideas.sort(key=lambda x: x["score"]["total"], reverse=True)
    return ideas
