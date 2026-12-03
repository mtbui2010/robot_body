"""A shell whose primary group is not the user's (`newgrp docker`) cannot read their listeners:
the port tool then runs itself again under the user's login group, once."""
import pytest

from robot_body.ports import owner


@pytest.fixture
def world(monkeypatch):
    """Fake /proc and process facts; `world.calls` collects what would be run."""
    class World:
        calls, hidden, egid = [], True, 4242

    def listeners(port):
        return ([], True) if World.hidden else ([111], True)

    World.calls = []
    monkeypatch.setattr(owner, "listener_pids", listeners)
    monkeypatch.setattr(owner.os, "getegid", lambda: World.egid)
    monkeypatch.setattr(owner, "_login_group", lambda: (1000, "me"))
    monkeypatch.setattr(owner.shutil, "which", lambda name: "/usr/bin/sg")
    monkeypatch.setattr(owner.subprocess, "call",
                        lambda cmd, env=None: World.calls.append((cmd, env)) or 0)
    monkeypatch.delenv(owner.REGROUPED_KEY, raising=False)
    return World


def test_hidden_listener_and_other_primary_group_reruns_under_the_login_group(world):
    assert owner.main(["kill", "--port", "8287", "--grace", "1"]) == 0
    (command, env), = world.calls
    assert command[:3] == ["sg", "me", "-c"]
    assert "robot_body.ports.owner kill --port 8287 --grace 1" in command[3]
    assert env[owner.REGROUPED_KEY] == "1"


def test_run_guard_is_rerun_too(world):
    owner.main(["kill", "--port", "8287", "--ask"])
    assert "--ask" in world.calls[0][0][3]


def test_no_rerun_when_the_group_is_already_the_login_group(world):
    world.egid = 1000
    assert owner.main(["kill", "--port", "8287"]) == 3  # really another user: say so, as before
    assert world.calls == []


def test_no_second_rerun(world, monkeypatch):
    monkeypatch.setenv(owner.REGROUPED_KEY, "1")
    assert owner.main(["kill", "--port", "8287"]) == 3
    assert world.calls == []


def test_no_rerun_without_sg(world, monkeypatch):
    monkeypatch.setattr(owner.shutil, "which", lambda name: None)
    assert owner.main(["kill", "--port", "8287"]) == 3
    assert world.calls == []


def test_a_group_without_a_name_is_not_a_crash(world, monkeypatch):
    def missing():
        raise KeyError("no such group")  # a broken user database (e.g. LDAP)

    monkeypatch.setattr(owner, "_login_group", missing)
    assert owner.main(["kill", "--port", "8287"]) == 3
    assert world.calls == []


def test_unreadable_holder_says_why_and_what_to_do(world, monkeypatch, capsys):
    world.egid = 1000  # not a group problem: another user holds the port
    monkeypatch.setattr(owner, "_listening_uids", lambda port: {0}, raising=False)
    monkeypatch.setattr(owner.os, "getuid", lambda: 1001)
    for extra in ([], ["--ask"]):
        assert owner.main(["kill", "--port", "8287", *extra]) == 3
        out = capsys.readouterr().out
        assert "uid 0" in out and "you are uid 1001" in out, out
        assert "sudo ss -ltnp 'sport = :8287'" in out, out
