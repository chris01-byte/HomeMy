from setuptools import find_packages, setup

PACKAGE = "homemy_l2"

setup(
    name=PACKAGE,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + PACKAGE]),
        ("share/" + PACKAGE, ["package.xml", "README.md", "LICENSE.unilidar_sdk2"]),
        ("share/" + PACKAGE + "/config", ["config/l2.yaml", "config/nav2_l2.yaml"]),
        ("share/" + PACKAGE + "/launch", ["launch/l2.launch.py"]),
    ],
    install_requires=["setuptools", "numpy", "pyyaml"],
    zip_safe=True,
    maintainer="HomeMy maintainer",
    maintainer_email="maintainer@homemy.invalid",
    description="Unitree L2 4D LiDAR for HomeMy: protocol, synthetic sensor and driver",
    license="All rights reserved",
    tests_require=["pytest"],
    entry_points={"console_scripts": [f"{PACKAGE} = {PACKAGE}.cli:main",
                                      f"l2_driver = {PACKAGE}.driver_node:main",
                                      f"l2_filter = {PACKAGE}.filter_node:main",
                                      f"speed_governor = {PACKAGE}.governor_node:main",
                                      f"stop_latch = {PACKAGE}.latch_node:main",
                                      f"table_edge = {PACKAGE}.edge_node:main",
                                      f"table_approach = {PACKAGE}.table_node:main"]},
)
