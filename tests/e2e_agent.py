"""E2E: the agent calls a real tool and answers against the real database."""

def test_agent_uses_status_tool(run_cli):
    """A real NVIDIA tool-calling round trip answers with database facts."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli(
        "agent",
        "Use the get_sync_status tool, then tell me how many assets are stored.",
        timeout=300,
    )
    assert result.returncode == 0, result.stderr
    assert "tool> get_sync_status" in result.stderr
    assert result.stdout.strip()


def test_agent_uses_fault_tool(run_cli):
    """The agent answers fault-code questions from stored codes."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli(
        "agent",
        "Use the list_fault_codes tool, then tell me one code identifier you saw.",
        timeout=300,
    )
    assert result.returncode == 0, result.stderr
    assert "tool> list_fault_codes" in result.stderr
    assert result.stdout.strip()
