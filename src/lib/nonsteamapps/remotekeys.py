"""Type the TV remote's keys on a keyboard of NonSteamApps' own, and let each go soon after the TV's last press.

On SteamOS, Valve's ``cecd`` reads the TV's remote over HDMI-CEC and types its buttons on a virtual keyboard: it presses
a key on each ``<User Control Pressed>`` and lets it go on ``<User Control Released>``. It reads those messages in the
same task that wakes the TV. When Steam asks SteamOS Manager to make the Steam Machine the TV's active source
(``MakeActive``), as when a button wakes the screen from dimming, SteamOS Manager has ``cecd`` wake the TV (``Wake``).
``cecd`` 0.3.0 then waits twice for a second for a ``<Routing Change>`` that only that task could read, so for about 2
seconds it reads nothing, the release included. The key stays down, and gamescope repeats it 25 times a second after
600 milliseconds, with Steam's navigation sound.

So the user service :data:`UNIT`, which starts with ``cecd``, types the keys itself. It follows ``cecd``'s
``ReceivedMessage`` signals, which carry the time the kernel received each message, presses the key ``cecd`` maps a
button to, and lets it go on the TV's release or :data:`RELEASE_AFTER` after the TV sent the press, as Linux's own CEC
input does, whichever comes first (see :class:`Keys`). Meanwhile ``cecd``'s keyboard types nothing: a fragment of its
configuration maps every UI command to key 0, which the kernel never passes on. That leaves ``cecd``'s ``uinput``
setting alone, which SteamOS Manager reads back as Steam's setting for the remote, and writes again with each of its
changes. The fragment is a link in ``cecd/config.d`` to a file in the session's runtime folder, so that ``cecd``'s own
keys come back with the next session, even if the service never stopped cleanly. While Steam's setting leaves ``cecd``
without its keyboard, the service types nothing either.

The service also logs each press and release the TV sends, and each message that wakes, switches or turns off the TV,
with how long it took to arrive, each key it lets go itself, and each ``MakeActive`` and ``Wake`` call on the session
bus, which ``nonsteamapps remote-log`` shows with ``cecd``'s own log.
"""

from __future__ import annotations

import fcntl
import os
import re
import select
import shutil
import signal
import struct
import subprocess
import time
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Tuple

from . import appmenu, cecwatch
from .config import Paths, xdg_dir
from .fsutil import atomic_write_bytes

UNIT = "nonsteamapps-remote"
CECD_UNIT = "cecd.service"
SETTING = "REMOTE_KEYBOARD"
RELEASE_AFTER = 550_000_000
FRAGMENT = Path("cecd") / "config.d" / "999-nonsteamapps-keyboard.toml"
RUNTIME_FILE = Path("nonsteamapps") / "cecd-keyboard.toml"
INPUT_DEVICES = Path("/proc/bus/input/devices")
UINPUT = Path("/dev/uinput")
LOG = "remote-log.txt"
DAEMON = "com.steampowered.CecDaemon1.Daemon1"
MONITORING = "org.freedesktop.DBus.Monitoring"
PROPERTIES_MATCH = (f"type='signal',sender='{cecwatch.SERVICE}',interface='{cecwatch.PROPERTIES}',member='PropertiesChanged',"
                    f"path='{cecwatch.DAEMON_PATH}'")
