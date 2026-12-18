"""R32 acquisition only. Host bindings own all credentials and session effects."""

from threading import Lock, get_ident

from .configuration import _valid_key, declassify, get_secret_configuration
from .lifecycle_runtime import GeniaLifecycleScope
from .values import (
    GeniaConfigProvider, GeniaDeclassificationAuthority, GeniaMap, GeniaOptionErr,
    GeniaOptionNone, GeniaOptionSome, GeniaSymbol, make_none, symbol,
)

_PURPOSE = "datastore_connect"


def record(**fields):
    """Build a fresh Genia record in declaration order."""
    result = GeniaMap()
    for key, value in fields.items():
        result = result.put(key, value)
    return result


class Binding:
    """A host fixes credential names, endpoint behavior and diagnostic family."""

    def __init__(self, provider, keys, acquire, release):
        """Capture trusted callbacks without contacting the provider."""
        self.provider = provider
        self.keys = tuple(keys)
        self.acquire = acquire
        self.release = release

    def __repr__(self):
        """Keep keys, callbacks and credentials out of rendering."""
        return "<datastore-binding>"


class _Handle:
    """Opaque per-entry identity. The peer owns the underlying session."""

    def __init__(self, provider):
        """Expose only the provider family and lifetime internally."""
        self.provider = provider
        self.live = True

    def __repr__(self):
        """Do not render session details."""
        return "<datastore>"


def capabilities(handle):
    """Report only currently implemented operations on a live handle."""
    if not isinstance(handle, _Handle):
        raise TypeError("datastore-misuse: datastore_capabilities")
    if not handle.live:
        raise TypeError("datastore-expired: datastore_capabilities")
    values = record(nil=False, string=False, boolean=False, bytes=False,
                    integer=make_none("unsupported"), decimal=make_none("unsupported"),
                    rational=False, float64=False, list=False, map=False, map_keys=symbol("string"))
    return record(provider=symbol(handle.provider), read=False, key_lookup=False, tabular_read=False,
                  submit=False, atomic_submit=False, transaction=False, change_feed=False,
                  resume=False, dialects=[], values=values)


def _unavailable(cause):
    """Normalize acquisition failures without carrying provider messages."""
    return GeniaOptionErr("datastore-unavailable", record(stage=symbol("acquire"), cause=symbol(cause)))


def datastore_peer(name, binding, config, authority):
    """Validate identity and purpose before a scope can perform any lookup."""
    misuse = "datastore-misuse: datastore_peer"
    if not (isinstance(name, GeniaSymbol) and name.name and isinstance(binding, Binding)
            and isinstance(config, GeniaConfigProvider)
            and all(_valid_key(key) for key in binding.keys)):
        raise TypeError(misuse)
    if binding.keys:
        if not (isinstance(authority, GeniaOptionSome)
                and isinstance(authority.value, GeniaDeclassificationAuthority)
                and authority.value._allows(config._identity, _PURPOSE)):
            raise TypeError(misuse)
    elif not isinstance(authority, GeniaOptionNone) or authority.reason != "nil":
        raise TypeError(misuse)

    sessions = {}
    lock = Lock()

    def enter(scope):
        """Finish all lookups before auditing, then acquire exactly once.

        Acquisition is refused unless the scope is entering a descriptor whose
        enter and exit are both this peer's own, so R14 records the handle for
        the paired release. A wrapper could otherwise acquire and then fail,
        which R14 does not unwind. The call must also come from the thread R14
        is entering with, so a scope handed to another thread cannot acquire.
        """
        if not (isinstance(scope, GeniaLifecycleScope) and scope.lifetime == "entering"
                and isinstance(scope.entering_peer, GeniaMap)
                and scope.entering_peer.get("enter") is enter
                and scope.entering_peer.get("exit") is exit_
                and scope.entering_thread == get_ident()):
            raise TypeError(misuse)
        with lock:
            if scope in sessions:
                raise TypeError(misuse)
            sessions[scope] = None
        try:
            return acquire(scope)
        finally:
            with lock:
                if sessions.get(scope) is None:
                    sessions.pop(scope, None)

    def acquire(scope):
        """Reserve the scope before calling any provider, without holding the lock."""
        protected = []
        # Only a lookup err Outcome is a configuration error (contract §3, enter
        # step 2). Keys were validated at construction, so a raising lookup is a
        # host fault; it raises misuse with no foreign message (S3, R14 reason).
        for key in binding.keys:
            try:
                outcome = get_secret_configuration(config, key, symbol(_PURPOSE))
            except Exception:
                raise TypeError(misuse) from None
            if isinstance(outcome, GeniaOptionNone) and outcome.reason == "config-missing":
                return _unavailable("config_missing")
            if not isinstance(outcome, GeniaOptionSome):
                return _unavailable("config_error")
            protected.append(outcome.value)
        # Construction already checked provider identity and purpose, so declassify
        # can fail here only through its audit recorder. Report it as audit_error,
        # without the recorder's message, and never acquire after it.
        try:
            credentials = tuple(declassify(authority.value, value) for value in protected)
        except Exception:
            return _unavailable("audit_error")
        try:
            session = binding.acquire(credentials)
        except Exception:
            return _unavailable("unavailable")
        handle = _Handle(binding.provider)
        with lock:
            sessions[scope] = handle, session
        return GeniaOptionSome(handle)

    def exit_(scope, summary):
        """Expire the handle before cleanup even when provider release fails."""
        if not isinstance(scope, GeniaLifecycleScope) or scope.lifetime != "exiting":
            raise TypeError(misuse)
        with lock:
            if sessions.get(scope) is None:
                raise TypeError(misuse)
            handle, session = sessions.pop(scope)
            handle.live = False
        try:
            binding.release(session)
        except Exception:
            return GeniaOptionErr("datastore-other", record(stage=symbol("exit")))
        return GeniaOptionSome("nil")

    return record(name=name, enter=enter, exit=exit_)
