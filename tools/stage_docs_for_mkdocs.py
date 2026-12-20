"""Stage maintained user documentation and rewrite root links for strict MkDocs builds."""
from __future__ import annotations

import shutil
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
STAGING_ROOT = REPO_ROOT / ".tmp" / "mkdocs-docs"
ROOT_DOCS = [
    "README.md",
    "GENIA_STATE.md",
    "GENIA_RULES.md",
    "GENIA_REPL_README.md",
]
DOC_DIRS = [
    "docs/architecture",
    "docs/cheatsheet",
    "docs/host-interop",
    "docs/style",
    "docs/design",
    "docs/releases",
    "docs/reference",
    "docs/state-record",
]
# Individually staged planning files. docs/strategy/ contains broader planning
# material that is not published wholesale. Publish only the live roadmap
# bundle; the frozen pre-split archive remains repository history only.
STRATEGY_DOCS = [
    "docs/contract/code-documentation.md",
    "docs/process/code-documentation.md",
    "docs/strategy/release-roadmap.md",
    "docs/strategy/roadmap/README.md",
    "docs/strategy/roadmap/r15.md",
    "docs/strategy/roadmap/r16-r20.md",
    "docs/strategy/roadmap/r21-r24.md",
    "docs/strategy/roadmap/r25-r29.md",
    "docs/strategy/roadmap/cpp-host-gap-burndown.md",
    "docs/strategy/roadmap/r30-r32.md",
    "docs/strategy/roadmap/r35-r37.md",
    "docs/strategy/roadmap/r38.md",
    "docs/strategy/roadmap/r39.md",
    "docs/strategy/roadmap/r40.md",
    "docs/strategy/roadmap/r41.md",
    "docs/strategy/roadmap/r42.md",
    "docs/strategy/roadmap/sequence.md",
    "docs/strategy/roadmap/parking-lot.md",
    "docs/strategy/roadmap/multi-host-conformance-policy.md",
    "docs/strategy/roadmap/host-parity-inventory.md",
    "docs/strategy/roadmap/hosts/cpp.md",
]
SKIP_FILENAMES = {"CHAPTER_TEMPLATE.md"}
README_LINK_REWRITES = {
    "(docs/contract/": "(contract/",
    "(docs/process/": "(process/",
    "(docs/architecture/": "(architecture/",
    "(docs/cheatsheet/": "(cheatsheet/",
    "(docs/host-interop/": "(host-interop/",
    "(docs/style/": "(style/",
    "(docs/design/": "(design/",
    "(docs/releases/": "(releases/",
}


def reset_staging_dir() -> None:
    """Replace the disposable staging directory before copying the current documentation."""
    if STAGING_ROOT.exists():
        shutil.rmtree(STAGING_ROOT)
    STAGING_ROOT.mkdir(parents=True)


def stage_root_doc(filename: str) -> None:
    """Copy an authoritative root document, rewriting README links for its published location."""
    source = REPO_ROOT / filename
    target_name = "index.md" if filename == "README.md" else filename
    target = STAGING_ROOT / target_name
    text = source.read_text(encoding="utf-8")
    if filename == "README.md":
        for old, new in README_LINK_REWRITES.items():
            text = text.replace(old, new)
    target.write_text(text, encoding="utf-8")


def stage_strategy_doc(relpath: str) -> None:
    """Copy one explicitly selected repository document into its corresponding published path."""
    source = REPO_ROOT / relpath
    target = STAGING_ROOT / Path(relpath).relative_to("docs")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def stage_doc_tree(directory: str) -> None:
    """Copy Markdown from one maintained documentation tree, omitting named templates."""
    source_root = REPO_ROOT / directory
    target_root = STAGING_ROOT / source_root.name
    for source in source_root.rglob("*.md"):
        if source.name in SKIP_FILENAMES:
            continue
        relative_path = source.relative_to(source_root)
        target = target_root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def main() -> None:
    """Rebuild the complete configured documentation staging tree and report its path."""
    reset_staging_dir()
    for filename in ROOT_DOCS:
        stage_root_doc(filename)
    for directory in DOC_DIRS:
        stage_doc_tree(directory)
    for relpath in STRATEGY_DOCS:
        stage_strategy_doc(relpath)
    print(f"Staged docs for MkDocs in {STAGING_ROOT}")


if __name__ == "__main__":
    main()
