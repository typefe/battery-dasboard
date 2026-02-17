from setuptools import setup, find_packages

setup(
    name="battery-dashboard",
    version="0.1.0",
    description="A battery statistics dashboard generator",
    py_modules=["battery_stats"],
    install_requires=[
        "pandas",
        "plotly",
    ],
    entry_points={
        "console_scripts": [
            "battery-dashboard=battery_stats:main",
        ],
    },
    author="Efecan Arat",
    author_email="efecanarat@gmail.com",
    classifiers=[
        "Programming Language :: Python :: 3",
        "Operating System :: POSIX :: Linux",
    ],
)
