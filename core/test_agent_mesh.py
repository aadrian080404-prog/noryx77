import pytest

from core.agent_router import AgentRole, AgentNode, AgentTask, AgentMesh


def test_mesh_routes_round_robin_within_role():
    mesh = AgentMesh()
    mesh.register(AgentNode("agent-a", AgentRole.RESEARCH))
    mesh.register(AgentNode("agent-b", AgentRole.RESEARCH))
    mesh.register(AgentNode("agent-c", AgentRole.CODE))

    task = AgentTask("task-1", "research topic", AgentRole.RESEARCH)
    assert mesh.route(task).agent_id == "agent-a"
    assert mesh.route(task).agent_id == "agent-b"
    assert mesh.route(task).agent_id == "agent-a"


def test_mesh_cursors_are_independent_by_role():
    mesh = AgentMesh()
    mesh.register(AgentNode("research-a", AgentRole.RESEARCH))
    mesh.register(AgentNode("research-b", AgentRole.RESEARCH))
    mesh.register(AgentNode("code-a", AgentRole.CODE))

    research = AgentTask("r", "research", AgentRole.RESEARCH)
    code = AgentTask("c", "implement", AgentRole.CODE)
    assert mesh.route(research).agent_id == "research-a"
    assert mesh.route(code).agent_id == "code-a"
    assert mesh.route(research).agent_id == "research-b"


def test_mesh_rejects_duplicate_and_missing_role():
    mesh = AgentMesh()
    node = AgentNode("agent-a", AgentRole.RESEARCH)
    mesh.register(node)
    with pytest.raises(ValueError, match="invalid_or_duplicate_agent"):
        mesh.register(node)
    with pytest.raises(LookupError, match="no_authorized_agent"):
        mesh.route(AgentTask("task-2", "secure", AgentRole.SECURITY))
