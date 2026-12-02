import os
import queue
import select
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import _fakes
from nonsteamapps import appmenu, cecwatch, remote, remotekeys

DEVICE_PATH = "/com/steampowered/CecDaemon1/Devices/cec0"
MANAGER = "com.steampowered.SteamOSManager1"
MAPPED = {b"\x00": 28, b"\x01": 103, b"\x02": 108, b"\x60": 207}
MS = 1_000_000
DEVICES = """I: Bus=0003 Vendor=046d Product=c52b Version=0111
N: Name="Logitech USB Receiver"
H: Handlers=sysrq kbd event3

I: Bus=001e Vendor=0000 Product=0000 Version=0000
N: Name="cecd DP-1"
P: Phys=
H: Handlers=kbd event9
"""


class FakeKeyboard:
    made = []

    def __init__(self, codes, name, ids):
        self.codes, self.name, self.ids = sorted(set(codes)), name, ids
        self.events, self.closed = [], False
        FakeKeyboard.made.append(self)

    def key(self, code, value):
        self.events.append((code, value))

    def close(self):
        self.closed = True


def received(initiator, destination, nanoseconds, data):
    return bytes((initiator, destination)) + bytes(6) + struct.pack("<QI", nanoseconds, len(data)) + data


def mappings(entries):
    data = bytearray(b"\x06a(ayq)\x00")
    at = len(data)
    data += bytes(8)
    for pressed, key in entries.items():
        data += bytes(-len(data) % 8) + struct.pack("<I", len(pressed)) + pressed
        data += bytes(-len(data) % 2) + struct.pack("<H", key)
    struct.pack_into("<I", data, at, len(data) - at - 8)
    return bytes(data)


def strings(body, count):
    found, offset = [], 0
    for _ in range(count):
        offset += -offset % 4
        (length,) = struct.unpack_from("<I", body, offset)
        found.append(body[offset + 4:offset + 4 + length].decode())
        offset += length + 5
    return found


