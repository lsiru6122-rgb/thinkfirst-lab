import pytest
from runner.docker_engine import DockerSandbox, SandboxUnavailable


def test_failed_requalification_prevents_further_execution(monkeypatch):
    sandbox = object.__new__(DockerSandbox)
    sandbox.available = True
    operations = []

    def probe(mode, _payload):
        operations.append(mode)
        return {"file_denied": True, "network_denied": True, "process_denied": True, "memory_denied": False}

    monkeypatch.setattr(sandbox, "container", probe)
    with pytest.raises(SandboxUnavailable, match="isolation probe failed"):
        sandbox.check()
    with pytest.raises(SandboxUnavailable, match="qualification is unavailable"):
        sandbox.execute("def exercise(): return 1", "exercise", [], False)
    assert operations == ["probe"]
