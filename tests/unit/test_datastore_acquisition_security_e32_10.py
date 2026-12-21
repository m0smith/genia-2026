"""S1 at acquisition: the config_provider/binding path is a protected sink (contract §11 S1, z-1; issue #1393 E32-10)."""

import pytest

from genia import run_source
from genia.utf8 import format_debug

SECRET = 'secret = secret_get(datastore_fixture_config, "user", quote(use))\n'
AUTH = "some(datastore_fixture_authority)"


def _acquire(args):
    """Call datastore_peer with `args` in a scope's work and render the outcome, audits and provider calls."""
    from hosts.python.exec_datastore_fixture import fixture_env

    source = (SECRET + f"o = lifecycle_scope([], (s) -> datastore_peer({args}))\n"
              "f = o.primary_failure\n"
              "st = datastore_fixture_stats(datastore_fixture_binding)\n"
              "[o.status, f.phase, f.reason, datastore_fixture_audit(datastore_fixture_authority), st.provider_calls]")
    return format_debug(run_source(source, fixture_env({"collections": {}})))


@pytest.mark.parametrize("args, identifier", [
    (f"quote(db), datastore_fixture_binding, secret, {AUTH}", "protected-value: datastore.peer"),
    (f"secret, datastore_fixture_binding, datastore_fixture_config, {AUTH}", "protected-value: datastore.peer"),
    (f"quote(db), [secret], datastore_fixture_config, {AUTH}", "protected-value: datastore.peer"),
    ("quote(db), datastore_fixture_binding, datastore_fixture_config, some(secret)", "protected-value: datastore.peer"),
    (f"quote(db), datastore_fixture_authority, datastore_fixture_config, {AUTH}",
     "declassification-authority: datastore.peer"),
    (f"quote(db), datastore_fixture_binding, [datastore_fixture_authority], {AUTH}",
     "declassification-authority: datastore.peer"),
    (f"some(datastore_fixture_authority), datastore_fixture_binding, datastore_fixture_config, {AUTH}",
     "declassification-authority: datastore.peer"),
])
def test_acquisition_arguments_raise_the_security_identifier_first(args, identifier):
    """A protected value or authority outside the designated authority slot raises S1, before the kind check (S1, V3 step 1)."""
    out = _acquire(args)
    assert out.startswith("[error, work, ")
    assert identifier in out
    assert out.endswith(", 0, 0]")
    assert "fixture-user" not in out


def test_mismatched_authority_in_its_slot_stays_misuse():
    """A2: an authority in the authority slot that does not match is misuse, not S1 (guard)."""
    out = _acquire("quote(db), datastore_fixture_binding, datastore_fixture_config, "
                   "some(datastore_fixture_authority_mismatched)")
    assert '"datastore-misuse: datastore_peer"' in out and "declassification-authority" not in out
    assert out.endswith(", 0, 0]")  # no audit and no provider call (A2)


def test_a_valid_acquisition_is_unchanged():
    """The designated authority in its slot passes the security check (guard)."""
    from hosts.python.exec_datastore_fixture import fixture_env

    out = format_debug(run_source(
        f"p = datastore_peer(quote(db), datastore_fixture_binding, datastore_fixture_config, {AUTH})\n"
        "o = lifecycle_scope([p], (s) -> 1)\no.status", fixture_env({"collections": {}})))
    assert out == "ok"


def test_the_raised_message_is_exactly_the_identifier_outside_a_scope():
    """S3, z-1: outside any scope the raise reaches the caller, and its message is the identifier only."""
    from hosts.python.exec_datastore_fixture import fixture_env

    with pytest.raises(TypeError) as raised:
        run_source("datastore_peer(quote(db), datastore_fixture_authority, datastore_fixture_config, "
                   "some(datastore_fixture_authority))", fixture_env({"collections": {}}))
    assert str(raised.value) == "declassification-authority: datastore.peer"
