import json
import os
from datetime import datetime

from agent import idea_generator, literature, novelty_checker, scorer


class IdeationAgent:
    def __init__(self, config: dict):
        self.topic = config["topic"]
        self.num_ideas = config.get("num_ideas", 5)
        self.novelty_threshold = config.get("novelty_threshold", 0.4)
        self.model = config.get("model", None)
        self.output_dir = config.get("output_dir", "output/")

    def run(self) -> dict:
        print(f"\n[1/4] Searching literature for: '{self.topic}'...")
        context = literature.get_literature_context(self.topic, limit=15)
        paper_count = context.count("\n[") + 1 if context != "No papers found." else 0
        print(f"  Found {paper_count} papers.")

        print(f"\n[2/4] Generating {self.num_ideas} ideas...")
        ideas = idea_generator.generate_ideas(
            self.topic, context, self.num_ideas, self.model
        )
        print(f"  Generated {len(ideas)} ideas.")

        print(f"\n[3/4] Checking novelty (threshold={self.novelty_threshold})...")
        novel_ideas = novelty_checker.filter_novel_ideas(
            ideas, context, self.novelty_threshold, self.model
        )
        print(f"  {len(novel_ideas)}/{len(ideas)} ideas passed novelty check.")

        if not novel_ideas:
            print("\n  Warning: No ideas passed the novelty check. Try lowering --novelty-threshold.")
            return {
                "ideas": [],
                "topic": self.topic,
                "total_generated": len(ideas),
                "passed_novelty": 0,
            }

        print(f"\n[4/4] Scoring and ranking {len(novel_ideas)} ideas...")
        ranked = scorer.rank_ideas(novel_ideas, self.model)
        self._save_output(ranked, context, len(ideas))

        return {
            "ideas": ranked,
            "topic": self.topic,
            "total_generated": len(ideas),
            "passed_novelty": len(novel_ideas),
        }

    def _save_output(self, ideas: list[dict], literature_context: str, total_generated: int):
        os.makedirs(self.output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = self.topic[:30].replace(" ", "_").lower()
        base_name = f"{timestamp}_{slug}"

        import os as _os
        model_name = self.model or _os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        # JSON output
        json_path = os.path.join(self.output_dir, f"{base_name}.json")
        json_data = {
            "topic": self.topic,
            "model": model_name,
            "generated_at": datetime.now().isoformat(),
            "stats": {
                "total_generated": total_generated,
                "passed_novelty": len(ideas),
            },
            "ideas": ideas,
        }
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)

        # Markdown output
        md_path = os.path.join(self.output_dir, f"{base_name}.md")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"# Research Ideas: {self.topic}",
            f"*Generated: {now_str} | Model: {model_name}*",
            "",
            "## Summary",
            f"- Ideas generated: {total_generated} | Passed novelty: {len(ideas)}",
            "",
            "## Results",
        ]

        for rank, idea in enumerate(ideas, 1):
            score = idea.get("score", {})
            novelty_result = idea.get("novelty", {})
            total = score.get("total", 0)
            lines += [
                "",
                f"### #{rank}. {idea.get('title', '')}  (Score: {total}/10)",
                "",
                "| Criterion   | Score  |",
                "|-------------|--------|",
                f"| Novelty     | {score.get('novelty', 0)}/10 |",
                f"| Feasibility | {score.get('feasibility', 0)}/10 |",
                f"| Impact      | {score.get('impact', 0)}/10 |",
                f"| Clarity     | {score.get('clarity', 0)}/10 |",
                "",
                f"**Problem:** {idea.get('problem', '')}",
                "",
                f"**Approach:** {idea.get('proposed_approach', '')}",
                "",
                f"**Expected contribution:** {idea.get('expected_contribution', '')}",
                "",
                f"**Assessment:** {score.get('summary', '')}",
                "",
                f"**Keywords:** {', '.join(f'`{k}`' for k in idea.get('keywords', []))}",
                "",
                f"**Difficulty:** {idea.get('difficulty', '')}",
                "",
                "---",
            ]

        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        print(f"\n  Saved: {json_path}")
        print(f"  Saved: {md_path}")
        self._json_path = json_path
        self._md_path = md_path
