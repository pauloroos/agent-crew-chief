"""The ledger's lock when the system refuses access to it."""

from __future__ import annotations

import os
import sys

import pytest

from crew_chief import ledger


def _deny(monkeypatch, times: int) -> list[int]:
    """The first ``times`` tries to create the lock are refused, as Windows does while another process deletes it."""
    opened, tries = os.open, []

    def refuse(path, *args, **kwargs):
        tries.append(1)
        if len(tries) <= times:
            raise PermissionError(13, "Permission denied", str(path))
        return opened(path, *args, **kwargs)

    monkeypatch.setattr(ledger.os, "open", refuse)
    monkeypatch.setattr(ledger.time, "sleep", lambda seconds: None)
    return tries


def test_on_windows_a_refused_lock_is_a_busy_one_for_a_while(monkeypatch, ledger_home):
    _deny(monkeypatch, 3)
    monkeypatch.setattr(sys, "platform", "win32")
    with ledger.locked():
        assert (ledger_home / ".lock").exists()
    assert not (ledger_home / ".lock").exists()


def test_a_folder_without_permission_is_still_an_error(monkeypatch):
    for platform, expected in (("win32", ledger.LOCK_DENIED_TRIES + 1), ("linux", 1)):
        with monkeypatch.context() as patch:
            tries = _deny(patch, 10**6)
            patch.setattr(sys, "platform", platform)
            with pytest.raises(PermissionError), ledger.locked():
                pass
            assert len(tries) == expected, platform