MONITORED = ("type='method_call',member='MakeActive'", f"type='method_call',interface='{DAEMON}',member='Wake'")
EV_SYN, EV_KEY, SYN_REPORT = 0, 1, 0
UI_SET_EVBIT, UI_SET_KEYBIT, UI_DEV_SETUP, UI_DEV_CREATE, UI_DEV_DESTROY = 0x40045564, 0x40045565, 0x405C5503, 0x5501, 0x5502
BUS_CEC = 0x1E
FALLBACK_NAME = "cecd remote"
EVENT = struct.Struct("llHHi")
SETUP = struct.Struct("HHHH80sI")
UNREADABLE = appmenu.UNREADABLE
PRESSED, RELEASED = 0x44, 0x45
COMMANDS: Dict[int, Tuple[str, ...]] = {
    0x00: ("select", "ok"), 0x01: ("up",), 0x02: ("down",), 0x03: ("left",), 0x04: ("right",), 0x05: ("right-up",),
    0x06: ("right-down",), 0x07: ("left-up",), 0x08: ("left-down",), 0x09: ("device-root-menu",), 0x0A: ("device-setup-menu",),
    0x0B: ("contents-menu",), 0x0C: ("favorite-menu",), 0x0D: ("back", "exit"), 0x10: ("media-top-menu",),
    0x11: ("media-context-sensitive-menu",), 0x1D: ("number-entry-mode",), 0x1E: ("11",), 0x1F: ("12",), 0x20: ("0", "10"),
    **{0x21 + number: (str(number + 1),) for number in range(9)},
    0x2A: ("dot",), 0x2B: ("enter",), 0x2C: ("clear",), 0x2F: ("next-favorite",), 0x30: ("channel-up",),
    0x31: ("channel-down",), 0x32: ("previous-channel",), 0x33: ("sound-select",), 0x34: ("input-select",),
    0x35: ("display-information",), 0x36: ("help",), 0x37: ("page-up",), 0x38: ("page-down",), 0x40: ("power",),
    0x41: ("volume-up",), 0x42: ("volume-down",), 0x43: ("mute",), 0x44: ("play",), 0x45: ("stop",), 0x46: ("pause",),
    0x47: ("record",), 0x48: ("rewind",), 0x49: ("fast-forward",), 0x4A: ("eject",), 0x4B: ("skip-forward",),
    0x4C: ("skip-backward",), 0x4D: ("stop-record",), 0x4E: ("pause-record",), 0x50: ("angle",), 0x51: ("sub-picture",),
    0x52: ("video-on-demand",), 0x53: ("electronic-program-guide",), 0x54: ("timer-programming",),
    0x55: ("initial-configuration",), 0x56: ("select-broadcast-type",), 0x57: ("select-sound-presentation",),
    0x58: ("audio-description",), 0x59: ("internet",), 0x5A: ("3d-mode",), 0x60: ("play-function",),
    0x61: ("pause-play-function",), 0x62: ("record-function",), 0x63: ("pause-record-function",), 0x64: ("stop-function",),
    0x65: ("mute-function",), 0x66: ("restore-volume-function",), 0x67: ("tune-function",), 0x68: ("select-media-function",),
    0x69: ("select-av-input-function",), 0x6A: ("select-audio-input-function",), 0x6B: ("power-toggle-function",),
    0x6C: ("power-off-function",), 0x6D: ("power-on-function",), 0x71: ("f1", "blue"), 0x72: ("f2", "red"),
    0x73: ("f3", "green"), 0x74: ("f4", "yellow"), 0x75: ("f5",), 0x76: ("data",),
}
WITH_OPERANDS = frozenset({0x56, 0x57, 0x60, 0x67, 0x68, 0x69, 0x6A})
LOGGED = frozenset({PRESSED, RELEASED, 0x04, 0x36, 0x80, 0x81, 0x82, 0x85, 0x86, 0x8A, 0x8B, 0x9D})
OPCODES = {
    0x00: "Feature Abort", 0x04: "Image View On", 0x0D: "Text View On", 0x36: "Standby", 0x46: "Give OSD Name",
    0x47: "Set OSD Name", 0x72: "Set System Audio Mode", 0x7A: "Report Audio Status", 0x7E: "System Audio Mode Status",
    0x80: "Routing Change", 0x81: "Routing Information", 0x82: "Active Source", 0x83: "Give Physical Address",
    0x84: "Report Physical Address", 0x85: "Request Active Source", 0x86: "Set Stream Path", 0x87: "Device Vendor ID",
    0x89: "Vendor Command", 0x8A: "Vendor Remote Button Down", 0x8B: "Vendor Remote Button Up", 0x8C: "Give Device Vendor ID",
    0x8D: "Menu Request", 0x8E: "Menu Status", 0x8F: "Give Device Power Status", 0x90: "Report Power Status",
    0x9D: "Inactive Source", 0x9E: "CEC Version", 0x9F: "Get CEC Version", 0xA0: "Vendor Command With ID",
}


