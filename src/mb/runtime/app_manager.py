import asyncio
import json
import os
import zipfile
import shutil
import subprocess
import sys
import time
from typing import Dict, Any, Optional, List
import structlog

# Configure structured logging to a file
os.makedirs("metadata/logs", exist_ok=True)
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.WriteLoggerFactory(file=open("metadata/logs/app_manager.log", "a")),
)
log = structlog.get_logger()

APPS_DIR = os.getenv("MB_APPS_DIR", "apps")

class AppProcess:
    """Manages a single app's process and its lifecycle."""
    def __init__(self, name: str, cmd: List[str], cwd: str, env: Dict[str, str]):
        self.name = name
        self.cmd = cmd
        self.cwd = os.path.abspath(cwd)
        self.env = env
        self.proc: Optional[subprocess.Popen] = None
        self.started_at: Optional[float] = None
        self.stdout_path: Optional[str] = None
        self.stderr_path: Optional[str] = None

    def start(self):
        """Starts the process and sets up async log pumps."""
        if self.proc and self.proc.poll() is None:
            log.info({"event": "process_already_running", "app": self.name})
            return
        
        self.started_at = time.time()
        log_dir = os.path.join(self.cwd, "_logs")
        os.makedirs(log_dir, exist_ok=True)
        self.stdout_path = os.path.join(log_dir, "stdout.log")
        self.stderr_path = os.path.join(log_dir, "stderr.log")

        try:
            self.proc = subprocess.Popen(
                self.cmd,
                cwd=self.cwd,
                env={**os.environ, **self.env},
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            log.info({"event": "process_spawned", "app": self.name, "pid": self.proc.pid, "cmd": self.cmd})
        except Exception as e:
            try:
                with open(self.stderr_path, "a", encoding="utf-8") as f:
                    f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [start-error] Failed to spawn process: {e}\n")
            except Exception as log_err:
                log.error({"event": "log_write_failed", "app": self.name, "error": str(log_err)})
            log.error({"event": "process_spawn_failed", "app": self.name, "error": str(e), "cmd": self.cmd, "cwd": self.cwd})
            raise

        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._pump(self.proc.stdout, self.stdout_path))
            loop.create_task(self._pump(self.proc.stderr, self.stderr_path))
        except RuntimeError:
            log.warning({"event": "no_event_loop", "app": self.name, "message": "Async log pumps skipped"})

    async def _pump(self, stream, path):
        """Asynchronously reads from a stream and writes to a file."""
        try:
            with open(path, "a", encoding="utf-8") as f:
                while True:
                    line = await asyncio.get_running_loop().run_in_executor(None, stream.readline)
                    if not line:
                        break
                    f.write(line)
                    f.flush()
        except Exception as e:
            log.error({"event": "log_pump_error", "app": self.name, "path": path, "error": str(e)})

    def stop(self):
        """Stops the process gracefully, then forcefully if needed."""
        if self.proc and self.proc.poll() is None:
            log.info({"event": "process_stopping", "app": self.name, "pid": self.proc.pid})
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                log.warning({"event": "process_killed", "app": self.name, "pid": self.proc.pid})
            log.info({"event": "process_stopped", "app": self.name})

    def status(self):
        """Returns the current status of the process."""
        rc = None if not self.proc else self.proc.poll()
        return {
            "running": self.proc is not None and rc is None,
            "returncode": rc,
            "uptime": (time.time() - self.started_at) if self.started_at else 0,
            "stdout_path": self.stdout_path,
            "stderr_path": self.stderr_path,
            "pid": self.proc.pid if self.proc else None
        }

