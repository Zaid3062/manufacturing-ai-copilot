"""Explicit seed and evaluation commands (run from backend)."""
import argparse
import json

from app.ai.evaluation import evaluate
from app.core.config import get_settings
from app.database.seed import seed
from app.database.session import database


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["seed", "evaluate"])
    parser.add_argument("--top-k", type=int, choices=range(1, 11))
    args = parser.parse_args()
    settings = get_settings()
    engine, sessions = database(settings.database_url)
    with sessions() as db:
        if args.command == "seed":
            if settings.app_env not in {"development", "test"}:
                parser.error("Synthetic data may only be seeded in development/test")
            seed(db, settings)
            print("Synthetic dataset ready.")
        else:
            print(json.dumps(evaluate(db, settings, args.top_k), indent=2))
    engine.dispose()


if __name__ == "__main__":
    main()
