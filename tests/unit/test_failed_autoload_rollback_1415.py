"""A library file that fails to load leaves nothing behind and can be tried again (#1415)."""

import pytest

from genia import make_global_env, run_source
from genia.builtins import make_program_env

from tests.unit.test_autoload_threads_1412 import WAIT, Gate, Runner


class Switch:
    """A host function that fails until it is turned off."""

    def __init__(self):
        """Start failing."""
        self.fail = True

    def __call__(self):
        """Fail while on, otherwise return 1."""
        if self.fail:
            raise ValueError("load failed")
        return 1


def _env(tmp_path, files, **hosts):
    """Build a root environment whose names autoload from the given file texts."""
    env = make_global_env([])
    for name, value in hosts.items():
        env.set_host(name, value, visibility="entry-only")
    for stem, (names, text) in files.items():
        path = tmp_path / f"{stem}.genia"
        path.write_text(text, encoding="utf-8")
        for name in names:
            env.root().register_autoload(name, 1, str(path))
    return env


def _error(source, env):
    """Run `source` and return the text of the error it raises."""
    with pytest.raises(Exception) as caught:
        run_source(source, env)
    return str(caught.value)


def test_the_issue_example_reports_the_same_error_every_time():
    """The REPL steps from #1415: the real cause is reported each time."""
    env = make_program_env([])
    run_source("map?(v) = 1", env)
    first = _error("collect([1, 2])", env)
    assert first == "Duplicate function definition: map?/1"
    assert _error("collect([1, 2])", env) == first
    # A name from the same failed file is not left usable.
    assert _error("rule_emit(5)", env) == first


def test_names_defined_before_the_failure_are_removed(tmp_path):
    """A retry neither trips over leftovers nor finds them usable."""
    switch = Switch()
    env = _env(tmp_path, {
        "lib": (["lib", "early"], "early(x) = x * 10\nlib(x) = helper(x)\nboom = switch()\nhelper(x) = x + 1"),
    }, switch=switch)
    assert _error("lib(1)", env) == "load failed"
    assert "early" not in env.root().values and "lib" not in env.root().values
    assert _error("lib(1)", env) == "load failed"
    assert _error("early(1)", env) == "load failed"


def test_a_retry_succeeds_once_the_cause_is_gone(tmp_path):
    """The file loads in full on a later try."""
    switch = Switch()
    env = _env(tmp_path, {
        "lib": (["lib"], "lib(x) = helper(x)\nboom = switch()\nhelper(x) = x + 1"),
    }, switch=switch)
    assert _error("lib(1)", env) == "load failed"
    switch.fail = False
    assert run_source("lib(1)", env) == 2


def test_clauses_added_to_an_existing_group_are_removed(tmp_path):
    """A group that existed before the load keeps only its own clauses and metadata."""
    switch = Switch()
    env = _env(tmp_path, {
        "lib": (["trigger"], 'shared(1) = "from file"\nboom = switch()\ntrigger(x) = x'),
    }, switch=switch)
    run_source('shared(0) = "mine"', env)
    metadata_before = env.root().get_metadata("shared")
    assert _error("trigger(1)", env) == "load failed"
    assert run_source("shared(0)", env) == "mine"
    assert "No matching case" in _error("shared(1)", env)
    assert env.root().get_metadata("shared") == metadata_before
    switch.fail = False
    assert run_source("trigger(1)", env) == 1
    assert run_source("shared(1)", env) == "from file"


def test_a_file_loaded_during_the_failed_load_still_works(tmp_path):
    """A library the failed file pulled in is usable afterwards."""
    switch = Switch()
    env = _env(tmp_path, {
        "outer": (["outer"], "seed = inner(1)\nboom = switch()\nouter(x) = x + seed"),
        "inner": (["inner"], "inner(x) = x * 100"),
    }, switch=switch)
    assert _error("outer(1)", env) == "load failed"
    assert run_source("inner(2)", env) == 200
    switch.fail = False
    assert run_source("outer(1)", env) == 101


def test_a_waiting_thread_never_sees_names_from_a_failed_load(tmp_path):
    """The thread that waited reports the failure instead of using a leftover name."""
    gate = Gate()
    gate.fail = True
    env = _env(tmp_path, {"lib": (["lib"], "lib(x) = x + 1\ngate()")}, gate=gate)
    first = Runner(env, "lib(1)")
    assert gate.entered.wait(WAIT)
    second = Runner(env, "lib(2)")
    gate.opened.set()
    assert str(first.result()) == "load failed"
    assert str(second.result()) == "load failed"
