"""Threads that first use one library file together wait for its load (#1412)."""

import sys
import threading

import pytest

from genia import make_global_env, run_source
from genia.builtins import make_program_env
from genia.environment import Env, _LibraryLoads
from genia.utf8 import format_debug

WAIT = 10


class Gate:
    """Hold a library file open in the middle of its top-level code."""

    def __init__(self):
        """Start closed, with nobody inside."""
        self.entered, self.opened, self.fail = threading.Event(), threading.Event(), False

    def __call__(self):
        """Report arrival, then wait to be opened."""
        self.entered.set()
        assert self.opened.wait(WAIT)
        if self.fail:
            raise ValueError("load failed")
        return 1


def _env(tmp_path, files, gate=None):
    """Build an environment whose names autoload from the given file texts."""
    env = make_global_env([])
    if gate is not None:
        env.set_host("gate", gate, visibility="entry-only")
    for stem, (names, text) in files.items():
        path = tmp_path / f"{stem}.genia"
        path.write_text(text, encoding="utf-8")
        for name in names:
            env.root().register_autoload(name, 1, str(path))
    return env


class Runner(threading.Thread):
    """Run one program on its own thread and keep its result or error."""

    def __init__(self, env, source):
        """Start at once."""
        super().__init__(daemon=True)
        self.env, self.source, self.outcome = env, source, None
        self.start()

    def run(self):
        """Evaluate in the given environment."""
        try:
            self.outcome = format_debug(run_source(self.source, self.env))
        except Exception as error:  # noqa: BLE001 - the test inspects it
            self.outcome = error

    def result(self):
        """Wait for the end, failing on a hang."""
        self.join(WAIT)
        assert not self.is_alive(), "still waiting"
        return self.outcome


@pytest.mark.parametrize("text", [
    "gate()\nlib(x) = helper(x)\nhelper(x) = x + 1",
    "lib(x) = helper(x)\ngate()\nhelper(x) = x + 1",
    "lib(0) = 0\ngate()\nlib(x) = x + 1",
], ids=["nothing-defined", "helper-missing", "clause-missing"])
def test_a_second_thread_waits_and_never_sees_half_a_file(tmp_path, text):
    """The second caller neither fails nor uses what is defined so far."""
    gate = Gate()
    env = _env(tmp_path, {"lib": (["lib"], text)}, gate)
    first = Runner(env, "lib(1)")
    assert gate.entered.wait(WAIT)
    second = Runner(env, "lib(2)")
    second.join(0.3)
    waited = second.is_alive()
    gate.opened.set()
    assert (first.result(), second.result(), waited) == ("2", "3", True)


def test_code_that_needs_no_library_name_does_not_wait(tmp_path):
    """Local names stay available during another thread's load."""
    gate = Gate()
    env = _env(tmp_path, {"lib": (["lib"], "gate()\nlib(x) = x")}, gate)
    local = run_source("(x) -> { y = x\n y }", env)
    first = Runner(env, "lib(1)")
    assert gate.entered.wait(WAIT)
    done = []
    worker = threading.Thread(target=lambda: done.append(local(5)), daemon=True)
    worker.start()
    worker.join(WAIT)
    gate.opened.set()
    assert (done, first.result()) == ([5], "1")


def test_a_failed_load_releases_waiters_and_can_be_tried_again(tmp_path):
    """Nobody is left waiting, and a later use loads the file."""
    gate = Gate()
    gate.fail = True
    env = _env(tmp_path, {"lib": (["lib"], "gate()\nlib(x) = x + 1")}, gate)
    first = Runner(env, "lib(1)")
    assert gate.entered.wait(WAIT)
    second = Runner(env, "lib(2)")
    gate.opened.set()
    assert str(first.result()) == "load failed" and str(second.result()) == "load failed"
    gate.fail = False
    assert Runner(env, "lib(3)").result() == "4"


