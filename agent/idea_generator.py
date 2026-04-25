import json
import os

from agent.llm import call_llm

_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "prompts", "idea_generation.txt")


def _load_prompt() -> str:
    with open(_PROMPT_PATH, encoding="utf-8") as f:
        return f.read()


def generate_ideas(
    topic: str,
    literature_context: str,
    num_ideas: int = 5,
    model: str = None,
) -> list[dict]:
    """
    Gọi LLM để sinh {num_ideas} ý tưởng nghiên cứu dựa trên topic và literature.
    Return: list of idea dicts.
    """
    system_prompt = _load_prompt()
    user_message = (
        f"Research Topic: {topic}\n\n"
        f"Related Literature:\n{literature_context}\n\n"
        f"Generate exactly {num_ideas} novel research ideas."
    )

    raw = call_llm(system_prompt, user_message, model=model, max_tokens=3000, expect_json=True)

    try:
        data = json.loads(raw)
        ideas = data["ideas"]
        if not isinstance(ideas, list):
            raise ValueError("'ideas' is not a list")
        return ideas
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        raise ValueError(f"Failed to parse idea generation response: {e}\nRaw response:\n{raw}") from e
