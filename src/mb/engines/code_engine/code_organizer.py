import os, json, uuid, subprocess, textwrap, sys
from typing import Dict, Any, List
import httpx

BASE = os.getenv("MB_FACTORY", "factory")
MODEL_ENDPOINT = os.getenv("MODEL_ENDPOINT", "https://api.openai.com/v1/chat/completions")
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o")
MODEL_KEY = os.getenv("OPENAI_API_KEY", "")

def _write(path: str, content: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

async def _llm_complete(code: str, goal: str) -> str:
    if not MODEL_KEY:
        return code
    headers = {"Authorization": f"Bearer {MODEL_KEY}"}
    prompt = f"Goal: {goal}\nComplete the following Python module. Return only runnable code.\n\n{code}"
    payload = {"model": MODEL_NAME, "messages":[{"role":"user","content":prompt}], "temperature":0.2, "max_tokens":1200}
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(MODEL_ENDPOINT, headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
        text = data["choices"][0]["message"]["content"]
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t.lower().startswith("python"):
            t = t[len("python"):].lstrip()
    return t

async def organize_and_run(spec: Dict[str, Any]) -> Dict[str, Any]:
    pid = str(uuid.uuid4())[:8]
    project_name = spec.get("project_name", f"proj_{pid}")
    root = os.path.join(BASE, "prototypes", project_name)
    os.makedirs(root, exist_ok=True)

    for f in spec.get("files", []):
        _write(os.path.join(root, f["path"]), f.get("content", ""))

    if not os.path.exists(os.path.join(root, "pyproject.toml")):
        _write(os.path.join(root, "pyproject.toml"), textwrap.dedent("""\
        [project]
        name = "temp_proj"
        version = "0.0.1"
        """))

    entry = spec.get("entry")
    if entry and spec.get("complete", True):
        entry_path = os.path.join(root, entry)
        if os.path.exists(entry_path):
            with open(entry_path, "r", encoding="utf-8") as f:
                code = f.read()
        else:
            code = ""
        code = await _llm_complete(code, spec.get("goal", ""))
        _write(entry_path, code)

    cmd = [sys.executable, entry] if entry else [sys.executable, "-c", "print('ok')"]
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=30)

    outputs: List[str] = []
    for dirpath, _, files in os.walk(root):
        for fn in files:
            rel = os.path.relpath(os.path.join(dirpath, fn), root)
            outputs.append(rel)

    return {
        "project_root": os.path.abspath(root),
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "outputs": outputs,
    }
