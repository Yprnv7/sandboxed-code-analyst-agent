"""Tests for stateful multi-turn sessions and agent self-healing loops."""

from src.agent.analyst import CodeAnalystAgent
from src.agent.session import AgentSession
from src.sandbox.models import ExecutionStatus


def test_session_state_persistence() -> None:
    session = AgentSession("test-s1")
    session.namespace["df_shape"] = (1000, 5)
    session.namespace["total_sales"] = 1250000.50

    state = session.get_state()
    assert state.session_id == "test-s1"
    assert len(state.variables) == 2
    var_names = [v.name for v in state.variables]
    assert "df_shape" in var_names
    assert "total_sales" in var_names

    session.clear()
    state_after = session.get_state()
    assert len(state_after.variables) == 0


def test_multi_turn_state_in_agent() -> None:
    agent = CodeAnalystAgent()

    # Turn 1: define variable
    turn1 = agent.run_turn(
        session_id="session-analyst-1",
        prompt="Initialize transaction volume array",
        initial_code="import numpy as np\nvolumes = np.array([100, 200, 300, 400])",
    )
    assert turn1.execution_result.status == ExecutionStatus.SUCCESS

    # Turn 2: use variable from Turn 1 without re-importing or re-defining
    turn2 = agent.run_turn(
        session_id="session-analyst-1",
        prompt="Compute average transaction volume",
        initial_code="avg_vol = float(np.mean(volumes))\nprint(f'Average: {avg_vol}')",
    )
    assert turn2.execution_result.status == ExecutionStatus.SUCCESS
    assert "Average: 250.0" in turn2.execution_result.stdout


def test_agent_self_healing_name_error() -> None:
    agent = CodeAnalystAgent()

    # Intentionally omitted import numpy as np
    buggy_code = "data = np.array([1, 2, 3])\nresult = float(np.sum(data))"

    resp = agent.run_turn(
        session_id="session-heal",
        prompt="Sum array using numpy",
        initial_code=buggy_code,
    )

    # Agent should have diagnosed NameError and prepended 'import numpy as np'
    assert resp.was_repaired is True
    assert resp.repair_attempts == 1
    assert resp.execution_result.status == ExecutionStatus.SUCCESS
    assert "import numpy as np" in resp.generated_code
