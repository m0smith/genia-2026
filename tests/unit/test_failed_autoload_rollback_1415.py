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


def test_another_threads_write_during_a_failed_load_survives(tmp_path):
    """The restore undoes only the failed load's own writes (Codex review of #1440)."""
    gate = Gate()
    gate.fail = True
    env = _env(tmp_path, {"lib": (["lib"], "g = gate()\nlib(x) = x")}, gate=gate)
    first = Runner(env, "lib(1)")
    assert gate.entered.wait(WAIT)
    writer = Runner(env, "independent = 42")
    writer.join(0.3)
    gate.opened.set()
    assert str(first.result()) == "load failed"
    writer.result()
    assert run_source("independent", env) == 42


def test_a_file_loaded_inside_a_failed_load_runs_its_code_once(tmp_path):
    """A library that finished loading is kept when the file that pulled it in fails."""
    switch, ticks = Switch(), []
    env = _env(tmp_path, {
        "outer": (["outer"], "seed = inner(1)\nboom = switch()\nouter(x) = x + seed"),
        "inner": (["inner"], "t = tick()\ninner(x) = x * 100"),
    }, switch=switch, tick=lambda: ticks.append(1) or 1)
    assert _error("outer(1)", env) == "load failed"
    assert run_source("inner(2)", env) == 200
    assert len(ticks) == 1
    switch.fail = False
    assert run_source("outer(1)", env) == 101
    assert len(ticks) == 1


def test_metadata_a_failed_load_adds_to_a_module_export_is_removed(tmp_path):
    """A function group held outside the root is restored too."""
    (tmp_path / "base.genia").write_text("f(x) = x", encoding="utf-8")
    switch = Switch()
    env = _env(tmp_path, {
        "lib": (["lib"], '@doc "leaked"\nalias = base.f\nboom = switch()\nlib(x) = x'),
    }, switch=switch)
    base = env.root().load_module("base", str(tmp_path / "main.genia"))
    before = base.get_export("f").metadata
    run_source("import base", env)
    assert _error("lib(1)", env) == "load failed"
    assert base.get_export("f").metadata == before


def test_a_reader_never_takes_a_value_from_a_load_still_in_progress(tmp_path, monkeypatch):
    """A reader that finds a file marked loaded mid-load waits instead of reading (Codex review of #1440)."""
    import threading

    import genia.interpreter as runtime

    gate = Gate()
    gate.fail = True
    env = _env(tmp_path, {
        "outer": (["outer"], "seed = inner_value(1)\ninner_v = 99\ng = gate()\nouter(x) = x"),
        "inner": (["inner_value", "inner_v"], "inner_v = 1\ninner_value(x) = x"),
    }, gate=gate)
    reader_ready, reader_go = threading.Event(), threading.Event()
    original = runtime._load_source_from_path
    armed = [True]

    def held(path):
        """Hold the first resolution of the inner file (the reader's) until the outer load is paused."""
        if armed[0] and "inner" in str(path):
            armed[0] = False
            reader_ready.set()
            assert reader_go.wait(WAIT)
        return original(path)

    monkeypatch.setattr(runtime, "_load_source_from_path", held)
    reader = Runner(env, "inner_v")
    assert reader_ready.wait(WAIT)
    first = Runner(env, "outer(1)")
    assert gate.entered.wait(WAIT)
    reader_go.set()
    reader.join(0.3)
    gate.opened.set()
    assert str(first.result()) == "load failed"
    assert reader.result() == "1"


# --- Rebase review of #1440 after R33 (Codex and OpenClaw, 2026-12-25) ---------------------


def test_an_immutable_declaration_from_a_kept_nested_load_survives_the_rollback(tmp_path):
    """A library that finished loading keeps its `=:` declarations with its bindings."""
    switch = Switch()
    env = _env(tmp_path, {
        "outer": (["outer"], "seed = inner(1)\nboom = switch()\nouter(x) = x + seed"),
        "inner": (["inner"], "fixed =: 7\ninner(x) = x * 100"),
    }, switch=switch)
    assert _error("outer(1)", env) == "load failed"
    assert run_source("fixed", env) == 7
    assert "fixed" in env.root().immutable_names()


