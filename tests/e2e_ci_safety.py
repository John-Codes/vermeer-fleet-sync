"""E2E: the tools surface cannot write to Samsara; CI jobs cannot edit code."""

import asyncio
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_has_no_samsara_write_tool():
    """The only Samsara tool in the catalog is the read-only status tool."""
    from vermeer_sync.tools.schemas import TOOLS

    names = [tool["function"]["name"] for tool in TOOLS]
    assert [n for n in names if "samsara" in n] == ["get_samsara_status"]


def test_trigger_sync_refused_without_writes():
    """The single write tool stays gated by --allow-writes."""
    from vermeer_sync.tools.dispatch import dispatch

    result = asyncio.run(dispatch("trigger_sync", {}, allow_writes=False))
    assert "requires --allow-writes" in result["error"]


def test_sync_runner_cannot_reach_samsara():
    """Even an allowed sync never touches the Samsara bridge."""
    import vermeer_sync.sync.runner as runner

    source = Path(runner.__file__).read_text(encoding="utf-8")
    assert "samsara" not in source.lower()


def test_workflows_read_only_and_no_code_edits():
    """Every workflow: contents read, no pushes/commits, no agent/tools writes."""
    workflows = list((ROOT / ".github" / "workflows").glob("*.yml"))
    assert len(workflows) >= 5
    for path in workflows:
        text = path.read_text(encoding="utf-8")
        doc = yaml.safe_load(text)
        assert doc["permissions"]["contents"] == "read", path.name
        assert "pull_request_target" not in text, path.name
        assert "git push" not in text and "git commit" not in text, path.name
        assert "vermeer-sync agent" not in text, path.name
        assert "agent --allow-writes" not in text, path.name
        assert "tools call" not in text, path.name
