import argparse
import os
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

load_dotenv()


def main():
    parser = argparse.ArgumentParser(
        description="Research Ideation Agent — generate novel research ideas from a topic"
    )
    parser.add_argument("--topic", required=True, help="Research topic to explore")
    parser.add_argument("--num-ideas", type=int, default=5, help="Number of ideas to generate (default: 5)")
    parser.add_argument(
        "--novelty-threshold",
        type=float,
        default=0.4,
        help="Minimum novelty score to keep an idea (0.0-1.0, default: 0.4)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="OpenAI model to use (default: OPENAI_MODEL env var or gpt-4o-mini)",
    )
    parser.add_argument("--output-dir", default="output/", help="Directory for output files (default: output/)")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY not set. Copy .env.example to .env and fill in your key.")
        sys.exit(1)

    from agent.ideation_agent import IdeationAgent

    config = {
        "topic": args.topic,
        "num_ideas": args.num_ideas,
        "novelty_threshold": args.novelty_threshold,
        "model": args.model,
        "output_dir": args.output_dir,
    }

    agent = IdeationAgent(config)
    result = agent.run()

    ideas = result.get("ideas", [])
    if not ideas:
        print("\nNo ideas to display.")
        return

    console = Console()
    table = Table(title=f"Top Research Ideas: {args.topic}", show_lines=True)
    table.add_column("#", style="bold cyan", width=3, justify="right")
    table.add_column("Title", style="white", max_width=40)
    table.add_column("Score", style="bold green", width=8, justify="center")
    table.add_column("Nov.", style="yellow", width=5, justify="center")
    table.add_column("Assessment", style="dim", max_width=45)

    for rank, idea in enumerate(ideas, 1):
        score = idea.get("score", {})
        table.add_row(
            str(rank),
            idea.get("title", ""),
            f"{score.get('total', 0)}/10",
            str(score.get("novelty", 0)),
            score.get("summary", ""),
        )

    console.print()
    console.print(table)
    console.print()

    output_dir = args.output_dir
    if os.path.isdir(output_dir):
        files = sorted(
            [f for f in os.listdir(output_dir) if f.endswith((".json", ".md"))],
            reverse=True,
        )[:2]
        if files:
            console.print("[bold]Output files:[/bold]")
            for f in sorted(files):
                console.print(f"  {os.path.join(output_dir, f)}")


if __name__ == "__main__":
    main()
