"""What the tests of the whole software lean on."""

import rclpy

from e2e_support import free_udp_ports, own_domain, story


def taken():
    return {int(line.split()[1].split(":")[1], 16) for line in open("/proc/net/udp").read().splitlines()[1:]}


def test_a_simulated_device_never_gets_a_port_that_ros_takes():
    before, context = taken(), rclpy.Context()
    rclpy.init(context=context, domain_id=own_domain())
    node = rclpy.create_node("takes_ports", context=context)
    try:
        ros = taken() - before
    finally:
        node.destroy_node()
        rclpy.shutdown(context=context)
    ports = free_udp_ports(400)
    assert len(set(ports)) == 400 and min(ports) >= 1024
    assert ros and max(ports) < min(ros)


def test_the_story_of_a_failed_drive_is_not_pushed_out_by_two_warnings_that_take_turns(tmp_path):
    """The costmap said 110 times that nothing came from the L2, and the line of the filter that said why was gone."""

    log = tmp_path / "launch.log"
    said = ["[l2_filter-9] [WARN] [1000.500000000] [l2_filter]: L2 filter no_joint_state: no present position of: links",
            "[ERROR] [sim_l2-7]: process has died [pid 71, exit code 1, cmd 'sim_l2']"]
    for second in range(200):
        for topic in ("/l2/standing_out", "/l2/clearing"):
            said.append(f"[planner_server-3] [WARN] [{1001 + second}.000000000] [global_costmap.global_costmap]: The {topic} "
                        f"observation buffer has not been updated for {second}.99 seconds")
    log.write_text("\n".join(said), encoding="utf-8")
    told = story(str(log)).splitlines()
    assert len(told) == 4
    assert "no present position of: links" in told[0] and "has died" in told[1]
    assert told[2].endswith("(200 times until 1200.0)")


def test_two_simulated_robots_never_share_a_ros_domain():
    domains = [own_domain() for _ in range(99)]
    assert len(set(domains)) == 99
    assert 101 <= min(domains) and max(domains) <= 199
