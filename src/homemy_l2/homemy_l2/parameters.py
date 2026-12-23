"""ROS parameters that take whole numbers where a float is meant, as in 'self_release_after: 0'."""

from rcl_interfaces.msg import ParameterDescriptor


def parameter(node, name, default):
    if not isinstance(default, float):
        return node.declare_parameter(name, default).value
    value = node.declare_parameter(name, default, ParameterDescriptor(dynamic_typing=True)).value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"parameter {name} must be a number, got {value!r}")
    return float(value)
