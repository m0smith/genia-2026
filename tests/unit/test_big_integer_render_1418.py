"""Rendering a very large Integer gives a Genia error, never host text (#1418)."""

import sys

import pytest

from genia import make_global_env, run_source
from genia.interpreter import _main
from genia.numeric_runtime import NumericResourceLimitError
from genia.utf8 import format_debug, format_display

# Past CPython's default 4,300-digit int-to-text limit.
BIG = 10**5000
HOST_TEXT = "set_int_max_str_digits"

# Integer multiplication does not apply the numeric cap today (#1418 part 2),
# so a program can build BIG itself: 10 ** (2 ** 13).
SQUARE = "sq(x, 0) = x\nsq(x, n) = sq(x * x, n - 1)\nbig = sq(10, 13)\n"


@pytest.fixture(autouse=True)
def default_digit_limit():
    """Pin CPython's default int-to-text limit, so the tests do not depend on the host setting."""
    previous = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(4300)
    yield
    sys.set_int_max_str_digits(previous)


@pytest.mark.parametrize("render", [format_debug, format_display], ids=["debug", "display"])
@pytest.mark.parametrize("value", [BIG, -BIG, [1, BIG]], ids=["positive", "negative", "nested"])
def test_formatters_raise_the_numeric_resource_limit(render, value):
    """Both rendering rules report the Genia limit, not the host's."""
    with pytest.raises(NumericResourceLimitError, match="^numeric-resource-limit$"):
        render(value)


def test_large_integers_below_the_limit_still_render():
    """An Integer the host can convert keeps its exact digits."""
    value = 10**4200
    assert format_debug(value) == "1" + "0" * 4200
    assert format_display(-value) == "-1" + "0" * 4200


def _program(**hosts):
    """A root environment with the given host values."""
    env = make_global_env([])
    for name, value in hosts.items():
        env.set_host(name, value, visibility="entry-only")
    return env


def test_json_stringify_reports_the_limit_without_host_text():
    """The failure keeps its `json-stringify-error` shape with a Genia message."""
    result = format_debug(run_source("json_stringify(big)", _program(big=BIG)))
    assert result.startswith('none("json-stringify-error"')
    assert '"numeric-resource-limit"' in result
    assert HOST_TEXT not in result


@pytest.mark.parametrize("template", ["{n}", "{n:.2}"], ids=["plain", "precision"])
def test_format_templates_report_the_limit(template):
    """Template placeholders use the same rule."""
    with pytest.raises(NumericResourceLimitError, match="^numeric-resource-limit$"):
        run_source(f'format("{template}", {{n: big}})', _program(big=BIG))


@pytest.mark.parametrize("last_line", ["big", "print(big)", 'format("{n}", {n: big})'])
def test_the_cli_reports_a_genia_error(capsys, last_line):
    """Command mode prints `Error: numeric-resource-limit` and exits 1."""
    assert _main(["-c", SQUARE + last_line]) == 1
    captured = capsys.readouterr()
    assert captured.err == "Error: numeric-resource-limit\n"
    assert HOST_TEXT not in captured.out


def test_json_stringify_follows_a_lower_host_limit():
    """The JSON check uses the host's current limit, not a fixed bit count."""
    sys.set_int_max_str_digits(640)
    result = format_debug(run_source("json_stringify([n])", _program(n=10**640)))
    assert '"numeric-resource-limit"' in result and HOST_TEXT not in result


@pytest.mark.parametrize("source", [
    'render_csv(sheet([["n", [big]]]))',
    "debug_repr(ref(big))",
    "move_cursor(big, 1)",
], ids=["csv", "ref", "move-cursor"])
def test_other_text_paths_report_the_limit(source):
    """CSV cells, Ref rendering and terminal output use the same rule."""
    with pytest.raises(NumericResourceLimitError, match="^numeric-resource-limit$"):
        run_source(source, _program(big=BIG))


def test_a_pattern_err_carrying_a_large_integer_does_not_fail_early():
    """A named pattern's err Outcome reaches the caller without being rendered."""
    source = "pattern Bad(x) = err(x)\nf(Bad(v)) = 0\nr = f(big)\n\"done\""
    assert run_source(source, _program(big=BIG)) == "done"


def test_an_int_subclass_renders_its_integer_value():
    """Host subclasses cannot change how an Integer is shown."""

    class Odd(int):
        """An int whose own text is wrong."""

        def __str__(self):
            """Return text that is not the number."""
            return "one"

        __repr__ = __str__

    assert format_debug(Odd(7)) == "7"
    with pytest.raises(NumericResourceLimitError):
        format_display(Odd(BIG))


def test_repl_env_reports_the_limit_and_keeps_going(monkeypatch, capsys):
    """`:env` with a too-large binding reports an error and the session continues."""
    import io

    from genia.interpreter import repl

    lines = SQUARE + ":env\n42\n"
    monkeypatch.setattr(sys, "stdin", io.StringIO(lines))
    monkeypatch.setattr("builtins.input", lambda prompt="": _next_line(lines_iter))
    lines_iter = iter(lines.splitlines())
    repl()
    captured = capsys.readouterr()
    assert "Error: numeric-resource-limit" in captured.err
    assert captured.out.rstrip().endswith("42")


def _next_line(lines):
    """Feed the REPL one line, then end of input."""
    try:
        return next(lines)
    except StopIteration:
        raise EOFError from None
