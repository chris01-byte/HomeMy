"""What the tests of the whole software lean on."""

from e2e_support import free_udp_ports


def test_a_simulated_device_never_gets_a_port_that_ros_takes():
    ports = free_udp_ports(50)
    assert len(set(ports)) == 50
    assert 1024 <= min(ports) and max(ports) < 7400
