"""Tests for the executor workflow's trusted checks (tools/executor)."""

import json
import subprocess

import pytest

from tools.executor import brief as B
from tools.executor import paths as P

REPO = "m0smith/genia-2026"
MAINT, BOT = 398808, 375694376
ISSUE_URL = "https://api.github.com/repos/m0smith/genia-2026/issues/7"


def make_brief(**over):
    """Return a valid brief for issue 7, with fields overridden."""
    b = {"version": 1, "repository": REPO, "base": "a" * 40, "branch": "exec/7-fix-thing",
         "task": "Fix the thing.", "acceptance": ["tests pass"], "files": ["src/genia/x.py", "tests/unit/**"]}
    b.update(over)
    return b


def body_for(brief):
    """Return a coordinator comment body carrying ``brief``."""
    return "**Posted by genia-coordinator.**\n\n```json executor-brief\n" + json.dumps(brief, indent=2) + "\n```\n"


def event_for(text, user=MAINT, pr=False):
    """Return an issue_comment payload for issue 7."""
    issue = {"number": 7, "url": ISSUE_URL}
    if pr:
        issue["pull_request"] = {}
    return {"issue": issue, "comment": {"user": {"id": user}, "body": text}}


def comment_for(brief, user=BOT, cid=55, issue_url=ISSUE_URL):
    """Return the brief comment as the REST API gives it."""
    return {"id": cid, "user": {"id": user}, "issue_url": issue_url, "body": body_for(brief)}


def run_gate(ev, cm):
    """Run the gate with the test identities."""
    return B.gate(ev, cm, REPO, MAINT, BOT)


def test_gate_accepts_and_hash_is_order_independent():
    """A valid approval passes, and the hash ignores key order and whitespace."""
    b = make_brief()
    d = B.digest(dict(reversed(list(b.items()))))
    assert run_gate(event_for(f"/execute 55 {d}\nlooks good"), comment_for(b)) == b


@pytest.mark.parametrize("ev,cm,msg", [
    (lambda d: event_for(f"/execute 55 {d}", user=BOT), None, "maintainer"),
    (lambda d: event_for(f"/execute 55 {d}", pr=True), None, "issues"),
    (lambda d: event_for(f"please /execute 55 {d}"), None, "must start"),
    (lambda d: event_for(f"/execute 56 {d}"), None, "approved id"),
    (lambda d: event_for(f"/execute 55 {'0' * 64}"), None, "hash"),
    (lambda d: event_for(f"/execute 55 {d}"), dict(user=MAINT), "coordinator"),
    (lambda d: event_for(f"/execute 55 {d}"), dict(issue_url=ISSUE_URL[:-1] + "8"), "same issue"),
])
def test_gate_refusals(ev, cm, msg):
    """Wrong approver, place, id, hash, author or issue is refused."""
    b = make_brief()
    with pytest.raises(B.BriefError, match=msg):
        run_gate(ev(B.digest(b)), comment_for(b, **(cm or {})))


@pytest.mark.parametrize("over,msg", [
    (dict(repository="m0smith/genia-cpp"), "repository"),
    (dict(base="abc"), "base"),
    (dict(branch="exec/8-other"), "branch"),
    (dict(branch="main"), "branch"),
    (dict(task=""), "task"),
    (dict(acceptance=[]), "acceptance"),
    (dict(files=[".github/workflows/ci.yml"]), ".github"),
    (dict(files=["src/../.github/x"]), "plain relative"),
    (dict(files=["/etc/passwd"]), "plain relative"),
    (dict(files=["a/.git/hooks/x"]), ".git"),
    (dict(files=["a b"]), "bad files"),
    (dict(version=2), "version"),
    (dict(extra=1), "unknown"),
])
def test_validate_refusals(over, msg):
    """Each malformed field is refused with a reason."""
    with pytest.raises(B.BriefError, match=msg):
        B.validate(make_brief(**over), REPO, 7)


