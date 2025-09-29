import tempfile, subprocess, os, shlex
from typing import List, Tuple
from core.utils import get_logger

log = get_logger(__name__)

def run_isolated(cmd: str, cwd: str | None = None, env: dict | None = None) -> Tuple[int, str, str]:
    # Very minimal; extend with job objects on Windows or namespaces on Linux
    proc = subprocess.Popen(shlex.split(cmd), cwd=cwd, env=env or os.environ.copy(),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = proc.communicate()
    return proc.returncode, out, err