def fragment() -> str:
    """The fragment of ``cecd``'s configuration that maps every UI command, by each of its names, to key 0.

    ``cecd`` merges its configuration files key by key, so a later file can change a mapping but not remove it; mapping
    every name, aliases included, leaves no file's key for any command.
    """
    lines = [f"# NonSteamApps: cecd's keyboard types nothing while {UNIT}.service types the TV remote's keys", "[mappings]"]
    lines += [f'"{name}" = 0' for names in COMMANDS.values() for name in names]
    return "\n".join(lines) + "\n"


def button(operands: bytes) -> bytes:
    """The UI command a press's ``operands`` stand for, as ``cecd`` maps it: its first byte, with the rest only for a
    command that takes an operand of its own, such as ``play-function``."""
    return bytes(operands) if operands[:1] and operands[0] in WITH_OPERANDS else bytes(operands[:1])


def command_name(pressed: bytes) -> str:
    names = COMMANDS.get(pressed[0]) if pressed else None
    return f"{names[0]}{' ' + pressed[1:].hex(' ') if len(pressed) > 1 else ''}" if names else pressed.hex(" ") or "nothing"


def _milliseconds(nanoseconds: int) -> int:
    return max(0, nanoseconds) // 1_000_000


class Keys:
    """The key the TV's remote holds on ``keyboard``: let go on the TV's release, or :data:`RELEASE_AFTER` after the TV
    sent its press, as Linux lets a CEC key go, before gamescope starts repeating it.

    A press is typed as ``cecd`` types it: whatever key is held is let go first, even for a repeat of the same button,
    which a TV sends while it is held. A press that arrives later than :data:`RELEASE_AFTER` after the TV sent it is
    typed once, pressed and let go at once, and a repeat that arrives that late is dropped, since its button was let go
    long ago. Times are nanoseconds of the monotonic clock, by which the kernel times CEC messages.
    """

    def __init__(self, keyboard, mapping: Mapping[bytes, int], after: int = RELEASE_AFTER) -> None:
        self.keyboard, self.mapping, self.after = keyboard, dict(mapping), after
        self.enabled = True
        self.held: Optional[Tuple[bytes, int]] = None
        self.deadline = 0
        self.last: Optional[Tuple[bytes, int]] = None

    def press(self, operands: bytes, sent: int, now: int) -> str:
        """Type a press the TV sent at ``sent``, which arrived ``now``; return what became of it, for the log."""
        pressed = button(operands)
        repeat = self.last is not None and self.last[0] == pressed and 0 <= sent - self.last[1] <= self.after
        self.last = (pressed, sent)
        if not self.enabled:
            return "not typed, as SteamOS's setting leaves the remote's keys off"
        late = now - sent > self.after
        if late and repeat:
            return "a late repeat of a press already let go, dropped"
        self.let_go()
        key = self.mapping.get(pressed)
        if not key:
            return "no key"
        self.keyboard.key(key, 1)
        if late:
            self.keyboard.key(key, 0)
            return f"late, so key {key} pressed and let go at once"
        self.held, self.deadline = (pressed, key), sent + self.after
        return f"key {key} down"

    def release(self) -> str:
        """Type the TV's release; return what became of it, for the log."""
        self.last = None
        if self.held is None:
            return "no key held"
        key = self.held[1]
        self.let_go()
        return f"key {key} up"

    def due(self, now: int) -> Optional[str]:
        """Let go of the held key once :data:`RELEASE_AFTER` has passed since the TV sent its press, and return a line
        for the log when it does."""
        if self.held is None or now < self.deadline:
            return None
        pressed, key = self.held
        self.let_go()
        return f"key {key} ({command_name(pressed)}) let go: the TV's release had not arrived {_milliseconds(self.after)} ms after its press"

    def wait(self, now: int, longest: float) -> float:
        """Seconds until the held key is due, at most ``longest``."""
        if self.held is None:
            return longest
        return max(0.0, min(longest, (self.deadline - now) / 1e9))

    def let_go(self) -> None:
        if self.held is not None:
            key, self.held = self.held[1], None
            self.keyboard.key(key, 0)


