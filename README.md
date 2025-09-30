# powerbi-pbi-mcp

*By Parvez Alam (ParvezAlam-AI)*

---

> **PowerBI MCP Python Codebase Analysis**
> An MCP server that exposes PBIX analysis tools to LLM clients (e.g., Claude Desktop). It loads and inspects Power BI files (`.pbix` / `.pbip`) and exposes a set of analysis tools for model/table/DAX/Power Query inspection.

---

## Overview

This repository contains a Python-based MCP (Model Context Protocol) server that integrates **PBIXRay** for deep analysis of Power BI files and exposes a set of tools for programmatic inspection and sampling. MCP is the protocol used to safely expose application functionality and data to LLM-based clients. ([PyPI][1])

---

## Key components

* **`powerbi_server.py`** — Main MCP server implementation and tool registrations.
* **`pbimcp/`** — (local) Python virtual environment directory (should be ignored in the repo).
* **`.gitignore`** — excludes virtual env, caches, and other local artifacts (e.g., `pbimcp/`, `__pycache__/`, `*.pyc`).
* Optional: example scripts, tests, and README.

You can find an example PBIXRay MCP server project for reference. ([GitHub][2])

---

## Core features

* Load & validate Power BI files (`.pbix`, `.pbip`). ([PyPI][1])
* Extract data model contents: tables, columns, measures (DAX), relationships.
* Inspect and return Power Query (M) code and parameters.
* Provide model metadata and statistics (row counts, table sizes).
* Return sample rows for tables with configurable limits and safe cleanup.
* Path-based access controls, file-size limits, and temp-file cleanup for security.

---

## Tools exposed (summary)

1. **`load_powerbi_file`** — validate and load a PowerBI file.
2. **`get_file_info`** — basic file metadata (size, modified date, type).
3. **`get_data_model`** — full model analysis (tables, measures, relationships).
4. **`get_table_info`** — table schema and sample rows (with pagination/limits).
5. **`get_power_query_info`** — M code, parameter listing, and related metadata.
6. **`get_model_metadata`** — statistics and aggregated metadata.
7. **`get_config`** — return server configuration and limits.

---

## Dependencies

Minimum / typical dependencies:

* `mcp` (Model Context Protocol server library). ([OpenAI GitHub Pages][3])
* `pbixray` — Power BI file parsing/analysis library. Installable from PyPI. ([PyPI][1])
* Common Python libs: `pandas`, `pathlib`, `tempfile`, etc.

---

## Quickstart (local development)

> **Note:** Replace `pbimcp` below with your actual venv folder name if different.

1. Create & activate a venv (Windows example):

```bash
# from your project root
python -m venv pbimcp
# PowerShell
.\pbimcp\Scripts\Activate.ps1
# or cmd
.\pbimcp\Scripts\activate.bat
```

2. Install required packages:

```bash
pip install --upgrade pip
pip install mcp pbixray pandas
# or if you have requirements.txt
pip install -r requirements.txt
```

3. Ensure `.gitignore` includes:

```
pbimcp/
__pycache__/
*.pyc
.env
```

4. Run the server (example):

```bash
python powerbi_server.py
```

This will start the MCP server on the configured host/port and register the tools listed above.

---

## Configuration & security

* **Allowed paths**: the server performs path-based checks (by default you may limit to a Downloads folder or a safe workspace).
* **File size limits**: default max file size is **500 MB** (tweak in config).
* **Sample row limits**: default 1000 rows per table sample (configurable).
* **Temp-file cleanup**: server removes temporary extracted files after processing to avoid leaking data.
* **Authentication / network**: run in a secure environment and expose only to trusted clients; when integrating with LLM clients ensure tokens/credentials are handled safely.

---

## Usage examples

Load file and get basic info (pseudo-CLI/HTTP examples):

```python
# using the MCP client library (pseudocode)
from mcp import MCPClient

client = MCPClient.connect("http://localhost:PORT")
file_ref = client.call("load_powerbi_file", {"path": "C:/Users/you/Downloads/report.pbix"})
info = client.call("get_file_info", {"file_ref": file_ref})
model = client.call("get_data_model", {"file_ref": file_ref, "sample_rows": 100})
```


---

## Development notes

* Keep `pbimcp/` out of source control — the venv contains machine-specific binaries.
* Add tests for each tool to assert expected structure and edge cases (huge files, corrupted pbix, unsupported versions).
* Follow README best practices: short intro, install + quickstart, usage examples, config/security notes, and author/contact. ([Hatica][5])

---

## Contributing

Contributions welcome — please open issues or PRs. 

1. Fork → create feature branch → run tests → open PR.
2. Add clear description and test vectors (sample PBIX files or mocks).

---

## License



---

## Contact / Author

**Parvez Alam (ParvezAlam-AI)**




