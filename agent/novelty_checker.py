import json
import os

from agent.llm import call_llm

_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "prompts", "novelty_check.txt")


def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()


def check_novelty(
    idea: dict,
    literature_context: str,
    model: str = None,
) -> dict:
    """
    Đánh giá novelty của một idea so với literature.
    Return: dict với is_novel, novelty_score, similar_papers, reasoning.
    """
    system_prompt = _load_prompt()
    user_message = (
        f"Idea to evaluate:\n"
        f"Title: {idea.get('title', '')}\n"
        f"Problem: {idea.get('problem', '')}\n"
        f"Approach: {idea.get('proposed_approach', '')}\n\n"
        f"Existing Literature:\n{literature_context}"
    )

    raw = call_llm(system_prompt, user_message, model=model, max_tokens=500, expect_json=True)

    try:
        result = json.loads(raw)
        return {
            "is_novel": bool(result.get("is_novel", True)),
            "novelty_score": float(result.get("novelty_score", 0.5)),
            "similar_papers": result.get("similar_papers", []),
            "reasoning": result.get("reasoning", ""),
        }
    except (json.JSONDecodeError, ValueError):
        return {
            "is_novel": True,
            "novelty_score": 0.5,
            "similar_papers": [],
            "reasoning": "Parse error — defaulting to novel",
        }


def filter_novel_ideas(
    ideas: list[dict],
    literature_context: str,
    threshold: float = 0.4,
    model: str = None,
) -> list[dict]:
    """
    Kiểm tra novelty từng idea, giữ lại những idea có novelty_score >= threshold.
    Gắn kết quả novelty vào idea["novelty"].
    """
    novel_ideas = []
    for i, idea in enumerate(ideas, 1):
        print(f"  Checking novelty [{i}/{len(ideas)}]: {idea.get('title', '')[:60]}...")
        novelty = check_novelty(idea, literature_context, model=model)
        idea["novelty"] = novelty
        score = novelty["novelty_score"]
        if score >= threshold:
            novel_ideas.append(idea)
            print(f"    [OK] Score: {score:.2f} - passed")
        else:
            print(f"    [--] Score: {score:.2f} - filtered out (below threshold {threshold})")
    return novel_ideas
