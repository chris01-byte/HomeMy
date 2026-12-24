"""What the tests of the whole software lean on."""

from e2e_support import free_udp_ports, own_domain


def test_a_simulated_device_never_gets_a_port_that_ros_takes():
    ports = free_udp_ports(50)
    assert len(set(ports)) == 50
    assert 1024 <= min(ports) and max(ports) < 7400


def test_two_simulated_robots_never_share_a_ros_domain():
    domains = [own_domain() for _ in range(99)]
    assert len(set(domains)) == 99
    assert 101 <= min(domains) and max(domains) <= 199
