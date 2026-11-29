"""A polkit action an app needs that SteamOS does not ship, as Bitwarden's, with which its desktop app asks for the
account's password before it unlocks: its "Unlock with system authentication" on Linux, which its browser
extension then unlocks through.

Bitwarden checks with polkit that its action, ``com.bitwarden.Bitwarden.unlock``, exists; from its Flatpak it
cannot add it, as it would write it into ``/usr/share/polkit-1/actions``, which SteamOS keeps read-only. polkit
also reads actions from ``/etc/polkit-1/actions``, as it does from version 126, older than SteamOS 3.9's 127 and
3.10's 128, and SteamOS keeps that folder through its updates. Writing there takes ``sudo``, as opening LocalSend's port does
(see :mod:`firewall`). ``NONSTEAMAPPS_POLKIT_ROOT`` names another folder to find both under, as the tests and the
sandbox do.
"""

from __future__ import annotations

import os
import subprocess
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import List, Optional, Sequence

SYSTEM = Path("usr/share/polkit-1/actions")
LOCAL = Path("etc/polkit-1/actions")
VARIABLE = "NONSTEAMAPPS_POLKIT_ROOT"


class PolkitError(RuntimeError):
    """A change that failed, with the ``commands`` that make it by hand."""

    def __init__(self, reason: str, commands: Sequence[str]) -> None:
        super().__init__(reason)
        self.commands = list(commands)


def action_id(policy: Path) -> str:
    """The ID of the action that the policy file ``policy`` defines."""
    found = ElementTree.parse(str(policy)).getroot().find("action")
    if found is None or not found.get("id"):
        raise ValueError(f"{policy} defines no action")
    return str(found.get("id"))


class Polkit:
    """The policy file ``policy``, NonSteamApps' copy, installed into the folder polkit reads local actions from."""

    def __init__(self, policy: Path, sudo: str = "sudo") -> None:
        self.policy = Path(policy)
        self.sudo = sudo
        root = Path(os.environ.get(VARIABLE) or "/")
        self.system = root / SYSTEM
        self.folder = root / LOCAL

    @property
    def path(self) -> Path:
        return self.folder / self.policy.name

    def present(self) -> bool:
        """Whether the action is installed, by the system's own packages or into the local folder."""
        return (self.system / self.policy.name).is_file() or self.path.is_file()

    def _run(self, command: List[str]) -> None:
        """Run ``command`` through ``sudo``, which asks for the password on the terminal; raise :class:`PolkitError` with the
        command to run by hand when it fails."""
        manual = ["sudo " + " ".join(command)]
        try:
            result = subprocess.run([self.sudo, *command], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
        except OSError as exc:
            raise PolkitError(str(exc), manual) from exc
        if result.returncode != 0:
            said = result.stderr.strip().splitlines()
            raise PolkitError(said[-1] if said else f"exit status {result.returncode}", manual)

    def install(self) -> None:
        """Copy the policy into the local folder."""
        self._run(["install", "-D", "-m", "644", str(self.policy), str(self.path)])

    def remove(self, path: Optional[Path] = None) -> None:
        """Remove the policy from the local folder, or from ``path``, where it was installed."""
        self._run(["rm", "-f", str(path or self.path)])
