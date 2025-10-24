import types
import shutil
import pytest

import sysmate.sysmate_tui as m


def test_get_system_info_returns_str():
    s = m.get_system_info()
    assert isinstance(s, str) and len(s) > 0


def test_get_disk_usage_returns_str():
    s = m.get_disk_usage()
    assert isinstance(s, str)


def test_get_cpu_ram_returns_str():
    s = m.get_cpu_ram()
    assert isinstance(s, str)


def test_get_network_info_returns_str():
    s = m.get_network_info()
    assert isinstance(s, str)


def test_get_services_returns_str():
    s = m.get_services()
    assert isinstance(s, str)


def test_do_update_check_skips_when_no_apt(monkeypatch):
    original_which = m.shutil.which

    def fake_which(name):
        if name == "apt":
            return None
        return original_which(name)

    monkeypatch.setattr(m.shutil, "which", fake_which)
    s = m.do_update_check()
    assert isinstance(s, str)