class AppManager:
    """Manages the installation, uninstallation, and runtime of all apps."""
    def __init__(self):
        os.makedirs(APPS_DIR, exist_ok=True)
        self.apps: Dict[str, Dict[str, Any]] = {}
        self.procs: Dict[str, AppProcess] = {}
        self._supervisor_task: Optional[asyncio.Task] = None
        self._retry: Dict[str, Dict[str, Any]] = {}
        log.info({"event": "app_manager_initialized", "apps_dir": APPS_DIR})

    def install(self, pkg_path: str) -> Dict[str, Any]:
        """Installs a new app from a .mbpkg zip file."""
        try:
            with zipfile.ZipFile(pkg_path, "r") as z:
                with z.open("manifest.json") as f:
                    manifest = json.loads(f.read().decode("utf-8"))
            name = manifest["name"]
            dst = os.path.abspath(os.path.join(APPS_DIR, name))
            if os.path.exists(dst): shutil.rmtree(dst)
            os.makedirs(dst, exist_ok=True)
            with zipfile.ZipFile(pkg_path, "r") as z: z.extractall(dst)
            self.apps[name] = manifest
            log.info({"event": "app_installed", "app": name, "path": dst})
            return {"installed": name, "path": dst, "manifest": manifest}
        except Exception as e:
            log.error({"event": "install_failed", "pkg_path": pkg_path, "error": str(e)})
            raise RuntimeError(f"Failed to install package: {e}")

    def uninstall(self, name: str):
        """Uninstalls and removes an app."""
        self.stop(name)
        path = os.path.abspath(os.path.join(APPS_DIR, name))
        if os.path.exists(path): shutil.rmtree(path)
        self.apps.pop(name, None)
        self.procs.pop(name, None)
        self._retry.pop(name, None)
        log.info({"event": "app_uninstalled", "app": name})
        return {"uninstalled": name}

    def start(self, name: str):
        """Starts an app, setting its process and environment."""
        m = self._manifest(name)
        path = os.path.abspath(os.path.join(APPS_DIR, name))
        entry = m.get("entry", "app/main.py")
        entry_abs = os.path.join(path, entry)

        if not os.path.exists(entry_abs):
            log.error({"event": "entry_point_missing", "app": name, "path": entry_abs})
            raise FileNotFoundError(f"Entry point not found: {entry_abs}")
        
        cmd = [sys.executable, entry_abs]
        env = m.get("env", {})
        log.info({
            "event": "app_starting",
            "app": name,
            "cmd": " ".join(cmd),
            "cwd": path,
            "env_overrides": env
        })

        proc = AppProcess(name, cmd, path, env)
        proc.start()
        self.procs[name] = proc
        self._retry.pop(name, None)
        log.info({"event": "app_started", "app": name, "pid": proc.proc.pid if proc.proc else "n/a"})
        return {"started": name}

    def stop(self, name: str):
        """Stops a running app."""
        p = self.procs.get(name)
        if p: p.stop()
        self._retry.pop(name, None)
        log.info({"event": "app_stopped", "app": name})
        return {"stopped": name}

    def status(self, name: Optional[str] = None):
        """Returns the status of a specific app or all apps."""
        if name:
            p = self.procs.get(name)
            s = p.status() if p else {"running": False, "returncode": None, "uptime": 0}
            return {"name": name, "status": s}
        out: Dict[str, Any] = {}
        for n in self.apps.keys():
            out[n] = self.status(n)
        return out

    def list(self):
        """Lists all installed apps."""
        return [{"name": n, "manifest": self._manifest(n)} for n in self.apps.keys()]

    def _manifest(self, name: str):
        """Loads a manifest from disk."""
        if name in self.apps: return self.apps[name]
        mf = os.path.join(APPS_DIR, name, "manifest.json")
        if os.path.exists(mf):
            with open(mf, "r", encoding="utf-8") as f:
                self.apps[name] = json.load(f)
                return self.apps[name]
        log.error({"event": "manifest_missing", "app": name, "path": mf})
        raise FileNotFoundError(f"No manifest for {name}")

    async def start_supervisor(self, interval: float = 2.0, max_retries: int = 8):
        """Starts the background supervisor loop."""
        async def loop():
            while True:
                for name, proc in list(self.procs.items()):
                    if not self.apps.get(name, {}).get("loop", False):
                        continue
                    running = proc.proc is not None and proc.proc.poll() is None
                    if not running:
                        meta = self._retry.setdefault(name, {"retries": 0, "last": 0.0})
                        r = meta["retries"]
                        if r >= max_retries:
                            log.error({"event": "max_retries_reached", "app": name, "retries": r, "max_retries": max_retries})
                            continue
                        delay = min(60, 2 ** r)
                        if time.time() - meta["last"] >= delay:
                            log.info({"event": "app_restarting", "app": name, "attempt": r + 1, "max_retries": max_retries, "delay": delay})
                            try:
                                proc.start()
                                meta["retries"] += 1
                                meta["last"] = time.time()
                            except Exception as e:
                                log.error({"event": "restart_failed", "app": name, "error": str(e)})
                                meta["last"] = time.time()
                await asyncio.sleep(interval)
        
        if not self._supervisor_task:
            self._supervisor_task = asyncio.create_task(loop())
            log.info({"event": "supervisor_started"})
