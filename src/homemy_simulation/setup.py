from glob import glob

from setuptools import setup


package_name = "homemy_simulation"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/" + package_name],
        ),
        ("share/" + package_name, ["package.xml", "README.md"]),
        ("share/" + package_name + "/worlds", glob("worlds/*.json")),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    extras_require={"test": ["pytest"]},
    zip_safe=True,
    maintainer="HomeMy",
    maintainer_email="homemy@example.com",
    description="HomeMy test stand and simulation stand-ins. Simulation only.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "synthetic_map = homemy_simulation.synthetic_map_node:main",
            "sim_controller = homemy_simulation.sim_controller_node:main",
            "sim_base = homemy_simulation.sim_base_node:main",
            "sim_l2 = homemy_simulation.sim_l2_node:main",
            "sim_arms = homemy_simulation.sim_arms_node:main",
        ],
    },
)
