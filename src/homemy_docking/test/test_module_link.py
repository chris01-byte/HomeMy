"""The line to the charge module, over a pair of virtual ports."""

import os
import pty
import select
import time
import tty

from homemy_docking.module_link import ModuleState, NoModule, SerialModule, read_line, wish_line


def test_reads_what_the_module_says():
    assert read_line("state supplied=1 stop=0 hold=1 ntc=23.4") == ModuleState(True, False, True, 23.4)
    assert read_line("state supplied=0 stop=0 hold=0 ntc=none version=1") == ModuleState(False, False, False, None)
    for wrong in ("", "hello", "state", "state supplied=1", "state supplied=1 stop=0 hold=0 ntc=warm", "state nonsense"):
        assert read_line(wrong) is None
    assert wish_line(True, False) == "want stop=1 hold=0\n"


def test_nobody_there():
    module = NoModule()
    module.want(True, True)
    assert not module.heard and module.state == ModuleState()


class Module:
    """The other end of the line."""

    def __init__(self, link):
        self.master, slave = pty.openpty()
        tty.setraw(slave)
        if link.is_symlink():
            link.unlink()
        link.symlink_to(os.ttyname(slave))
        self.slave, self.heard = slave, b""

    def says(self, line):
        os.write(self.master, line.encode() + b"\r\n")

    def hears(self):
        while select.select([self.master], [], [], 0.0)[0]:
            self.heard += os.read(self.master, 256)
        return self.heard.decode().split("\n")

    def unplugged(self):
        os.close(self.slave)
        os.close(self.master)


def until(true, seconds=4.0):
    end = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < end
        time.sleep(0.01)


def test_the_line_over_a_port_that_comes_and_goes(tmp_path):
    port, told = tmp_path / "module", []
    link = SerialModule(str(port), told.append)
    try:
        until(lambda: told)
        assert not link.heard and "no charge module" in told[0]
        module = Module(port)
        link.want(True, False)
        until(lambda: "want stop=1 hold=0" in module.hears())
        module.says("garbage")
        module.says("state supplied=1 stop=1 hold=0 ntc=21.0")
        until(lambda: link.heard)
        assert link.state == ModuleState(True, True, False, 21.0)
        time.sleep(1.1)
        assert not link.heard and not link.state.supplied       # silent: as good as unplugged
        assert module.hears().count("want stop=1 hold=0") >= 3  # said again and again, for the module forgets it
        module.unplugged()
        again = Module(port)
        until(lambda: again.says("state supplied=0 stop=0 hold=0 ntc=none") or time.sleep(0.05) or link.heard)
    finally:
        link.close()
    assert not link.thread.is_alive()