def wait_for(condition, seconds=10.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class FragmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "config"
        self.runtime = Path(self.tmp.name) / "run"
        self.link = self.home / remotekeys.FRAGMENT

    def test_every_name_cecd_knows_maps_to_key_0_after_every_other_file(self):
        mapped = tomllib.loads(remotekeys.fragment())["mappings"]
        self.assertEqual(set(mapped.values()), {0})
        self.assertEqual(len(mapped), 95)
        for alias in ("select", "ok", "back", "exit", "0", "10", "f1", "blue", "f4", "yellow", "3d-mode", "f5"):
            self.assertIn(alias, mapped)
        self.assertLessEqual({name for name, _ in remote.CECD_MAPPINGS} | set(remote.CECD_LEFT_OUT), set(mapped))
        order = sorted(["999-nonsteamapps-keyboard.toml", "99-steamos-manager.toml", "50-nonsteamapps.toml", "00-steamos-manager.toml"])
        self.assertEqual(order[-1], remotekeys.FRAGMENT.name)

    def test_the_fragment_is_a_link_into_the_runtime_folder_and_goes_with_it(self):
        self.assertTrue(remotekeys.silence(self.home, self.runtime))
        target = self.runtime / remotekeys.RUNTIME_FILE
        self.assertEqual(os.readlink(self.link), str(target))
        self.assertEqual(self.link.read_text(), remotekeys.fragment())
        self.assertEqual(target.parent.stat().st_mode & 0o777, 0o700)
        self.assertTrue(remotekeys.silence(self.home, self.runtime))
        target.unlink()
        self.assertFalse(self.link.exists())
        self.assertTrue(remotekeys.unsilence(self.home))
        self.assertFalse(self.link.is_symlink())
        self.assertFalse(remotekeys.unsilence(self.home))

    def test_a_file_of_the_users_stays_as_it_is(self):
        self.link.parent.mkdir(parents=True)
        self.link.write_text('[mappings]\n"up" = 103\n')
        self.assertFalse(remotekeys.silence(self.home, self.runtime))
        self.assertFalse(remotekeys.unsilence(self.home))
        self.assertEqual(self.link.read_text(), '[mappings]\n"up" = 103\n')
        self.link.unlink()
        self.link.symlink_to(Path(self.tmp.name) / "elsewhere.toml")
        self.assertFalse(remotekeys.silence(self.home, self.runtime))
        self.assertFalse(remotekeys.unsilence(self.home))
        self.assertTrue(self.link.is_symlink())


class KeysTests(unittest.TestCase):
    def setUp(self):
        self.keyboard = FakeKeyboard([], "cecd DP-1", (0x1E, 0, 0, 0))
        self.keys = remotekeys.Keys(self.keyboard, MAPPED)

    def test_a_press_and_its_release_type_the_key(self):
        self.assertEqual(self.keys.press(b"\x01", 1000 * MS, 1003 * MS), "key 103 down")
        self.assertIsNone(self.keys.due(1500 * MS))
        self.assertEqual(self.keys.release(), "key 103 up")
        self.assertEqual(self.keyboard.events, [(103, 1), (103, 0)])
        self.assertIsNone(self.keys.due(2000 * MS))
        self.assertEqual(self.keys.release(), "no key held")

    def test_a_key_without_its_release_is_let_go_550_ms_after_the_tv_sent_the_press(self):
        self.keys.press(b"\x01", 1000 * MS, 1100 * MS)
        self.assertAlmostEqual(self.keys.wait(1100 * MS, 1.0), 0.45)
        self.assertIsNone(self.keys.due(1549 * MS))
        self.assertEqual(self.keys.due(1550 * MS), "key 103 (up) let go: the TV's release had not arrived 550 ms after its press")
        self.assertEqual(self.keyboard.events, [(103, 1), (103, 0)])
        self.assertEqual(self.keys.wait(1600 * MS, 1.0), 1.0)

    def test_a_button_held_on_the_tv_types_its_key_again_with_each_repeat_as_cecd_does(self):
        for sent in (1000, 1400, 1800):
            self.assertEqual(self.keys.press(b"\x02", sent * MS, (sent + 5) * MS), "key 108 down")
        self.assertEqual(self.keys.release(), "key 108 up")
        self.assertEqual(self.keyboard.events, [(108, 1), (108, 0), (108, 1), (108, 0), (108, 1), (108, 0)])

    def test_while_cecd_wakes_the_tv_its_late_messages_type_no_more(self):
        self.keys.press(b"\x01", 1000 * MS, 1004 * MS)
        self.assertIsNotNone(self.keys.due(1550 * MS))
        for sent in (1300, 1600, 1900):
            self.assertEqual(self.keys.press(b"\x01", sent * MS, 3100 * MS), "a late repeat of a press already let go, dropped")
        self.assertEqual(self.keys.release(), "no key held")
        self.assertEqual(self.keyboard.events, [(103, 1), (103, 0)])

    def test_a_late_press_of_its_own_is_typed_once(self):
        self.assertEqual(self.keys.press(b"\x00", 1000 * MS, 3000 * MS), "late, so key 28 pressed and let go at once")
        self.keys.release()
        self.assertEqual(self.keys.press(b"\x00", 1200 * MS, 3001 * MS), "late, so key 28 pressed and let go at once")
        self.assertEqual(self.keyboard.events, [(28, 1), (28, 0), (28, 1), (28, 0)])
        self.assertIsNone(self.keys.held)

    def test_another_button_lets_the_held_key_go_and_one_without_a_key_types_nothing(self):
        self.keys.press(b"\x01", 1000 * MS, 1001 * MS)
        self.keys.press(b"\x02", 1100 * MS, 1101 * MS)
        self.assertEqual(self.keys.press(b"\x0d", 1200 * MS, 1201 * MS), "no key")
        self.assertEqual(self.keyboard.events, [(103, 1), (103, 0), (108, 1), (108, 0)])

    def test_operands_count_only_for_the_commands_that_take_them(self):
        self.assertEqual(remotekeys.button(b"\x00\xff"), b"\x00")
        self.assertEqual(remotekeys.button(b"\x60\x24"), b"\x60\x24")
        self.assertEqual(self.keys.press(b"\x60\x24", 1000 * MS, 1001 * MS), "no key")
        self.assertEqual(self.keys.press(b"\x60", 1100 * MS, 1101 * MS), "key 207 down")
        self.assertEqual(remotekeys.command_name(b"\x60\x24"), "play-function 24")
        self.assertEqual(remotekeys.command_name(b"\x99"), "99")

    def test_while_steams_setting_is_off_nothing_is_typed(self):
        self.keys.enabled = False
        self.assertIn("SteamOS's setting", self.keys.press(b"\x01", 1000 * MS, 1001 * MS))
        self.assertEqual(self.keyboard.events, [])


class KeyboardTests(unittest.TestCase):
    def test_uinputs_structures(self):
        setup = remotekeys.setup("cecd DP-1", (0x1E, 1, 2, 3))
        self.assertEqual(len(setup), 92)
        self.assertEqual(struct.unpack_from("HHHH", setup), (0x1E, 1, 2, 3))
        self.assertEqual(setup[8:88].rstrip(b"\0"), b"cecd DP-1")
        self.assertEqual(len(remotekeys.setup("x" * 200, (0, 0, 0, 0))[8:88].rstrip(b"\0")), 79)
        self.assertEqual(remotekeys.event(1, 103, 1), struct.pack("llHHi", 0, 0, 1, 103, 1))

    def test_a_file_that_is_not_uinput_makes_no_keyboard(self):
        with tempfile.NamedTemporaryFile() as handle:
            opened = len(os.listdir("/proc/self/fd"))
            with self.assertRaises(OSError):
                remotekeys.Keyboard([103], "cecd", (0x1E, 0, 0, 0), Path(handle.name))
            self.assertEqual(len(os.listdir("/proc/self/fd")), opened)

    def test_cecds_keyboard_is_found_by_its_name_and_bus(self):
        with tempfile.TemporaryDirectory() as folder:
            devices = Path(folder) / "devices"
            devices.write_text(DEVICES)
            self.assertEqual(remotekeys.cecd_keyboard(devices), ("cecd DP-1", (0x1E, 0, 0, 0)))
            devices.write_text(DEVICES.replace("001e", "0003"))
            self.assertEqual(remotekeys.cecd_keyboard(devices), (remotekeys.FALLBACK_NAME, (0x1E, 0, 0, 0)))
            self.assertEqual(remotekeys.cecd_keyboard(Path(folder) / "missing"), (remotekeys.FALLBACK_NAME, (0x1E, 0, 0, 0)))

    def test_a_button_mapped_to_key_0_presses_no_key(self):
        reply = appmenu.Message(appmenu.METHOD_RETURN, 0, 1, {}, mappings({b"\x00": 0, b"\x01": 103}), "<")
        self.assertEqual(cecwatch.mappings(reply), {b"\x00": 0, b"\x01": 103})
        self.assertEqual(cecwatch.mapped_buttons(reply), {b"\x01"})


class FakeCecd(threading.Thread):
    """Owns cecd's and SteamOS Manager's names on a test bus, maps keys as cecd does with the fragment in place or not,
    and sends the signals a test asks for."""

    def __init__(self, address, home, mapped=MAPPED, keyboard=True, takes_fragment=True):
        super().__init__(daemon=True)
        self.connection = appmenu.Connection(address)
        self.connection.bus("Hello")
        for name in (cecwatch.SERVICE, MANAGER):
            self.connection.bus("RequestName", "su", bytes(appmenu.Writer().string(name).uint32(appmenu.DO_NOT_QUEUE).data))
        self.home, self.mapped, self.keyboard, self.takes_fragment = home, mapped, keyboard, takes_fragment
        self.calls, self.outbox, self.stopping = [], queue.Queue(), threading.Event()

    @property
    def reloads(self):
        return sum(1 for member in self.calls if member == "Reload")

    def stop(self):
        self.stopping.set()
        self.join(10)
        self.connection.close()

    def current(self):
        if self.takes_fragment and (self.home / remotekeys.FRAGMENT).exists():
            return {pressed: 0 for pressed in self.mapped}
        return self.mapped

    def send(self, path, interface, member, signature, body):
        self.outbox.put((path, interface, member, signature, body))

    def receive(self, data, sent):
        self.send(DEVICE_PATH, cecwatch.DEVICE, "ReceivedMessage", "yytay", received(0, 4, sent, data))

    def changed(self):
        body = appmenu.Writer().string(cecwatch.CONFIG).uint32(0)
        body.pad(8)
        body.uint32(0)
        self.send(cecwatch.DAEMON_PATH, cecwatch.PROPERTIES, "PropertiesChanged", "sa{sv}as", bytes(body.data))

    def run(self):
        while not self.stopping.is_set():
            while not self.outbox.empty():
                path, interface, member, signature, body = self.outbox.get()
                self.connection.send(appmenu.SIGNAL, {appmenu.PATH: path, appmenu.INTERFACE: interface, appmenu.MEMBER: member,
                                                      appmenu.SIGNATURE: signature}, body)
            if self.connection.pending or select.select([self.connection.socket], [], [], 0.01)[0]:
                for message in self.connection.messages():
                    self.answer(message)

    def answer(self, call):
        if call.kind != appmenu.METHOD_CALL:
            return
        member = call.fields.get(appmenu.MEMBER)
        self.calls.append(member)
        fields = {appmenu.REPLY_SERIAL: call.serial, appmenu.DESTINATION: call.fields[appmenu.SENDER]}
        if member in ("Reload", "Wake", "MakeActive"):
            self.connection.send(appmenu.METHOD_RETURN, fields)
            if member == "Reload":
                self.changed()
            return
        if member == "Get" and strings(call.body, 2) == [cecwatch.CONFIG, "Mappings"]:
            self.connection.send(appmenu.METHOD_RETURN, {**fields, appmenu.SIGNATURE: "v"}, mappings(self.current()))
            return
        if member == "Get" and strings(call.body, 2) == [cecwatch.CONFIG, "Uinput"]:
            self.connection.send(appmenu.METHOD_RETURN, {**fields, appmenu.SIGNATURE: "v"}, b"\x01b\x00\x00" + struct.pack("<I", self.keyboard))
            return
        self.connection.send(appmenu.ERROR, {**fields, appmenu.ERROR_NAME: "org.freedesktop.DBus.Error.UnknownMethod"})


@unittest.skipUnless(shutil.which("dbus-daemon"), "needs dbus-daemon")
class ServiceTests(unittest.TestCase):
    def setUp(self):
        FakeKeyboard.made = []
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.address = str(self.folder / "bus")
        self.daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--nopidfile", f"--address=unix:path={self.address}"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop_daemon)
        self.assertTrue(wait_for(lambda: Path(self.address).exists()))
        self.home = self.folder / "config"
        self.devices = self.folder / "devices"
        self.devices.write_text(DEVICES)
        self.environ = {"DBUS_SESSION_BUS_ADDRESS": f"unix:path={self.address}", "HOME": str(self.folder),
                        "XDG_CONFIG_HOME": str(self.home), "XDG_RUNTIME_DIR": str(self.folder / "run")}
        self.link = self.home / remotekeys.FRAGMENT

    def stop_daemon(self):
        self.daemon.terminate()
        self.daemon.wait(timeout=10)

    def cecd(self, **options):
        fake = FakeCecd(self.address, self.home, **options)
        fake.start()
        self.addCleanup(fake.stop)
        return fake

    def serve(self, make_keyboard=FakeKeyboard, expect_ready=True):
        stopping, ready, lines, result = threading.Event(), threading.Event(), [], []
        thread = threading.Thread(target=lambda: result.append(remotekeys.serve(
            stopping.is_set, self.environ, lines.append, make_keyboard, self.devices, interval=0.02, ready=ready.set)))
        thread.start()
        self.addCleanup(thread.join, 10)
        self.addCleanup(stopping.set)
        if expect_ready:
            self.assertTrue(ready.wait(10), lines)

        def stop():
            stopping.set()
            thread.join(10)
            return result

        return lines, stop, thread

    def test_the_keys_are_typed_on_a_copy_of_cecds_keyboard_while_cecds_types_nothing(self):
        cecd = self.cecd()
        lines, stop, _ = self.serve()
        keyboard = FakeKeyboard.made[-1]
        self.assertEqual((keyboard.codes, keyboard.name, keyboard.ids), ([28, 103, 108, 207], "cecd DP-1", (0x1E, 0, 0, 0)))
        self.assertTrue(self.link.is_symlink())
        self.assertEqual(cecd.reloads, 1)
        cecd.receive(b"\x44\x01", time.monotonic_ns())
        self.assertTrue(wait_for(lambda: keyboard.events == [(103, 1), (103, 0)]), keyboard.events)
        self.assertTrue(wait_for(lambda: any("let go: the TV's release had not arrived 550 ms" in line for line in lines)), lines)
        self.assertTrue(any(line.startswith("TV pressed up (44 01), ") and line.endswith(": key 103 down") for line in lines), lines)
        cecd.receive(b"\x44\x00", time.monotonic_ns() - 2_000 * MS)
        self.assertTrue(wait_for(lambda: keyboard.events[2:] == [(28, 1), (28, 0)]), keyboard.events)
        cecd.receive(b"\x45", time.monotonic_ns())
        cecd.receive(b"\x8f", time.monotonic_ns())
        cecd.receive(b"\x80\x10\x00\x20\x00", time.monotonic_ns())
        self.assertTrue(wait_for(lambda: any(line.startswith("TV sent Routing Change (80 10 00 20 00)") for line in lines)), lines)
        self.assertEqual(stop(), [0])
        self.assertTrue(keyboard.closed)
        self.assertFalse(self.link.is_symlink())
        self.assertFalse((self.folder / "run" / remotekeys.RUNTIME_FILE).exists())
        self.assertEqual(cecd.reloads, 2)
        self.assertTrue(any("TV let go (45)" in line and line.endswith(": no key held") for line in lines), lines)
        self.assertFalse(any("(8f)" in line for line in lines), lines)

    def test_makeactive_and_wake_are_logged(self):
        self.cecd()
        lines, stop, _ = self.serve()
        caller = appmenu.Connection(self.address)
        self.addCleanup(caller.close)
        caller.bus("Hello")
        caller.call(MANAGER, "/com/steampowered/SteamOSManager1", "com.steampowered.SteamOSManager1.HdmiCec2", "MakeActive")
        caller.call(cecwatch.SERVICE, cecwatch.DAEMON_PATH, remotekeys.DAEMON, "Wake")
        self.assertTrue(wait_for(lambda: any(line.startswith("MakeActive: ") for line in lines)
                                 and any(line.startswith("Wake: cecd was asked to wake the TV") for line in lines)), lines)
        stop()

    def test_steams_setting_turns_the_keys_off_and_on(self):
        cecd = self.cecd(keyboard=False)
        lines, stop, _ = self.serve()
        keyboard = FakeKeyboard.made[-1]
        self.assertIn("neither does this one", lines[-1])
        cecd.receive(b"\x44\x01", time.monotonic_ns())
        self.assertTrue(wait_for(lambda: any("SteamOS's setting leaves" in line for line in lines)), lines)
        cecd.keyboard = True
        cecd.changed()
        self.assertTrue(wait_for(lambda: "SteamOS's setting turned the remote's keys on" in lines), lines)
        cecd.receive(b"\x44\x01", time.monotonic_ns())
        self.assertTrue(wait_for(lambda: keyboard.events[:1] == [(103, 1)]), keyboard.events)
        stop()

    def test_a_cecd_that_keeps_its_keys_is_left_with_them(self):
        cecd = self.cecd(takes_fragment=False)
        lines, stop, thread = self.serve(expect_ready=False)
        thread.join(10)
        self.assertEqual(stop(), [0])
        self.assertIn("cecd still types the remote's keys itself, so they stay cecd's", lines)
        self.assertFalse(self.link.is_symlink())
        self.assertEqual(cecd.reloads, 2)
        self.assertTrue(FakeKeyboard.made[-1].closed)

    def test_a_fragment_left_from_before_is_taken_away_first(self):
        remotekeys.silence(self.home, self.folder / "run")
        cecd = self.cecd()
        cecd.mapped = {b"\x01": 103}
        _, stop, _ = self.serve()
        self.assertEqual(cecd.reloads, 2)
        self.assertEqual(FakeKeyboard.made[-1].codes, [103])
        stop()

    def test_without_uinput_the_keys_stay_cecds(self):
        cecd = self.cecd()

        def refuse(codes, name, ids):
            raise PermissionError(13, "Permission denied", "/dev/uinput")

        lines, stop, thread = self.serve(refuse, expect_ready=False)
        thread.join(10)
        self.assertEqual(stop(), [0])
        self.assertTrue(any(line.startswith("cannot make a keyboard through /dev/uinput") for line in lines), lines)
        self.assertFalse(self.link.exists())
        self.assertEqual(cecd.reloads, 0)

    def test_restoring_gives_cecd_its_keys_back_only_where_the_fragment_is_linked(self):
        cecd = self.cecd()
        lines = []
        self.assertEqual(remotekeys.restore(self.environ, lines.append), 0)
        self.assertEqual((cecd.reloads, lines), (0, []))
        remotekeys.silence(self.home, self.folder / "run")
        self.assertEqual(remotekeys.restore(self.environ, lines.append), 0)
        self.assertFalse(self.link.is_symlink())
        self.assertTrue(wait_for(lambda: cecd.reloads == 1))
        self.assertEqual(lines, ["cecd types the TV remote's keys again"])

    def test_without_a_runtime_folder_nothing_is_taken_over(self):
        environ = {key: value for key, value in self.environ.items() if key != "XDG_RUNTIME_DIR"}
        lines = []
        self.assertEqual(remotekeys.serve(lambda: True, environ, lines.append, FakeKeyboard, self.devices), 0)
        self.assertEqual(lines, ["there is no session bus or runtime folder, so the remote's keys stay cecd's"])


class UnitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.paths = _fakes.make_paths(Path(self.tmp.name) / "home")
        program = self.paths.program / "share" / "systemd"
        program.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(__file__).resolve().parents[1] / "src" / "share" / "systemd" / f"{remotekeys.UNIT}.service",
                        program / f"{remotekeys.UNIT}.service")
        self.calls, self.cecd_running = [], False
        patches = [mock.patch("nonsteamapps.remotekeys._available", return_value=True),
                   mock.patch("nonsteamapps.remotekeys._systemctl", side_effect=self.systemctl)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def systemctl(self, *args):
        self.calls.append(list(args))
        if args[0] == "is-active":
            active = self.cecd_running if remotekeys.CECD_UNIT in args else (Path(self.tmp.name) / "active").exists()
            return subprocess.CompletedProcess(args, 0 if active else 3, "active\n" if active else "inactive\n", "")
        return subprocess.CompletedProcess(args, 0, "", "")

    def test_the_service_starts_with_cecd_and_afresh_with_each_install(self):
        unit = self.paths.systemd / f"{remotekeys.UNIT}.service"
        self.assertTrue(remotekeys.install(self.paths))
        self.assertIn(f'ExecStart="{self.paths.launcher}" remote-keys\n', unit.read_text())
        self.assertIn(f'ExecStopPost="{self.paths.launcher}" remote-keys --restore\n', unit.read_text())
        self.assertIn("WantedBy=cecd.service\n", unit.read_text())
        self.assertIn("SyslogIdentifier=nonsteamapps-remote\n", unit.read_text())
        self.assertEqual(self.calls, [["daemon-reload"], ["enable", "nonsteamapps-remote.service"], ["is-active", "--quiet", "cecd.service"]])
        self.cecd_running = True
        self.calls.clear()
        self.assertFalse(remotekeys.install(self.paths))
        self.assertEqual(self.calls[-1], ["restart", "nonsteamapps-remote.service"])
        self.assertEqual(remotekeys.status(self.paths), "cecd's keyboard (nonsteamapps-remote.service inactive)")
        (Path(self.tmp.name) / "active").touch()
        self.assertTrue(remotekeys.running(self.paths))
        self.assertIn("NonSteamApps' keyboard", remotekeys.status(self.paths))
        self.calls.clear()
        self.assertTrue(remotekeys.remove(self.paths, {}))
        self.assertEqual(self.calls, [["disable", "--now", "nonsteamapps-remote.service"], ["daemon-reload"]])
        self.assertFalse(unit.exists())
        self.assertFalse(remotekeys.remove(self.paths, {}))
        self.assertEqual(remotekeys.status(self.paths), "cecd's keyboard")

    def test_without_systemd_nothing_is_installed(self):
        with mock.patch("nonsteamapps.remotekeys._available", return_value=False):
            self.assertIsNone(remotekeys.install(self.paths))
        self.assertFalse((self.paths.systemd / f"{remotekeys.UNIT}.service").exists())

    def test_the_log_shows_cecd_and_the_service_together(self):
        self.assertEqual(remotekeys.log_command("1h", False),
                         ["journalctl", "--user", "--no-pager", "--output=short-precise", "--unit=cecd.service",
                          "--unit=nonsteamapps-remote.service", "--since=-1h"])
        self.assertEqual(remotekeys.log_command("21:30", True)[-2:], ["--since=21:30", "--follow"])
        for value, wanted in (("1h", "-1h"), ("10min", "-10min"), ("2 days", "-2 days"), ("today", "today"), ("-5min", "-5min"),
                              ("2026-11-30 21:30", "2026-11-30 21:30")):
            self.assertEqual(remotekeys.since(value), wanted)


if __name__ == "__main__":
    unittest.main()