def event(kind: int, code: int, value: int) -> bytes:
    """An input event, as ``uinput`` reads one; the kernel gives it its time."""
    return EVENT.pack(0, 0, kind, code, value)


def setup(name: str, ids: Tuple[int, int, int, int]) -> bytes:
    """``uinput``'s ``struct uinput_setup`` for a keyboard named ``name``, with ``ids`` (bus, vendor, product, version)."""
    return SETUP.pack(*ids, name.encode("utf-8")[:79], 0)


class Keyboard:
    """A virtual keyboard made through ``/dev/uinput``, with the keys ``codes`` and no repeat of its own, as ``cecd``'s."""

    def __init__(self, codes: Iterable[int], name: str, ids: Tuple[int, int, int, int], path: Path = UINPUT) -> None:
        self.fd = os.open(path, os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
            for code in sorted(set(codes)):
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
            fcntl.ioctl(self.fd, UI_DEV_SETUP, setup(name, ids))
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except OSError:
            os.close(self.fd)
            raise

    def key(self, code: int, value: int) -> None:
        os.write(self.fd, event(EV_KEY, code, value) + event(EV_SYN, SYN_REPORT, 0))

    def close(self) -> None:
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        except OSError:
            pass
        os.close(self.fd)


def cecd_keyboard(devices: Path = INPUT_DEVICES) -> Tuple[str, Tuple[int, int, int, int]]:
    """The name and IDs of ``cecd``'s keyboard, from the kernel's list of input devices, for NonSteamApps' own to copy,
    so that what tells the remote's keyboard by them still does."""
    try:
        text = Path(devices).read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    for block in text.split("\n\n"):
        name, ids = "", None
        for line in block.splitlines():
            if line.startswith("I: "):
                fields = dict(part.split("=", 1) for part in line[3:].split() if "=" in part)
                try:
                    ids = tuple(int(fields[key], 16) for key in ("Bus", "Vendor", "Product", "Version"))
                except (KeyError, ValueError):
                    ids = None
            elif line.startswith('N: Name="'):
                name = line[len('N: Name="'):].rstrip().removesuffix('"')
        if name.startswith("cecd ") and ids is not None and ids[0] == BUS_CEC:
            return name, ids
    return FALLBACK_NAME, (BUS_CEC, 0, 0, 0)


def config_home(environ: Mapping[str, str]) -> Path:
    home = Path(environ.get("HOME") or Path.home())
    return xdg_dir(environ, "XDG_CONFIG_HOME", home, ".config")


def runtime_dir(environ: Mapping[str, str]) -> Optional[Path]:
    value = environ.get("XDG_RUNTIME_DIR", "")
    return Path(value) if os.path.isabs(value) else None


def _ours(link: Path) -> bool:
    return link.is_symlink() and os.readlink(link).endswith(f"/{RUNTIME_FILE}")


def silence(home: Path, runtime: Path) -> bool:
    """Link :func:`fragment`, in ``runtime``, into ``cecd``'s configuration under ``home``; return ``False`` where a file
    that is not NonSteamApps' link is in the way."""
    link, target = Path(home) / FRAGMENT, Path(runtime) / RUNTIME_FILE
    if (link.exists() or link.is_symlink()) and not _ours(link):
        return False
    atomic_write_bytes(target, fragment().encode("utf-8"))
    target.parent.chmod(0o700)
    if _ours(link) and os.readlink(link) == str(target):
        return True
    link.parent.mkdir(parents=True, exist_ok=True)
    temporary = link.with_name(f".{link.name}.{os.getpid()}")
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(target)
    os.replace(temporary, link)
    return True


def unsilence(home: Path) -> bool:
    """Remove the link :func:`silence` made and the file it leads to; return whether there was a link."""
    link = Path(home) / FRAGMENT
    if not _ours(link):
        return False
    target = Path(os.readlink(link))
    link.unlink()
    target.unlink(missing_ok=True)
    return True


def _sender(initiator: int) -> str:
    return {cecwatch.TV: "TV", cecwatch.AUDIO_SYSTEM: "audio system"}.get(initiator, f"device {initiator:x}")


def called(message: appmenu.Message) -> Optional[str]:
    """A line for the log about a ``MakeActive`` or ``Wake`` call seen on the session bus, or ``None`` for another message."""
    if message.kind != appmenu.METHOD_CALL:
        return None
    member = message.fields.get(appmenu.MEMBER)
    if member == "MakeActive":
        return "MakeActive: SteamOS Manager was asked to make the Steam Machine the TV's active source, for which it has cecd wake the TV"
    if member == "Wake" and message.fields.get(appmenu.INTERFACE) == DAEMON:
        return "Wake: cecd was asked to wake the TV, and reads no message from the TV until it is done"
    return None


def _call(connection: appmenu.Connection, member: str) -> appmenu.Message:
    return connection.call(cecwatch.SERVICE, cecwatch.DAEMON_PATH, cecwatch.CONFIG, member, flags=appmenu.NO_AUTO_START)


def _rules(rules: Iterable[str]) -> bytes:
    inner = appmenu.Writer()
    for rule in rules:
        inner.string(rule)
    body = appmenu.Writer().uint32(len(inner.data))
    body.data += inner.data
    return bytes(body.uint32(0).data)


def monitor(address: str, log: Callable[[str], None]) -> Optional[appmenu.Connection]:
    """A connection that sees the ``MakeActive`` and ``Wake`` calls on the bus at ``address``, or ``None`` where the bus
    lets this program watch no calls."""
    try:
        connection = appmenu.Connection(address)
    except (OSError, ValueError) as exc:
        log(f"cannot follow MakeActive and Wake calls: {exc}")
        return None
    try:
        connection.bus("Hello")
        connection.call(appmenu.BUS, appmenu.BUS_PATH, MONITORING, "BecomeMonitor", "asu", _rules(MONITORED))
        return connection
    except (OSError, EOFError, *UNREADABLE) as exc:
        log(f"cannot follow MakeActive and Wake calls: {exc}")
        connection.close()
        return None


class Remote:
    """What the service holds while it types the remote's keys: its connection to ``cecd``, its keyboard and the key held."""

    def __init__(self, connection: appmenu.Connection, home: Path, runtime: Path, make_keyboard: Callable[..., object],
                 devices: Path, log: Callable[[str], None]) -> None:
        self.connection, self.home, self.runtime = connection, home, runtime
        self.make_keyboard, self.devices, self.log = make_keyboard, devices, log
        self.keyboard = None
        self.keys: Optional[Keys] = None
        self.recheck = False

    def reload(self) -> None:
        _call(self.connection, "Reload")

    def _mapping(self) -> Optional[Dict[bytes, int]]:
        return cecwatch.mappings(cecwatch.config_property(self.connection, "Mappings"))

    def take_over(self) -> bool:
        """Make a keyboard with the keys ``cecd`` maps, then silence ``cecd``'s; return whether the keys are now NonSteamApps'.

        Where ``cecd`` does not take the fragment, it is removed again and the keys stay ``cecd``'s.
        """
        mapping = {pressed: key for pressed, key in (self._mapping() or {}).items() if key}
        if not mapping:
            self.log("cecd maps no button of the TV's remote to a key, so there is nothing to type")
            return False
        name, ids = cecd_keyboard(self.devices)
        try:
            keyboard = self.make_keyboard(mapping.values(), name, ids)
        except OSError as exc:
            self.log(f"cannot make a keyboard through {UINPUT}, so the remote's keys stay cecd's: {exc}")
            return False
        if not silence(self.home, self.runtime):
            self.log(f"{self.home / FRAGMENT} is a file of yours, not NonSteamApps' link, so the remote's keys stay cecd's")
            keyboard.close()
            return False
        try:
            self.reload()
            silenced = self._mapping()
        except (OSError, *UNREADABLE) as exc:
            self.log(f"cecd could not read NonSteamApps' fragment: {exc}")
            silenced = None
        if not silenced or any(silenced.values()):
            self.log("cecd still types the remote's keys itself, so they stay cecd's")
            self.give_back()
            keyboard.close()
            return False
        if self.keyboard is not None:
            self.keys.let_go()
            self.keyboard.close()
        self.keyboard, self.keys = keyboard, Keys(keyboard, mapping)
        self.keys.enabled = self._switched_on()
        self.log(f"typing the TV remote's keys on {name!r}, each let go {_milliseconds(RELEASE_AFTER)} ms after the TV's "
                 f"last press; cecd's keyboard types nothing meanwhile"
                 + ("" if self.keys.enabled else ", and while SteamOS's setting leaves the remote's keys off, neither does this one"))
        return True

    def _switched_on(self) -> bool:
        try:
            return cecwatch.switched_on(cecwatch.config_property(self.connection, "Uinput")) is not False
        except (OSError, *UNREADABLE):
            return True

    def check(self) -> bool:
        """Follow a change of ``cecd``'s configuration: Steam's setting for the remote, or mappings of its own again,
        which are taken over afresh; return ``False`` once the keys are ``cecd``'s again."""
        self.recheck = False
        try:
            mapping = self._mapping()
        except (OSError, *UNREADABLE):
            return True
        if mapping and any(mapping.values()):
            self.log("cecd types the remote's keys itself again, as its configuration changed; taking them over afresh")
            self.give_back(reload=False)
            return self.take_over()
        enabled = self._switched_on()
        if enabled != self.keys.enabled:
            self.keys.let_go()
            self.keys.enabled = enabled
            self.log("SteamOS's setting turned the remote's keys " + ("on" if enabled else "off"))
        return True

    def give_back(self, reload: bool = True) -> None:
        """Remove NonSteamApps' fragment where it is linked in, as one a service that never stopped cleanly left, and
        have ``cecd`` read its configuration again when ``reload``, so that its keys are its own."""
        if unsilence(self.home) and reload:
            try:
                self.reload()
            except (OSError, *UNREADABLE) as exc:
                self.log(f"cecd could not reload: {exc}")

    def close(self) -> None:
        if self.keys is not None:
            self.keys.let_go()
        if self.keyboard is not None:
            self.keyboard.close()
            self.keyboard = None
        self.give_back()

    def handle(self, message: appmenu.Message, now: int) -> None:
        if message.kind != appmenu.SIGNAL:
            return
        interface, member = message.fields.get(appmenu.INTERFACE), message.fields.get(appmenu.MEMBER)
        if interface == cecwatch.PROPERTIES and member == "PropertiesChanged":
            try:
                self.recheck = self.recheck or appmenu.Reader.of(message).string() == cecwatch.CONFIG
            except UNREADABLE:
                pass
            return
        if interface != cecwatch.DEVICE or member != "ReceivedMessage":
            return
        try:
            reader = appmenu.Reader.of(message)
            initiator = reader.byte()
            reader.byte()
            sent = reader.uint64()
            data = reader.byte_array()
        except UNREADABLE:
            return
        line = self.received(initiator, sent, data, now)
        if line:
            self.log(line)

    def received(self, initiator: int, sent: int, data: bytes, now: int) -> Optional[str]:
        """Type what the TV sent at ``sent``, which arrived ``now``, and return a line for the log about it: about the
        remote's buttons, and the messages that wake, switch or turn off the TV, which cecd's wait can also hold back,
        but not the TV's routine questions, such as its power status every few seconds."""
        if not data or data[0] not in LOGGED:
            return None
        late = f"{_milliseconds(now - sent)} ms on the way"
        opcode = data[0]
        if opcode == PRESSED and len(data) > 1:
            return f"{_sender(initiator)} pressed {command_name(button(data[1:]))} ({data.hex(' ')}), {late}: {self.keys.press(data[1:], sent, now)}"
        if opcode == RELEASED:
            return f"{_sender(initiator)} let go ({data.hex(' ')}), {late}: {self.keys.release()}"
        return f"{_sender(initiator)} sent {OPCODES.get(opcode, 'a message')} ({data.hex(' ')}), {late}"


def _print(line: str) -> None:
    print(line, flush=True)


def serve(stopping: Callable[[], bool], environ: Mapping[str, str] = os.environ, log: Callable[[str], None] = _print,
          make_keyboard: Callable[..., object] = Keyboard, devices: Path = INPUT_DEVICES, clock: Callable[[], int] = time.monotonic_ns,
          interval: float = 0.5, ready: Callable[[], None] = lambda: None) -> int:
    """Type the TV remote's keys until ``stopping()``; return the service's exit status.

    Where it cannot take the keys over, it leaves them to ``cecd`` and returns 0, so that systemd does not start it
    again; it returns 1 when it loses the bus or its keyboard, so that systemd does. ``ready()`` is called once it types
    them.
    """
    address, runtime, home = appmenu.session_bus(environ), runtime_dir(environ), config_home(environ)
    if not address or runtime is None:
        log("there is no session bus or runtime folder, so the remote's keys stay cecd's")
        return 0
    try:
        connection = appmenu.Connection(address, timeout=5.0)
    except (OSError, ValueError) as exc:
        log(f"cannot reach the session bus: {exc}")
        return 1
    remote = Remote(connection, home, runtime, make_keyboard, devices, log)
    watcher: Optional[appmenu.Connection] = None
    try:
        connection.bus("Hello")
        for rule in (cecwatch.MATCH, PROPERTIES_MATCH):
            connection.bus("AddMatch", "s", bytes(appmenu.Writer().string(rule).data))
        remote.give_back()
        if not remote.take_over():
            return 0
        watcher = monitor(address, log)
        ready()
        while not stopping():
            sockets = [connection.socket] + ([watcher.socket] if watcher else [])
            readable = select.select(sockets, [], [], 0 if connection.pending else remote.keys.wait(clock(), interval))[0]
            if connection.pending or connection.socket in readable:
                for message in connection.messages():
                    remote.handle(message, clock())
            if watcher and watcher.socket in readable:
                try:
                    lines = [line for line in map(called, watcher.messages()) if line]
                except (OSError, EOFError, *UNREADABLE) as exc:
                    log(f"stopped following MakeActive and Wake calls: {exc}")
                    watcher.close()
                    watcher, lines = None, []
                for line in lines:
                    log(line)
            line = remote.keys.due(clock())
            if line:
                log(line)
            if remote.recheck and remote.keys.held is None and not remote.check():
                return 0
        return 0
    except (OSError, EOFError, *UNREADABLE) as exc:
        log(f"stopped typing the remote's keys: {exc}")
        return 1
    finally:
        try:
            remote.close()
        except OSError as exc:
            log(f"could not give cecd its keys back: {exc}")
        if watcher:
            watcher.close()
        connection.close()


def restore(environ: Mapping[str, str] = os.environ, log: Callable[[str], None] = _print) -> int:
    """Give ``cecd`` its keys back after the service stopped, as its ``ExecStopPost`` does, in case it could not itself."""
    if not unsilence(config_home(environ)):
        return 0
    address = appmenu.session_bus(environ)
    try:
        connection = appmenu.Connection(address, timeout=5.0) if address else None
    except (OSError, ValueError):
        connection = None
    if connection is None:
        return 0
    try:
        connection.bus("Hello")
        _call(connection, "Reload")
        log("cecd types the TV remote's keys again")
    except (OSError, EOFError, *UNREADABLE) as exc:
        log(f"cecd could not reload: {exc}")
    finally:
        connection.close()
    return 0


def run(restoring: bool) -> int:
    """The service's command: type the keys until systemd stops it, or with ``restoring`` give ``cecd`` its keys back."""
    if restoring:
        return restore()
    stopped: List[int] = []
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda received, frame: stopped.append(received))
    return serve(lambda: bool(stopped))