def test_files_that_need_each_other_do_not_deadlock(tmp_path):
    """Two threads enter two files from opposite ends."""
    gate = Gate()
    env = _env(tmp_path, {
        "left": (["left"], "gate()\nleft_seed = right_value(1)\nleft(x) = x + left_seed"),
        "right": (["right"], "right(x) = x + left_value(1)"),
        "more_right": (["right_value"], "right_value(x) = 10"),
        "more_left": (["left_value"], "left_value(x) = 20"),
    }, gate)
    first = Runner(env, "left(1)")
    assert gate.entered.wait(WAIT)
    second = Runner(env, "right(1)")
    gate.opened.set()
    assert (first.result(), second.result()) == ("11", "21")


def test_a_real_cycle_is_still_reported(tmp_path):
    """A file that needs itself while loading is an error, not a wait."""
    env = _env(tmp_path, {
        "one": (["one"], "seed1 = two(1)\none(x) = x"),
        "two": (["two"], "seed2 = one(1)\ntwo(x) = x"),
    })
    assert "Autoload cycle detected while loading" in str(Runner(env, "one(1)").result())


def test_user_code_gets_no_internal_names_during_a_trusted_load(tmp_path):
    """Another thread's trusted load does not lend its access."""
    gate = Gate()
    env = _env(tmp_path, {"lib": (["lib"], "gate()\nlib(x) = x")}, gate)
    root = env.root()
    root.trusted_autoloads.add(("lib", 1))
    name = next(name for name in root.internal_values if name not in root.values)
    probe = run_source(f"() -> {name}", env)
    first = Runner(env, "lib(1)")
    assert gate.entered.wait(WAIT)
    outcome = []

    def attempt():
        """Call the user's function from a worker."""
        try:
            outcome.append(probe())
        except NameError:
            outcome.append("refused")

    worker = threading.Thread(target=attempt, daemon=True)
    worker.start()
    worker.join(0.3)
    gate.opened.set()
    worker.join(WAIT)
    assert (outcome, first.result(), root.internal_access) == (["refused"], "1", False)


@pytest.mark.parametrize("source, expected", [
    ("r = ref()\nc = cell(0)\ncell_send(c, (n) -> { ref_set(r, reverse([1, 2, 3]))\n 1 })\n"
     "a = reverse([4, 5])\n[a, ref_get(r)]", "[[5, 4], [3, 2, 1]]"),
    ("r = ref()\np = spawn((m) -> ref_set(r, length([1, 2, m])))\nsend(p, 1)\n"
     "a = length([1])\n[a, ref_get(r)]", "[1, 3]"),
], ids=["cell", "process"])
def test_the_reported_programs(source, expected):
    """The issue's programs, repeated in fresh environments."""
    for _ in range(25):
        assert Runner(make_global_env([]), source).result() == expected


def test_the_command_line_environment_waits_too():
    """The environment programs run in has its own entry scope."""
    source = ("r = ref()\np = spawn((m) -> ref_set(r, length([1, 2, m])))\nsend(p, 1)\n"
              "a = length([1])\n[a, ref_get(r)]")
    for _ in range(25):
        assert Runner(make_program_env([]), source).result() == "[1, 3]"


def test_a_module_loaded_during_a_trusted_load_stays_untrusted(tmp_path):
    """A user's module does not keep the library loader's access."""
    gate = Gate()
    env = _env(tmp_path, {"lib": (["lib"], "gate()\nlib(x) = x")}, gate)
    root = env.root()
    root.trusted_autoloads.add(("lib", 1))
    name = next(name for name in root.internal_values if name not in root.values)
    (tmp_path / "user.genia").write_text(f"peek() = {name}", encoding="utf-8")
    first = Runner(env, "lib(1)")
    assert gate.entered.wait(WAIT)
    made = []

    def build():
        """Load the module while the library load is held open."""
        made.append(root.load_module("user", str(tmp_path / "x.genia")).get_export("peek"))

    worker = threading.Thread(target=build, daemon=True)
    worker.start()
    worker.join(WAIT)
    gate.opened.set()
    assert first.result() == "1"
    with pytest.raises(NameError):
        made[0]()


