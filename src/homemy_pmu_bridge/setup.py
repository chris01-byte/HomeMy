from setuptools import setup

package_name = "homemy_pmu_bridge"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="HomeMy",
    maintainer_email="maintainer@homemy.invalid",
    description="ROS 2 side of the HomeMy power management unit",
    license="Proprietary",
    tests_require=["pytest"],
    entry_points={"console_scripts": ["pmu_bridge = homemy_pmu_bridge.node:main"]},
)
