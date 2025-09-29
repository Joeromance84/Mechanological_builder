import asyncio
from mb.ai_system_core import PersistentKnowledgeBase, BaseAIAgent, AIAgentManager, BuilderAgent

async def main():
    pkb = PersistentKnowledgeBase()
    manager = AIAgentManager(pkb)
    
    coldwar_agent = BaseAIAgent(role="ColdWarEngineer", pkb=pkb)
    modern_agent = BaseAIAgent(role="ModernDeveloper", pkb=pkb)
    builder_agent = BuilderAgent(role="BuilderAgent", pkb=pkb)
    
    manager.register_agent(coldwar_agent)
    manager.register_agent(modern_agent)
    manager.register_agent(builder_agent)
    
    goal_id = pkb.save_goal({
        "description": "Build robust automation system"
    })
    task_id = pkb.save_task({
        "description": "Run pytest",
        "assigned_to": "BuilderAgent",
        "status": "in_progress",
        "command": "pytest --cache-clear --cov=src/mb/engines --cov-report=term-missing -v"
    })
    
    print(f"Saved goal id: {goal_id}")
    print(f"Saved task id: {task_id}")
    
    msg1 = {"from": "ColdWarEngineer", "content": "Started PKB implementation."}
    coldwar_agent.send_message(modern_agent, msg1)
    msg2 = {"from": "ModernDeveloper", "content": "Prepping test environment."}
    modern_agent.send_message(builder_agent, msg2)
    msg3 = {"from": "BuilderAgent", "content": "Executing test suite."}
    builder_agent.send_message(coldwar_agent, msg3)
    
    builder_agent.add_task({
        "description": "Run pytest",
        "command": "pytest --cache-clear --cov=src/mb/engines --cov-report=term-missing -v"
    })
    
    await manager.run_all()
    
    for task in builder_agent.task_queue:
        result = await builder_agent.execute_task(task)
        print(f"Task result: {result}")
    
    events = pkb.get_events()
    print("\nEvent log from PKB:")
    for e in events:
        print(e)

if __name__ == "__main__":
    asyncio.run(main())
