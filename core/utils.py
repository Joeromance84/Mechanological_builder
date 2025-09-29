import os, json, logging
from typing import Dict, Any

def load_env() -> Dict[str, Any]:
    return {
        "REDIS_URL": os.getenv("REDIS_URL"),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
        "ENV": os.getenv("ENV","dev"),
    }

def get_logger(name: str):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    return logging.getLogger(name)

def write_json(path: str, obj: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
