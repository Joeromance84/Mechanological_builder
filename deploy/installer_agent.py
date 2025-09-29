import json, os, shutil, subprocess, sys
from core.sandbox import run_isolated

def _run(cmd: str):
    rc, out, err = run_isolated(cmd)
    if rc != 0:
        raise RuntimeError(f"Command failed: {cmd}\n{err}")
    return out

def install_from_plan(plan_path: str):
    with open(plan_path, "r", encoding="utf-8") as f:
        plan = json.load(f)

    for step in plan.get("steps", []):
        if "check" in step:
            _run(step["check"])
        elif "pip" in step:
            _run(step["pip"])
        elif "copy" in step:
            src = step["copy"]["src"]; dst = step["copy"]["dst"]
            os.makedirs(dst, exist_ok=True)
            shutil.copy(src, os.path.join(dst, os.path.basename(src)))
        else:
            raise ValueError(f"Unknown step: {step}")

if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "factory/prototypes/build_plan.json"
    install_from_plan(p)
    print("Install complete")