def _available() -> bool:
    return shutil.which("systemctl") is not None


def _systemctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["systemctl", "--user", *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)


def _succeeds(*args: str) -> bool:
    try:
        return _systemctl(*args).returncode == 0
    except OSError:
        return False


def _unit(paths: Paths) -> bytes:
    template = paths.program / "share" / "systemd" / f"{UNIT}.service"
    return template.read_text(encoding="utf-8").replace("@LAUNCHER@", str(paths.launcher)).encode("utf-8")


def install(paths: Paths) -> Optional[bool]:
    """Install and enable the service, which starts with ``cecd``, and start it afresh where ``cecd`` runs.

    Returns whether the service is new or changed, or ``None`` when systemd could not enable it.
    """
    if not _available():
        return None
    path = paths.systemd / f"{UNIT}.service"
    content = _unit(paths)
    changed = not path.is_file() or path.read_bytes() != content
    if changed:
        atomic_write_bytes(path, content)
    if not (_succeeds("daemon-reload") and _succeeds("enable", f"{UNIT}.service")):
        return None
    if _succeeds("is-active", "--quiet", CECD_UNIT):
        _succeeds("restart", f"{UNIT}.service")
    return changed


def remove(paths: Paths, environ: Mapping[str, str] = os.environ) -> bool:
    """Stop and remove the service, which gives ``cecd`` its keys back; return whether it was installed."""
    path = paths.systemd / f"{UNIT}.service"
    found = path.exists()
    if found and _available():
        _succeeds("disable", "--now", f"{UNIT}.service")
    path.unlink(missing_ok=True)
    if found and _available():
        _succeeds("daemon-reload")
    restore(environ, lambda line: None)
    return found


