import os
import shutil
import sys
import pytest

from sysmate.sysmate_tui import run_cmd


def test_run_cmd_echo():
    echo_bin = shutil.which("echo") or "/bin/echo"
    if not echo_bin or not os.path.exists(echo_bin):
        pytest.skip("echo binary not available")
    out = run_cmd([echo_bin, "hello"])
    assert "hello" in out


def test_run_cmd_timeout():
    sleep_bin = shutil.which("sleep") or "/bin/sleep"
    if not sleep_bin or not os.path.exists(sleep_bin):
        pytest.skip("sleep binary not available")
    out = run_cmd([sleep_bin, "2"], timeout=0.1)
    assert out.startswith("[Hata] Timeout")
