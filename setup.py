from setuptools import setup, find_packages

setup(
    name="powerbi-mcp-server",
    version="1.0.0-pa1",
    description="Production-ready PowerBI MCP Server for Claude Desktop - Enhanced with Calculated Tables Detection",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[
        "mcp>=1.14.0",
        "pbixray>=0.3.0",
    ],
    entry_points={
        "console_scripts": [
            "powerbi-mcp=src.powerbi_server:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)