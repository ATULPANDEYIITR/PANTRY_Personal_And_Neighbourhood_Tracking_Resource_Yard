"""Export application runtime dependencies for a security audit.

The project has no mandatory third-party dependencies. The optional server
extra is installed in production, so it is included. Developer tools are
intentionally excluded from this runtime audit.
"""
from __future__ import annotations

import argparse
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


def runtime_requirements(project_file: Path) -> list[str]:
    metadata = tomllib.loads(project_file.read_text(encoding="utf-8"))
    project = metadata.get("project")
    if not isinstance(project, dict):
        raise ValueError("pyproject.toml must define a [project] table")

    requirements = project.get("dependencies", [])
    optional = project.get("optional-dependencies", {})
    server = optional.get("server", []) if isinstance(optional, dict) else []
    if not isinstance(requirements, list) or not isinstance(server, list):
        raise ValueError("project dependencies must be arrays of requirement strings")

    combined = requirements + server
    if any(not isinstance(requirement, str) or not requirement.strip() for requirement in combined):
        raise ValueError("each runtime dependency must be a non-empty requirement string")
    return list(dict.fromkeys(requirement.strip() for requirement in combined))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write requirements to this file (default: stdout)")
    parser.add_argument("--project-file", type=Path, default=Path(__file__).resolve().parents[1] / "pyproject.toml")
    args = parser.parse_args()
    lines = runtime_requirements(args.project_file)
    content = "".join(f"{line}\n" for line in lines)
    if args.output:
        args.output.write_text(content, encoding="utf-8")
    else:
        print(content, end="")


if __name__ == "__main__":
    main()
