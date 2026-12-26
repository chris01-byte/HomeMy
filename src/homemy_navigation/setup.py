from glob import glob

from setuptools import setup


package_name = "homemy_navigation"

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
        ("share/" + package_name + "/config", glob("config/*.yaml") + glob("config/*.xml")),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    extras_require={"test": ["pytest"]},
    zip_safe=True,
    maintainer="HomeMy",
    maintainer_email="homemy@example.com",
    description="HomeMy localization and path planning profiles.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "localization_manager = homemy_navigation.localization_manager_node:main",
            "door_path = homemy_navigation.door_path_node:main",
        ],
    },
)