def test_metadata_is_never_read_from_half_a_file():
    """A load that starts during the read makes the reader look again."""
    env = Env()
    loads = _LibraryLoads()
    seen = []

    class Values(dict):
        """Start and finish a load in the middle of the first lookup."""

        def __contains__(self, name):
            """Report the binding, changing its metadata the first time."""
            if not seen:
                seen.append(name)
                with loads.turn():
                    env.binding_metadata["x"] = "new"
                return dict.__contains__(self, name)
            return dict.__contains__(self, name)

    class Metadata(dict):
        """Return the value that was current before the load, once."""

        def get(self, name, default=None):
            """Serve a stale first answer."""
            seen.append("read")
            return "old" if seen.count("read") == 1 else dict.get(self, name, default)

    env.values = Values(x=1)
    env.binding_metadata = Metadata(x="old")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("genia.environment._LIBRARY_LOADS", loads)
        assert env.get_metadata("x") == "new"


def test_an_interrupt_never_leaves_other_threads_waiting():
    """Whatever line of `turn` is interrupted, readers and later loads go on."""
    code = _LibraryLoads.turn.__wrapped__.__code__
    interrupted = 0
    for target in range(40):
        loads, count = _LibraryLoads(), [0]

        def trace(frame, event, _arg):
            """Interrupt at the chosen line event inside `turn`."""
            if frame.f_code is not code:
                return None
            if event == "line":
                count[0] += 1
                if count[0] == target + 1:
                    raise KeyboardInterrupt
            return trace

        def load():
            """Run one traced turn."""
            sys.settrace(trace)
            try:
                with loads.turn():
                    pass
            except KeyboardInterrupt:
                hit.append(True)
            finally:
                sys.settrace(None)
            with loads.turn():
                inside.append(loads.epoch & 1)

        hit, inside, after = [], [], []
        for work in (load, lambda: after.append(loads.settled())):
            thread = threading.Thread(target=work, daemon=True)
            thread.start()
            thread.join(WAIT)
            assert not thread.is_alive(), f"still waiting after line event {target + 1}"
        assert inside == [1] and len(after) == 1
        interrupted += bool(hit)
    assert interrupted >= 5


def test_a_stale_owner_never_hides_a_new_load():
    """A reader holding an abandoned odd epoch rereads once a real load starts."""
    loads = _LibraryLoads()
    loads._owner, loads.epoch = threading.get_ident(), 3
    epoch = loads.settled()
    started, release = threading.Event(), threading.Event()

    def load():
        """Hold a real load open."""
        with loads.turn():
            started.set()
            release.wait(WAIT)

    worker = threading.Thread(target=load, daemon=True)
    worker.start()
    assert started.wait(WAIT)
    changed = not loads.unchanged(epoch)
    release.set()
    worker.join(WAIT)
    assert changed and loads.settled() % 2 == 0


def test_a_metacircular_scope_never_inherits_trusted_access():
    """`empty_env` made while the root is trusted still refuses internal names."""
    env = make_global_env([])
    root = env.root()
    name = next(name for name in root.internal_values if name not in root.values)
    empty_env = run_source("empty_env", env)
    root.internal_access = True
    try:
        scope = empty_env()
    finally:
        root.internal_access = False
    with pytest.raises(NameError):
        scope.lookup(name)


def test_an_interrupt_before_the_load_starts_is_not_a_cycle(tmp_path, monkeypatch):
    """An interrupt just after reserving the file does not leave it reserved."""
    env = _env(tmp_path, {"lib": (["lib"], "lib(x) = x + 1")})
    root = env.root()
    real = root.loading_files

    class Interrupting(set):
        """Raise once, right after the file is reserved."""

        def add(self, key):
            """Reserve, then interrupt the first time."""
            set.add(self, key)
            if not hasattr(self, "done"):
                self.done = True
                raise KeyboardInterrupt

    monkeypatch.setattr(root, "loading_files", Interrupting(real))
    with pytest.raises(KeyboardInterrupt):
        root.try_autoload("lib", 1)
    assert Runner(env, "lib(1)").result() == "2"
