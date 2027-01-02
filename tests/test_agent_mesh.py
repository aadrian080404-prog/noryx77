import pytest

from core.agent_mesh import AgentMesh, AgentNode, AgentRole, AgentTask


def test_agent_mesh_round_robin_is_deterministic_per_role():
    mesh = AgentMesh()
    mesh.register(AgentNode("code-a", AgentRole.CODE))
    mesh.register(AgentNode("code-b", AgentRole.CODE))
    mesh.register(AgentNode("research-a", AgentRole.RESEARCH))

    task = lambda task_id: AgentTask(task_id, "bounded code review", AgentRole.CODE)
    selected = [mesh.route(task(f"task-{index}")).agent_id for index in range(5)]

    assert selected == ["code-a", "code-b", "code-a", "code-b", "code-a"]
    assert mesh.route(AgentTask("research-1", "inspect evidence", AgentRole.RESEARCH)).agent_id == "research-a"


def test_agent_mesh_rejects_duplicate_identity_and_invalid_role():
    mesh = AgentMesh()
    mesh.register(AgentNode("agent-a", AgentRole.VERIFIER))

    with pytest.raises(ValueError, match="duplicate_agent"):
        mesh.register(AgentNode("agent-a", AgentRole.SECURITY))

    with pytest.raises(ValueError, match="invalid_or_duplicate_agent"):
        mesh.register(AgentNode("agent-b", "security"))


def test_agent_mesh_does_not_fall_back_to_another_role():
    mesh = AgentMesh()
    mesh.register(AgentNode("security-a", AgentRole.SECURITY))

    with pytest.raises(LookupError, match="no_authorized_agent"):
        mesh.route(AgentTask("code-task", "review code", AgentRole.CODE))


def test_agent_mesh_rejects_malformed_task_before_routing():
    mesh = AgentMesh()
    mesh.register(AgentNode("code-a", AgentRole.CODE))

    with pytest.raises(ValueError, match="invalid_agent_task"):
        mesh.route(AgentTask("task-1", "x" * 2049, AgentRole.CODE))



def test_agent_mesh_concurrent_routing_preserves_role_cursor_fairness():
    from collections import Counter
    from concurrent.futures import ThreadPoolExecutor

    mesh = AgentMesh()
    for agent_id in ("code-a", "code-b", "code-c"):
        mesh.register(AgentNode(agent_id, AgentRole.CODE))

    def route(index):
        task = AgentTask(f"parallel-{index}", "bounded review", AgentRole.CODE)
        return mesh.route(task).agent_id

    with ThreadPoolExecutor(max_workers=12) as pool:
        selected = list(pool.map(route, range(90)))

    assert Counter(selected) == {"code-a": 30, "code-b": 30, "code-c": 30}