def test_a_settled_read_that_misses_keeps_the_undefined_name_code(tmp_path):
    """R33 C§4.3: the settled-root read reports `genia.name.undefined` with its `name` param."""
    from genia import diagnostics
    from genia.environment import _settled_root_value

    env = make_global_env([])
    with pytest.raises(NameError) as caught:
        _settled_root_value(env.root(), "audit_missing_name")
    record = diagnostics.build(caught.value, units=env.root().source_units())
    assert record.code == "genia.name.undefined"
    assert dict(record.params) == {"name": "audit_missing_name"}


def test_a_rolled_back_import_leaves_no_source_unit_for_a_later_library_load(tmp_path):
    """R33 C§5.1 row 5: a library file that fails while loading reports the user reference, even
    after a failed import of the same file registered it as a user module."""
    from genia import diagnostics

    switch = Switch()
    env = _env(tmp_path, {
        "outer": (["outer"], "import bad\nouter(x) = x"),
        "bad": (["bad"], "bad(x) = x\nboom = switch()"),
    }, switch=switch)
    units = env.root().source_units()
    units.register_text("<command>", "outer(1)", display="<command>", user=True)
    with pytest.raises(Exception):
        run_source("outer(1)", env, filename="<command>")
    units.register_text("<command>", "bad(1)", display="<command>", user=True)
    with pytest.raises(Exception) as caught:
        run_source("bad(1)", env, filename="<command>")
    record = diagnostics.build(caught.value, units=units)
    assert record.span is not None
    assert record.span.file == "<command>"
    assert (record.span.line, record.span.column) == (1, 1)


# --- Second rebase review of #1440 (Codex, 2026-12-25) ---------------------------------------


def test_a_completed_grandchild_load_survives_every_enclosing_rollback(tmp_path):
    """outer -> middle -> leaf, only outer fails: leaf's code runs once and `fixed` stays immutable."""
    switch, ticks = Switch(), []
    env = _env(tmp_path, {
        "outer": (["outer"], "seed = middle(1)\nboom = switch()\nouter(x) = x + seed"),
        "middle": (["middle"], "m = leaf(1)\nmiddle(x) = x + m"),
        "leaf": (["leaf"], "fixed =: tick()\nleaf(x) = x * 10"),
    }, switch=switch, tick=lambda: ticks.append(1) or len(ticks))
    assert _error("outer(1)", env) == "load failed"
    assert run_source("middle(1)", env) == 11
    assert run_source("leaf(2)", env) == 20
    assert run_source("fixed", env) == 1
    assert "fixed" in env.root().immutable_names()
    assert len(ticks) == 1


def test_a_grandchild_loads_group_change_survives_every_enclosing_rollback(tmp_path):
    """A function group a completed grandchild load changed keeps that change."""
    (tmp_path / "base.genia").write_text("f(x) = x", encoding="utf-8")
    switch = Switch()
    env = _env(tmp_path, {
        "outer": (["outer"], "seed = middle(1)\nboom = switch()\nouter(x) = x"),
        "middle": (["middle"], "m = leaf(1)\nmiddle(x) = x"),
        "leaf": (["leaf"], '@doc "kept"\nalias = base.f\nleaf(x) = x'),
    }, switch=switch)
    base = env.root().load_module("base", str(tmp_path / "main.genia"))
    run_source("import base", env)
    assert _error("outer(1)", env) == "load failed"
    after_leaf = base.get_export("f").metadata
    switch.fail = False
    fresh = _env(tmp_path, {"leaf": (["leaf"], '@doc "kept"\nalias = base.f\nleaf(x) = x')})
    fresh_base = fresh.root().load_module("base", str(tmp_path / "main.genia"))
    run_source("import base", fresh)
    run_source("leaf(1)", fresh)
    assert after_leaf.items() and repr(after_leaf.items()) == repr(fresh_base.get_export("f").metadata.items())


