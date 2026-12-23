"""Rendering a very large Integer gives a Genia error, never host text (#1418)."""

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
