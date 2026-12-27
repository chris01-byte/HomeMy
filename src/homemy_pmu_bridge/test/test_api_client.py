"""The client of the local interface against a small server, without ROS and without the PMU service."""
import json
import socket
import threading
import time

from homemy_pmu_bridge.api_client import ApiClient


def server(path, n):
    """Sends one status at the very moment of each of n connections, and keeps them open."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(path)
    s.listen(1)
    kept = []

    def serve():
        for number in range(n):
            c = s.accept()[0]
            c.sendall((json.dumps({"op": "status", "number": number}) + "\n").encode())
            kept.append(c)
    threading.Thread(target=serve, daemon=True).start()
    return kept


def test_nothing_is_heard_before_the_start(tmp_path):
    """The reader once called a node that was not complete yet, died of it, and the bridge stayed deaf (2026-12-27)."""
    path, heard = str(tmp_path / "s"), []
    kept = server(path, 1)
    client = ApiClient(path, heard.append)
    time.sleep(0.2)
    assert not heard and not client.connected
    client.start()
    end = time.monotonic() + 5
    while not heard and time.monotonic() < end:
        time.sleep(0.01)
    assert heard == [{"op": "status", "number": 0}] and client.connected
    client.close()
    for c in kept:
        c.close()


def test_an_error_in_the_callback_does_not_make_it_deaf(tmp_path, capfd):
    path, heard = str(tmp_path / "s"), []
    kept = server(path, 2)

    def on_message(msg):
        heard.append(msg["number"])
        if msg["number"] == 0:
            raise AttributeError("planted")
    client = ApiClient(path, on_message).start()
    end = time.monotonic() + 5
    while heard != [0, 1] and time.monotonic() < end:
        time.sleep(0.01)
    assert heard == [0, 1] and client.connected
    assert "planted" in capfd.readouterr().err                     # and it can be read in the journal
    client.close()
    for c in kept:
        c.close()