def test_a_failed_import_restores_the_source_unit_it_replaced(tmp_path):
    """A failed import of a file already registered (e.g. the entry file) puts the earlier unit back."""
    from genia import diagnostics

    module = tmp_path / "wc.genia"
    module.write_text("w(x) = x\nboom = switch()", encoding="utf-8")
    key = str(module.resolve())
    env = _env(tmp_path, {}, switch=Switch())
    units = env.root().source_units()
    _, entry_unit = diagnostics.file_unit("w(x) = x\n", display="wc.genia", user=True)
    units.add(key, entry_unit)
    with pytest.raises(Exception):
        env.root().load_module("wc", str(tmp_path / "main.genia"))
    assert units.get(key) is entry_unit


def test_a_kept_inner_load_that_rebinds_a_name_to_the_same_object_keeps_it(tmp_path):
    """Outer binds `k = 1`, the kept inner load binds `k = 1` too (the same small int): when outer
    fails, `k` stays, because the inner file stays loaded and will not run again (OpenClaw note 1,
    third review of #1440)."""
    switch = Switch()
    env = _env(tmp_path, {
        "outer": (["outer"], "k = 1\nseed = inner(1)\nboom = switch()\nouter(x) = x"),
        "inner": (["inner", "k"], "k = 1\ninner(x) = x"),
    }, switch=switch)
    assert _error("outer(1)", env) == "load failed"
    assert run_source("inner(2)", env) == 2
    assert run_source("k", env) == 1


# --- Third rebase review of #1440 (Codex, 2026-12-25) ----------------------------------------


def test_a_completed_leaf_survives_when_middle_and_outer_both_fail(tmp_path):
    """outer -> middle -> leaf, leaf completes, middle fails, so outer fails: leaf stays loaded."""
    switch, ticks = Switch(), []
    env = _env(tmp_path, {
        "outer": (["outer"], "seed = middle(1)\nouter(x) = x + seed"),
        "middle": (["middle"], "m = leaf(1)\nboom = switch()\nmiddle(x) = x + m"),
        "leaf": (["leaf"], "t = tick()\nleaf(x) = x * 10"),
    }, switch=switch, tick=lambda: ticks.append(1) or len(ticks))
    assert _error("outer(1)", env) == "load failed"
    assert run_source("leaf(2)", env) == 20
    assert len(ticks) == 1
    switch.fail = False
    assert run_source("outer(1)", env) == 21
    assert len(ticks) == 1


def test_overlapping_failed_imports_of_one_file_leave_no_unit(tmp_path):
    """Two module names for one file, imported at once, both fail: neither's unit is left behind."""
    import threading

    from tests.unit.test_autoload_threads_1412 import Gate as _Gate

    gates, lock = [_Gate(), _Gate()], threading.Lock()
    for gate in gates:
        gate.fail = True
    calls = []

    def gate_in_call_order():
        """The first caller waits on the first gate, the second on the second."""
        with lock:
            gate = gates[len(calls)]
            calls.append(gate)
        return gate()

    (tmp_path / "a.genia").write_text("g = gate()\n", encoding="utf-8")
    (tmp_path / "b.genia").symlink_to(tmp_path / "a.genia")
    key = str((tmp_path / "a.genia").resolve())
    env = _env(tmp_path, {}, gate=gate_in_call_order)
    root = env.root()
    main = str(tmp_path / "main.genia")
    errors = []

    def importer(name):
        """Import `name`, keeping its error."""
        try:
            root.load_module(name, main)
        except Exception as error:  # noqa: BLE001 - the test inspects it
            errors.append(error)

    first = threading.Thread(target=importer, args=("a",), daemon=True)
    first.start()
    assert gates[0].entered.wait(WAIT)
    second = threading.Thread(target=importer, args=("b",), daemon=True)
    second.start()
    assert gates[1].entered.wait(WAIT)
    gates[0].opened.set()
    first.join(WAIT)
    gates[1].opened.set()
    second.join(WAIT)
    assert len(errors) == 2
    assert root.source_units().get(key) is None
