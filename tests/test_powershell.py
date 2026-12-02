"""Tests for the centralized PowerShell runner. """

import json
import subprocess
from unittest.mock import patch

import pytest

from argos.core.powershell import (
    PowerShellError,
    PowerShellNotFoundError,
    PowerShellRunner,
)


def test_detect_executable_prefers_pwsh() -> None:
    executable = r"C:\Program Files\PowerShell\7\pwsh.exe"
    with patch("argos.core.powershell.shutil.which", return_value=executable) as which:
        assert PowerShellRunner._detect_executable() == executable

    which.assert_called_once_with("pwsh")


def test_detect_executable_falls_back_to_windows_powershell() -> None:
    executable = (
        r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
    )
    with patch("argos.core.powershell.shutil.which") as which:
        which.side_effect = [None, executable]

        assert PowerShellRunner._detect_executable() == executable

    which.assert_called_with("powershell.exe")


def test_detect_executable_raises_when_powershell_is_missing() -> None:
    with (
        patch("argos.core.powershell.shutil.which", return_value=None),
        pytest.raises(PowerShellNotFoundError),
    ):
        PowerShellRunner._detect_executable()


def test_run_builds_noninteractive_command() -> None:
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="value\n",
        stderr="",
    )

    with patch("argos.core.powershell.subprocess.run", return_value=completed) as run:
        result = PowerShellRunner(executable="pwsh").run("Write-Output value")

    assert result.stdout == "value"
    assert result.succeeded is True
    run.assert_called_once_with(
        [
            "pwsh",
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new();\n"
            "Write-Output value",
        ],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )


def test_run_raises_for_failed_command() -> None:
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=1,
        stdout="",
        stderr="failure",
    )

    with (
        patch("argos.core.powershell.subprocess.run", return_value=completed),
        pytest.raises(PowerShellError, match="failure"),
    ):
        PowerShellRunner(executable="pwsh").run("Broken-Command")


def test_run_json_parses_structured_output() -> None:
    payload = {"Computer": "TEST-PC"}

    with patch.object(
        PowerShellRunner,
        "run",
        return_value=type(
            "Result",
            (),
            {
                "stdout": json.dumps(payload),
            },
        )(),
    ):
        result = PowerShellRunner(executable="pwsh").run_json("Get-TestData")

    assert result == payload
