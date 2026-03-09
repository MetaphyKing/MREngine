from setuptools import setup

setup(
    name="mrengine",
    version="1.0.0",
    description="Mandatory Requirements Compliance Engine — MR Protocol Meta-Orchestrator",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="ATLAS (Team Brain)",
    author_email="atlas@metaphy.llc",
    url="https://github.com/metaphyllc/MREngine",
    license="MIT",
    py_modules=["mrengine"],
    python_requires=">=3.9",
    install_requires=[],  # Zero external dependencies
    entry_points={
        "console_scripts": [
            "mrengine=mrengine:main",
        ],
    },
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Environment :: Console",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Application Frameworks",
        "Topic :: Utilities",
    ],
    keywords="ai protocol compliance mandatory requirements orchestrator team-brain",
)
