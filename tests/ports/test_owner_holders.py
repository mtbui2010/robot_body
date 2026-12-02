"""Public building blocks of terminate-by-port that sim repos reuse instead of copying (/proc scan)."""
import os
import socket

from robot_body.ports import owner


def listening_socket():
    """A TCP socket in LISTEN state on a free local port."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))  # port 0: the kernel picks a free one
    sock.listen()
    return sock, sock.getsockname()[1]


def test_holders_of_a_listening_port_are_this_process():
    sock, port = listening_socket()
    try:
        pids, taken = owner.listener_pids(port)
    finally:
        sock.close()
    assert taken is True
    assert pids == [os.getpid()]


def test_holders_of_a_free_port_are_none_and_not_taken():
    sock, port = listening_socket()
    sock.close()  # now nobody listens
    assert owner.listener_pids(port) == ([], False)


def test_process_argv_and_environ_are_lists_of_text():
    assert any(part for part in owner.process_argv(os.getpid()))
    # /proc shows the environment the process started with: PATH is there on any test runner
    assert any(entry.startswith("PATH=") for entry in owner.process_environ(os.getpid()))


def test_unreadable_process_gives_empty_lists():
    assert owner.process_argv(2 ** 22 + 12345) == []  # no such pid
    assert owner.process_environ(2 ** 22 + 12345) == []
