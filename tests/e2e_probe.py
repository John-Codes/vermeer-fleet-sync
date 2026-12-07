"""E2E: probe calls the real Vermeer API without touching MongoDB."""

def test_probe_health_returns_200(run_cli):
    """The health probe authenticates and reports HTTP 200."""
    result = run_cli("probe", "--path", "/health")
    assert result.returncode == 0, result.stderr
    assert "HTTP 200" in result.stdout
    assert "External-API" in result.stdout


def test_probe_token_only(run_cli):
    """Token verification works without issuing an API call."""
    result = run_cli("probe", "--token-only")
    assert result.returncode == 0, result.stderr
    assert "token ok:" in result.stdout