def test_extract_needs_exactly_one_block():
    """Zero or two brief blocks are refused."""
    with pytest.raises(B.BriefError, match="found 0"):
        B.extract("no brief")
    with pytest.raises(B.BriefError, match="found 2"):
        B.extract(body_for(make_brief()) + body_for(make_brief()))


def test_prompt_names_scope_and_rules():
    """The prompt carries the task, the files and the RED/GREEN rule."""
    p = B.prompt(make_brief(), 7)
    assert "Fix the thing." in p and "`tests/unit/**`" in p and "RED" in p


def test_cli_gate_writes_brief_and_prompt(tmp_path):
    """The gate command writes brief.json and prompt.md, and refuses with exit 1."""
    b = make_brief()
    (tmp_path / "e.json").write_text(json.dumps(event_for(f"/execute 55 {B.digest(b)}")))
    (tmp_path / "c.json").write_text(json.dumps(comment_for(b)))
    args = ["gate", "--event", str(tmp_path / "e.json"), "--comment", str(tmp_path / "c.json"),
            "--repository", REPO, "--maintainer-id", str(MAINT), "--coordinator-id", str(BOT),
            "--out-dir", str(tmp_path / "out")]
    assert B.main(args) == 0
    assert json.loads((tmp_path / "out" / "brief.json").read_text()) == b
    args[args.index("--maintainer-id") + 1] = "1"
    assert B.main(args) == 1


@pytest.mark.parametrize("path,pattern,ok", [
    ("src/genia/x.py", "src/genia/x.py", True),
    ("src/genia/x.py", "src/*/x.py", True),
    ("src/genia/deep/x.py", "src/*/x.py", False),
    ("tests/unit/a/b.py", "tests/unit/**", True),
    ("tests/unit", "tests/unit/**", True),
    ("docs/a.md", "**/*.md", True),
])
def test_matches(path, pattern, ok):
    """``*`` stays within a segment; ``**`` spans segments."""
    assert P.matches(path, pattern) is ok


def ch(path, old="100644", new="100644", status="M"):
    """Return a Change."""
    return P.Change(old, new, status, path)


@pytest.mark.parametrize("change,msg", [
    (ch(".github/workflows/ci.yml"), ".github"),
    (ch(".GitHub/x"), ".github"),
    (ch("tests/unit/CODEOWNERS"), "CODEOWNERS"),
    (ch("src/other.py"), "not in the brief"),
    (ch("tests/unit/link", new="120000", status="A", old="000000"), "symlinks"),
    (ch("tests/unit/sub", new="160000", status="A", old="000000"), "submodules"),
])
def test_problems_refusals(change, msg):
    """Out-of-scope, protected, symlink and submodule changes are refused."""
    found = P.problems([change], ["tests/unit/**", "src/genia/x.py"])
    assert any(msg in f for f in found), found


def test_problems_allows_scoped_changes_and_refuses_empty():
    """Scoped changes pass; no changes at all is refused."""
    assert P.problems([ch("src/genia/x.py"), ch("tests/unit/t.py", "000000", "100644", "A")],
                      ["tests/unit/**", "src/genia/x.py"]) == []
    assert P.problems([], ["src/genia/x.py"]) == ["the agent changed nothing"]


def test_paths_cli_reads_real_tree_diff(tmp_path):
    """Against a real repository, a rename out of scope and a symlink are both caught."""
    g = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "x.py").write_text("x = 1\n")
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-qm", "base"], check=True)
    base = subprocess.run(g + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(g + ["mv", "src/x.py", "src/y.py"], check=True)
    (tmp_path / "src" / "l").symlink_to("/etc/passwd")
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-qm", "agent"], check=True)
    bf = tmp_path / "brief.json"
    bf.write_text(json.dumps(make_brief(base=base, files=["src/x.py", "src/l"])))
    assert P.main(["--repo", str(tmp_path), "--brief", str(bf)]) == 1