def _state() -> str:
    try:
        return _systemctl("is-active", f"{UNIT}.service").stdout.strip() if _available() else ""
    except OSError:
        return ""


def running(paths: Paths) -> bool:
    """Whether the service is installed and types the remote's keys now."""
    return (paths.systemd / f"{UNIT}.service").exists() and _state() == "active"


def status(paths: Paths) -> str:
    if not (paths.systemd / f"{UNIT}.service").exists():
        return "cecd's keyboard"
    state = _state()
    if state == "active":
        return f"NonSteamApps' keyboard, each key let go {_milliseconds(RELEASE_AFTER)} ms after the TV's last press ({UNIT}.service)"
    return f"cecd's keyboard ({UNIT}.service {state or 'unknown'})"


def since(value: str) -> str:
    """When the log starts, as ``journalctl`` takes it: a time ago, such as ``10min`` or ``2h``, becomes ``-10min`` or
    ``-2h``; a time such as ``21:30``, or ``today``, stays as it is."""
    value = value.strip()
    return f"-{value}" if re.fullmatch(r"\d+ ?(s|sec|m|min|h|hours?|d|days?)", value) else value


def log_command(start: str, follow: bool) -> List[str]:
    """The ``journalctl`` command that shows ``cecd``'s log and the service's together, in the order they happened."""
    command = ["journalctl", "--user", "--no-pager", "--output=short-precise", f"--unit={CECD_UNIT}", f"--unit={UNIT}.service",
               f"--since={since(start)}"]
    return command + ["--follow"] if follow else command
