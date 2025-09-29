import json
import os
import asyncio
import subprocess
from typing import Any, Dict, List, Optional
from pathlib import Path
from datetime import datetime
import uuid

class PersistentKnowledgeBase:
    """Persistent storage for goals, tasks, events, and snapshots."""
    def __init__(self, storage_path: str = "persistent_kb.json"):
        self.storage_path = storage_path
        self.data = {
            "goals": {},
            "tasks": {},
            "events": [],
            "snapshots": {}
        }
        self._load()

    def _load(self):
        """Load data from JSON file if it exists."""
        try:
            if os.path.exists(self.storage_path):
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
        except json.JSONDecodeError:
            pass  # Initialize empty if file is corrupt

    def _save(self):
        """Atomically save data to JSON file."""
        temp_path = f"{self.storage_path}.tmp"
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2)
        os.replace(temp_path, self.storage_path)

    def save_goal(self, goal: Dict[str, Any]) -> str:
        """Save a goal and return its ID."""
        goal_id = str(uuid.uuid4())
        self.data["goals"][goal_id] = {
            "id": goal_id,
            "created_at": datetime.utcnow().isoformat(),
            **goal
        }
        self._save()
        return goal_id

    def get_goals(self) -> Dict[str, Dict[str, Any]]:
        """Retrieve all goals."""
        return self.data["goals"]

    def save_task(self, task: Dict[str, Any]) -> str:
        """Save a task and return its ID."""
        task_id = str(uuid.uuid4())
        self.data["tasks"][task_id] = {
            "id": task_id,
            "created_at": datetime.utcnow().isoformat(),
            **task
        }
        self._save()
        return task_id

    def get_tasks(self) -> Dict[str, Dict[str, Any]]:
        """Retrieve all tasks."""
        return self.data["tasks"]

    def save_snapshot(self, snapshot: Dict[str, Any]) -> str:
        """Save a snapshot and return its ID."""
        snapshot_id = str(uuid.uuid4())
        self.data["snapshots"][snapshot_id] = {
            "id": snapshot_id,
            "created_at": datetime.utcnow().isoformat(),
            **snapshot
        }
        self._save()
        return snapshot_id

    def get_snapshots(self) -> Dict[str, Dict[str, Any]]:
        """Retrieve all snapshots."""
        return self.data["snapshots"]

    def log_event(self, event: Dict[str, Any]):
        """Log an event to the persistent store."""
        self.data["events"].append({
            "id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            **event
        })
        self._save()

    def get_events(self) -> List[Dict[str, Any]]:
        """Retrieve all events."""
        return self.data["events"]

class BaseAIAgent:
    """Base class for role-based AI agents with persistent memory."""
    def __init__(self, role: str, pkb: PersistentKnowledgeBase):
        self.role = role
        self.pkb = pkb
        self.inbox = []
        self.memory = []

    def send_message(self, recipient: 'BaseAIAgent', message: Dict[str, Any]):
        """Send a message to another agent."""
        message = {
            "from": self.role,
            "to": recipient.role,
            "content": message.get("content"),
            "timestamp": datetime.utcnow().isoformat()
        }
        recipient.inbox.append(message)
        self.pkb.log_event({
            "type": "message_sent",
            "from": self.role,
            "to": recipient.role,
            "content": message["content"]
        })

    async def process_messages(self):
        """Process all messages in the inbox asynchronously."""
        while self.inbox:
            message = self.inbox.pop(0)
            self.memory.append(message)
            self.pkb.log_event({
                "type": "message_processed",
                "agent": self.role,
                "message": message
            })
            print(f"{self.role} processed message from {message['from']}: {message['content']}")

class BuilderAgent(BaseAIAgent):
    """Specialized agent for managing build and test workflows."""
    def __init__(self, role: str, pkb: PersistentKnowledgeBase):
        super().__init__(role, pkb)
        self.task_queue = []
        self.load_tasks()

    def load_tasks(self):
        """Load pending tasks from PKB."""
        tasks = self.pkb.get_tasks()
        self.task_queue = [task for task in tasks.values() if task["status"] == "in_progress" and task["assigned_to"] == self.role]

    def add_task(self, task: Dict[str, Any]):
        """Add a task to queue and PKB."""
        task_id = self.pkb.save_task({**task, "status": "in_progress", "assigned_to": self.role})
        self.task_queue.append(self.pkb.get_tasks()[task_id])
        self.pkb.log_event({
            "type": "task_added",
            "agent": self.role,
            "task_id": task_id
        })

    async def execute_task(self, task: Dict[str, Any], max_retries: int = 3):
        """Execute a task with retries."""
        for attempt in range(max_retries):
            try:
                process = await asyncio.create_subprocess_shell(
                    task["command"],
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, stderr = await process.communicate()
                result = {
                    "type": "task_executed",
                    "agent": self.role,
                    "command": task["command"],
                    "stdout": stdout.decode(),
                    "stderr": stderr.decode(),
                    "returncode": process.returncode
                }
                self.pkb.log_event(result)
                self.pkb.get_tasks()[task["id"]]["status"] = "completed"
                self.pkb._save()
                self.memory.append(result)
                return result
            except Exception as e:
                if attempt == max_retries - 1:
                    error = {
                        "type": "task_failed",
                        "agent": self.role,
                        "command": task["command"],
                        "error": str(e)
                    }
                    self.pkb.log_event(error)
                    self.pkb.get_tasks()[task["id"]]["status"] = "failed"
                    self.pkb._save()
                    self.memory.append(error)
                    raise
                await asyncio.sleep(1)

class AIAgentManager:
    """Manages multiple AI agents and coordinates their execution."""
    def __init__(self, pkb: PersistentKnowledgeBase):
        self.pkb = pkb
        self.agents = {}

    def register_agent(self, agent: BaseAIAgent):
        """Register an agent with the manager."""
        self.agents[agent.role] = agent
        self.pkb.log_event({
            "type": "agent_registered",
            "agent": agent.role
        })

    async def run_all(self):
        """Run message processing for all agents concurrently."""
        tasks = [asyncio.create_task(agent.process_messages()) for agent in self.agents.values()]
        await asyncio.gather(*tasks)
