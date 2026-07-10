from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECTS = (
    Path("."),
    Path("fly_ruler_docs"),
    Path("models/fr_quad"),
    Path("models/fr_gtm"),
    Path("models/fr_f16"),
    Path("models/fr_evtol"),
    Path("packages/fly_ruler_core"),
    Path("packages/fly_ruler_std"),
    Path("packages/fly_ruler_rl"),
    Path("packages/fly_ruler_proto"),
    Path("packages/fly_ruler_px4"),
    Path("packages/fly_stick"),
    Path("toolkit/fly_ruler_graph"),
    Path("toolkit/fly_ruler_plot"),
    Path("toolkit/fly-ruler-viz"),
)
REQUIRED_SECTIONS = (
    "## 项目用途",
    "## 工具链与验证",
    "## 本项目约束",
)
REQUIRED_RECIPES = {"setup", "fmt", "check", "test", "pre-commit"}
MARKDOWN_RULE = "- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。"
LEGACY_RECIPES = {
    "fmt-check",
    "lint",
    "typecheck",
    "test-single",
    "test-py",
    "test-rs",
    "py-check",
    "py-test",
    "rust-check",
    "rust-test",
    "web-check",
    "web-test",
}


def main() -> None:
    errors: list[str] = []
    for relative in PROJECTS:
        project = ROOT / relative
        agents = project / "AGENTS.md"
        claude = project / "CLAUDE.md"
        justfile = project / "justfile"

        for required in (agents, claude, justfile):
            if not required.is_file():
                errors.append(f"missing {required.relative_to(ROOT)}")

        if agents.is_file():
            lines = agents.read_text(encoding="utf-8").splitlines()
            if len(lines) > 120:
                errors.append(
                    f"{agents.relative_to(ROOT)} has {len(lines)} lines (max 120)"
                )
            for section in REQUIRED_SECTIONS:
                if lines.count(section) != 1:
                    errors.append(
                        f"{agents.relative_to(ROOT)} must contain exactly one {section!r}"
                    )
            if lines.count(MARKDOWN_RULE) != 1:
                errors.append(
                    f"{agents.relative_to(ROOT)} must contain exactly one markdown wrapping rule"
                )

        if claude.is_file() and claude.read_text(encoding="utf-8") != "@AGENTS.md\n":
            errors.append(f"{claude.relative_to(ROOT)} must contain only @AGENTS.md")

        if justfile.is_file():
            recipes = {
                match.group(1)
                for line in justfile.read_text(encoding="utf-8").splitlines()
                if (match := re.match(r"^([a-z][a-z0-9-]*)(?:[ \t].*)?:", line))
            }
            if relative != Path("."):
                missing = sorted(REQUIRED_RECIPES - recipes)
                if missing:
                    errors.append(
                        f"{justfile.relative_to(ROOT)} is missing recipes: "
                        + ", ".join(missing)
                    )
            legacy = sorted(LEGACY_RECIPES & recipes)
            if legacy:
                errors.append(
                    f"{justfile.relative_to(ROOT)} uses legacy recipe names: "
                    + ", ".join(legacy)
                )

    singular = sorted(
        path.relative_to(ROOT)
        for path in ROOT.rglob("AGENT.md")
        if ".git" not in path.parts
    )
    errors.extend(f"remove singular {path}" for path in singular)

    if errors:
        raise SystemExit("AGENTS validation failed:\n- " + "\n- ".join(errors))
    print(f"validated {len(PROJECTS)} project instruction maps")


if __name__ == "__main__":
    main()
