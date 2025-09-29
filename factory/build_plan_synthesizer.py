from typing import Dict
from core.utils import write_json

def synthesize_build_plan(module_path: str, os_name: str = "windows") -> str:
    plan = {
        "os": os_name,
        "steps": [
            {"check": "python --version"},
            {"pip": "pip install -r requirements.txt"},
            {"copy": {"src": module_path, "dst": "modules/active/"}},
        ],
        "rollback": [{"delete": f"modules/active"}],
        "explain": "Minimal plan; generated stub. Replace via LLM for real OS-aware steps."
    }
    out = "factory/prototypes/build_plan.json"
    write_json(out, plan)
    return out
