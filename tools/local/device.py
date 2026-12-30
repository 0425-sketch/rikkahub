"""Smoke and recovery checks on a disposable copy of a dedicated Windows AVD."""

import argparse
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from xml.etree import ElementTree as ET

from apk import PACKAGE, require, verify_signed
from continuity import History, assert_identity, update_time
from picker import LABEL, controlled_picker
from qa_fixture import APP_PORT, MOCK_PORT, NAME, App, model_server, recovery_copy, seed, verify_backup
from results import digest
from verify import BT, SDK, SETUP, WIN, check_environment, head

AVD = "RH_Release_API30"
PORT = 5584
SERVER = 5098
SERIAL = f"emulator-{PORT}"
ROUTE = PACKAGE + "/me.rerere.rikkahub.RouteActivity"
BASE_APK = re.compile(
    r"package:/data/app/(?:~~[A-Za-z0-9_+=-]+/)?" + re.escape(PACKAGE) + r"-[A-Za-z0-9_+=-]+/base\.apk"
)
ADB = SDK / "platform-tools/adb.exe"
EMULATOR = SDK / "emulator/emulator.exe"


def check_free(*ports):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", ports[0]))
        if len(ports) > 1:
            check_free(*ports[1:])


class Device:
    def __init__(self, home, out, qa_picker=False, reuse=None):
        self.out = out
        self.home = home
        self.env = os.environ.copy()
        for key in list(self.env):
            if key.startswith(("ADB_", "GH_", "GITHUB_", "CHATGPT_")) or key.lower() in (
                "http_proxy", "https_proxy", "all_proxy", "android_serial", "android_adb_server_port",
            ):
                self.env.pop(key, None)
        self.env.update(ANDROID_USER_HOME=str(home), ANDROID_EMULATOR_HOME=str(home),
                        ANDROID_AVD_HOME=str(home/"avd"), ANDROID_ADB_SERVER_PORT=str(SERVER),
                        ANDROID_HOME=str(SDK), ANDROID_SDK_ROOT=str(SDK), ADB_MDNS_AUTO_CONNECT="0")
        self.steps = []
        self.identified = False
        self.qa_picker = qa_picker
        self.reuse = reuse

    def record(self, step, **info):
        self.steps.append({"step": step, "utc": datetime.now(timezone.utc).isoformat(), **info})
        (self.out/"steps.json").write_text(json.dumps(self.steps, indent=2), encoding="utf-8")
        print(step, json.dumps(info, ensure_ascii=False), flush=True)

    def run(self, args, timeout=90, check=True):
        res = subprocess.run(args, env=self.env, timeout=timeout, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
        if check and res.returncode != 0:
            raise RuntimeError(f"QA command failed ({args[0].name}, {res.returncode}): "
                               + (res.stderr or res.stdout).decode(errors="replace")[-400:])
        return res

    def server(self, *args, **kw):
        return self.run([ADB, "-P", str(SERVER), *args], **kw)

    def adb(self, *args, **kw):
        require(self.identified, "Unidentified emulator")
        return self.server("-s", SERIAL, *args, **kw).stdout

    def sh(self, *args, **kw):
        return self.adb("shell", *args, **kw).decode("utf-8", "replace").strip()

    def identify(self):
        serial = ["-s", SERIAL]
        name = self.server(*serial, "emu", "avd", "name", timeout=8).stdout.decode().splitlines()
        require(name and name[0].strip() == AVD, "Wrong emulator name")
        require(self.server(*serial, "shell", "getprop", "ro.kernel.qemu").stdout.strip() == b"1", "Wrong device type")
        self.identified = True

    @contextmanager
    def start(self):
        check_free(SERVER, PORT, PORT+1)
        check = self.run([EMULATOR, "-accel-check"], timeout=30)
        acceleration = (check.stdout + check.stderr).decode(errors="replace")
        require("WHPX" in acceleration or "Windows Hypervisor Platform" in acceleration, "WHPX not reported")
        self.record("WHPX available")
        self.server("--one-device", SERIAL, "start-server")
        emulator = None
        try:
            launch = [EMULATOR, "-avd", AVD, "-port", str(PORT), "-no-window", "-no-audio", "-no-snapshot",
                      "-read-only", "-no-boot-anim", "-gpu", "swiftshader", "-accel", "on", "-memory", "2560",
                      "-cores", "4", "-no-metrics", "-camera-front", "none", "-camera-back", "none"]
            with (self.out/"emulator.log").open("xb") as log:
                emulator = subprocess.Popen(launch, env=self.env, stdin=subprocess.DEVNULL, stdout=log,
                                            stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
            deadline = time.monotonic() + 210
            while time.monotonic() < deadline:
                require(emulator.poll() is None, "Emulator terminated before boot. Inspect emulator.log")
                state = self.server("-s", SERIAL, "get-state", check=False, timeout=12)
                if state.stdout.strip() == b"device":
                    self.identify()
                    if self.sh("getprop", "sys.boot_completed", check=False) == "1":
                        break
                time.sleep(2)
            else:
                raise RuntimeError("Emulator did not boot")
            require(self.sh("getprop", "ro.build.version.sdk") == "30", "Wrong API level")
            abi = self.sh("getprop", "ro.product.cpu.abilist")
            require("arm64-v8a" in abi.split(","), "No ARM64 support")
            require(self.sh("am", "get-current-user") == "0", "Unexpected Android user")
            require(not self.sh("pm", "list", "packages", "-3"), "Not an empty, isolated image")
            self.record("fresh AVD", avd=AVD, serial=SERIAL, api=30, abi=abi,
                        bridge=self.sh("getprop", "ro.dalvik.vm.native.bridge"))
            self.sh("input", "keyevent", "KEYCODE_WAKEUP")
            self.sh("wm", "dismiss-keyguard")
            for scale in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
                self.sh("settings", "put", "global", scale, "0")
            yield
        finally:
            try:
                if emulator and emulator.poll() is None:
                    if self.identified:
                        self.identify()
                        self.adb("emu", "kill", check=False, timeout=12)
                    try:
                        emulator.wait(timeout=25)
                    except subprocess.TimeoutExpired:
                        emulator.terminate()
                        emulator.wait(timeout=25)
            finally:
                self.server("kill-server", check=False, timeout=12)
                self.record("stopped QA server", emulator_exit=emulator.poll() if emulator else None)

    def package(self, apk):
        data = self.sh("dumpsys", "package", PACKAGE)
        fields = {}
        for label in ("userId", "firstInstallTime", "dataDir", "versionName", "versionCode", "primaryCpuAbi"):
            match = re.search(rf"^\s*{label}=([^\r\n]+)", data, re.M)
            require(match, "Missing package field " + label)
            fields[label] = match[1].strip().split(" ")[0] if label == "versionCode" else match[1].strip()
        require(fields["versionName"] == apk["version_name"] and int(fields["versionCode"]) == apk["version_code"]
                and fields["primaryCpuAbi"] == "arm64-v8a", "Installed identity mismatch")
        require(all(PACKAGE + suffix in data for suffix in [".fileprovider", ".documents"]), "Providers missing")
        require(fields["dataDir"] == "/data/user/0/" + PACKAGE, "Unexpected data directory")
        remote = self.sh("pm", "path", PACKAGE)
        require(BASE_APK.fullmatch(remote), "Unexpected installed APK path")
        require(self.sh("sha256sum", remote[8:]).split()[0] == apk["sha256"], "Installed bytes differ")
        return fields

    def launch(self):
        self.sh("am", "force-stop", PACKAGE)
        result = self.sh("am", "start", "-W", "-n", ROUTE)
        require("Status: ok" in result, "Launch failed")
        self.wait("Messages")
        time.sleep(1)
        require(self.sh("pidof", PACKAGE), "App not running")
        focus = self.sh("dumpsys", "activity", "activities")
        require(any(PACKAGE in l and "mResumedActivity" in l for l in focus.splitlines()), "App not resumed")
        self.record("cold launch", version=self.sh("getprop", "ro.build.version.release"))

    def nodes(self):
        for _ in range(4):
            data = self.adb("exec-out", "uiautomator", "dump", "/dev/tty", check=False, timeout=30)
            start, end = data.find(b"<hierarchy"), data.rfind(b"</hierarchy>")
            if start >= 0 and end > start:
                nodes = [node.attrib for node in ET.fromstring(data[start:end + len(b"</hierarchy>")]).iter("node")]
                if nodes:
                    return nodes
            time.sleep(.6)
        raise RuntimeError("No accessible QA foreground hierarchy")

    @staticmethod
    def find(nodes, *labels):
        for node in reversed(nodes):
            values = [node.get("resource-id", ""), node.get("class", "")]
            values.extend((node.get("text", "") + "\n" + node.get("content-desc", "")).splitlines())
            if any(label.casefold() == v.strip().casefold() for label in labels for v in values):
                return node
        return None

    def wait(self, *labels, retries=7):
        for _ in range(retries):
            found = self.find(self.nodes(), *labels)
            if found:
                return found
            time.sleep(.6)
        raise RuntimeError("Missing QA element " + " / ".join(labels))

    def touch(self, node, long=False):
        x, y, r, b = map(int, re.findall(r"-?\d+", node["bounds"]))
        cx, cy = str((x+r)//2), str((y+b)//2)
        if long:
            self.sh("input", "swipe", cx, cy, cx, cy, "850")
        else:
            self.sh("input", "tap", cx, cy)
        time.sleep(.65)

    def tap(self, *labels):
        self.touch(self.wait(*labels))

    def scroll(self, label, long=False):
        for _ in range(10):
            found = self.find(self.nodes(), label)
            if found:
                _, top, _, bottom = map(int, re.findall(r"-?\d+", found["bounds"]))
                if 0 < top < 1700 and bottom > top:
                    self.touch(found, long)
                    return
            self.sh("input", "swipe", "510", "1480", "510", "650", "400")
            time.sleep(.6)
        raise RuntimeError("Missing QA row " + label)

    def settings(self):
        self.tap("Messages")
        nodes = self.nodes()
        button = self.find(nodes, "Settings")
        if button:
            self.touch(button)
        else:
            stats = self.find(nodes, "统计数据")
            require(stats, "Settings row unavailable")
            _, top, _, bottom = map(int, re.findall(r"\d+", stats["bounds"]))
            density = int(re.findall(r"(?:Physical|Override) density: (\d+)", self.sh("wm", "density"))[-1])
            self.sh("input", "tap", str(round(264*density/160)), str((top+bottom)//2))
        self.wait("Preferences", "General Settings", "Providers", "Data Backup", "Appearance")

    def diagnostics(self):
        try:
            info = [{k: a.get(k) for k in ["text", "content-desc", "resource-id", "class", "bounds", "package"]}
                    for a in self.nodes() if a.get("text") or a.get("content-desc") or a.get("clickable") == "true"]
            (self.out/"foreground.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        try:
            (self.out/"foreground.png").write_bytes(self.adb("exec-out", "screencap", "-p"))
        except Exception:
            pass

    def put_seed(self, filename, data):
        require(re.fullmatch(r"rhqa-[a-z]+\.zip", filename), "Unexpected seed name")
        path = self.out / filename
        path.write_bytes(data)
        remote = "/sdcard/Download/" + filename
        require(self.server("-s", SERIAL, "shell", "test", "-e", remote, check=False).returncode == 1,
                "QA seed already exists")
        self.adb("push", str(path), remote)
        require(self.sh("sha256sum", remote).split()[0] == digest(path), "QA seed changed")
        self.sh("am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file://" + remote)
        self.record("synthetic backup staged", file=filename, sha256=digest(path))

    def import_backup(self, filename, safe=False, invalid=False):
        if not safe:
            self.settings()
            self.record("opened settings")
            self.scroll("Data Backup")
        require(re.fullmatch(r"[\w.-]+\.zip", filename), "Unexpected QA document name")
        raw = self.adb("exec-out", "cat", "/sdcard/Download/" + filename) if self.qa_picker else None
        with (controlled_picker(self, filename, raw) if self.qa_picker else nullcontext()):
            self.choose_backup(filename, invalid)
        self.launch()
        self.record("rejected invalid archive" if invalid else "restored via document picker",
                    filename=filename, safe_mode=safe, fixture=self.qa_picker)

    def choose_backup(self, filename, invalid):
        self.scroll("Import from File")
        self.tap("Confirm")
        if self.qa_picker:
            self.tap(LABEL)
        else:
            self.record("opened system picker")
            self.stock_document(filename)
        self.record("returned from file picker", filename=filename)
        if invalid:
            reason = "Backup settings could not be decoded"
            pid = self.sh("pidof", PACKAGE)
            require(pid.isdigit(), "Unknown PID for negative test")
            for _ in range(4):
                nodes = self.nodes()
                require(not self.find(nodes, "Restart App"), "Bad archive accepted")
                if any(reason in n.get("text", "") for n in nodes):
                    self.record("invalid settings rejected in UI")
                    return
                # Only match the fixed diagnostic from the isolated process.
                if reason in self.sh("logcat", "-d", "--pid=" + pid, "-s", "System.err:W"):
                    self.record("invalid settings rejected by decoder")
                    return
            raise RuntimeError("No evidence the decoder rejected malformed settings")
        self.tap("Restart App")
        time.sleep(1)

    def stock_document(self, filename):
        nodes = self.nodes()
        item = self.find(nodes, filename)
        if not item:
            menu = self.find(nodes, "Show roots", "Show navigation drawer", "Open navigation drawer",
                             "Show locations", "Navigate up")
            if menu:
                self.touch(menu)
            self.tap("Downloads")
            item = self.wait(filename)
        # On first use, Android may insert the provider row above Recent files.
        # Re-read the document coordinates after that layout settles.
        for _ in range(3):
            updated = self.wait(filename)
            require(updated["package"] in ("com.google.android.documentsui", "com.android.documentsui"),
                    "Not the Android file picker")
            if updated["bounds"] != item["bounds"]:
                item = updated
                continue
            self.touch(updated)
            if not self.find(self.nodes(), filename):
                break
        else:
            raise RuntimeError("Android did not return the selected document")

    def export_backup(self, previous=None, name=NAME, media=False):
        self.settings()
        self.scroll("Data Backup")
        self.scroll("The ZIP may contain API keys. Store it somewhere private.")
        self.tap("Save")
        for _ in range(35):
            names = self.sh("ls", "/sdcard/Download").splitlines()
            zips = [n for n in names if n != previous and re.fullmatch(r"rikkahub_backup_[\w.-]+\.zip", n)]
            if zips:
                require(len(zips) == 1, "Ambiguous exported backup")
                data = self.adb("exec-out", "cat", "/sdcard/Download/" + zips[0])
                if b"PK\x05\x06" in data[-30:]:
                    self.record("checked backup", media=media, **verify_backup(data, name, media))
                    return zips[0]
            time.sleep(1)
        raise RuntimeError("No complete local export")

    def statistics(self, version_code):
        self.tap("Messages")
        self.tap("统计数据")
        self.wait("Statistics")
        legacy = version_code == 210
        # Release 1 shows coverage-adjusted cache hits. Upstream 3.5.0 divides by all inputs.
        wanted = ({"437", "At least 60 (partly unreported)", "At least 90 (partly unreported)", "25.0%"}
                  if legacy else {"437", "60", "90", "20.6%"})
        observed = set()
        coverage = False
        for i in range(7):
            nodes = self.nodes()
            observed.update(v for v in wanted if self.find(nodes, v))
            coverage |= any("only the 3 of 4 requests" in n.get("text", "") for n in nodes)
            if observed == wanted and (not legacy or coverage):
                self.record("usage UI totals", labels=sorted(observed), denominator=360 if legacy else 437, requests=4)
                return
            self.sh("input", "swipe", "510", "1400", "510", "820", "410")
            time.sleep(.5)
        raise RuntimeError(f"Unexpected usage labels. Missing {sorted(wanted-observed)}, coverage={coverage}")

    def enhance(self, server, media):
        before = len(server.events)
        if media:
            self.sh("am", "force-stop", PACKAGE)
            self.sh("am", "start", "-W", "-a", "me.rerere.rikkahub.action.MEDIA_CREATION", "-n", ROUTE)
            prompt = "draw a synthetic picture"
        else:
            self.launch()
            self.tap("Messages")
            self.tap("Chat prompt enhancement")
            prompt = "rewrite synthetic text"
        self.touch(self.wait("android.widget.EditText"))
        self.sh("input", "text", prompt.replace(" ", "%s"))
        self.sh("input", "keyevent", "KEYCODE_BACK")
        self.tap("Enhance prompt" if media else "Enhance")
        self.wait("Synthetic enhanced prompt")
        require(any(e.get("enhancement") == prompt for e in server.events[before:]), "Missing local model request")
        self.record("prompt enhanced by local fixture", mode="media" if media else "chat")

    def media_result(self, server, previous, name):
        before = len(server.events)
        self.tap("Generate")
        for _ in range(30):
            if any(e.get("fixture_image") for e in server.events[before:]):
                time.sleep(4)
                self.record("local media endpoint received enhanced prompt")
                self.launch()
                self.export_backup(previous, name, media=True)
                self.record("media saved to backup matches fixture PNG")
                return
            time.sleep(1)
        raise RuntimeError("No synthetic image request observed")

    def rescue(self, backup):
        data = self.adb("exec-out", "cat", "/sdcard/Download/" + backup)
        name = "Local-Restored"
        filename = "rhqa-safe.zip"
        self.put_seed(filename, recovery_copy(data, name))
        self.launch()
        self.settings()
        for _ in range(10):
            if self.find(self.nodes(), "Share this app with friends"):
                break
            self.sh("input", "swipe", "510", "1430", "510", "630", "480")
            time.sleep(.6)
        self.tap("About this app")
        self.scroll("Version", long=True)
        self.wait("Debug Mode")
        self.identify()
        self.record("requested built-in crash on disposable emulator")
        self.scroll("崩溃")
        time.sleep(2)
        self.sh("am", "force-stop", PACKAGE)
        self.sh("am", "start", "-W", "-n", ROUTE)
        self.wait("Safe Mode")
        self.record("entered Safe Mode")
        self.import_backup(filename, safe=True)
        self.tap("Messages")
        self.wait(name)
        self.record("Safe Mode restored new nickname")

    def reinstall(self, apk, info, identity, app, backup, restored, nickname):
        # Control case only. Never interpret adb -r as evidence of the app's own update flow.
        app.ready()
        archive = self.adb("exec-out", "cat", "/sdcard/Download/" + backup)
        verify_backup(archive)
        history = History(app, archive)
        before = history.capture()
        self.record("fork, branch selection, search and assistant lists", **before)
        self.launch()
        app.ready()
        require(history.capture() == before, "History changed during control cold start")
        self.identify()
        require(self.package(info) == identity and digest(apk) == info["sha256"], "Wrong reinstall target")
        start = update_time(self, PACKAGE)
        self.sh("am", "force-stop", PACKAGE)
        result = self.adb("install", "--no-streaming", "-r", str(apk), timeout=180)
        require(b"Success" in result, "Control reinstall failed")
        after = self.package(info)
        assert_identity(identity, after, same_version=True)
        end = update_time(self, PACKAGE)
        require(start != end, "Android did not record a new update time")
        self.record("same-version control reinstall", before=start, after=end, identity=after, upgrade=False)
        self.launch()
        app.ready()
        require(app.snapshot(self.out, "reinstalled") == restored, "Original chat changed after reinstall")
        require(history.capture() == before, "Fork, selection, search or assistant changed after reinstall")
        self.tap("Messages")
        self.wait(nickname)
        self.record("same-version reinstall retained synthetic state", **before)

    def exercise(self, apk, info, identity, checks):
        self.put_seed("rhqa-seed.zip", seed())
        with model_server() as server:
            self.adb("reverse", "--no-rebind", f"tcp:{MOCK_PORT}", f"tcp:{server.server_port}")
            port = int(self.adb("forward", "tcp:0", f"tcp:{APP_PORT}"))
            app = App(port)
            try:
                self.import_backup("rhqa-seed.zip")
                app.ready()
                self.tap("Messages")
                self.wait(NAME)
                self.record("restored nickname and local server")
                results = []
                for i in range(4):
                    results.append(app.message(i))
                    self.record("checked message", number=i+1, **results[-1])
                require(any(v["partial"] for v in results), "No partial reply observed")
                require(any(e["image"] for e in server.events), "No image received")
                snapshot = app.snapshot(self.out, "original")
                self.record("streaming, image and token usage", requests=list(server.events), messages=results,
                            **snapshot)
                self.launch()
                app.ready()
                require(app.snapshot(self.out, "cold") == snapshot, "Messages or usage changed after cold start")
                require(self.package(info) == identity, "Installed package changed")
                self.record("cold start preserved synthetic data")
                backup = self.export_backup()
                self.launch()
                self.import_backup(backup)
                app.ready()
                restored = app.snapshot(self.out, "restored")
                self.record("read back restored data", **restored)
                require(restored["canonical_chat_sha256"] == snapshot["canonical_chat_sha256"]
                        and restored["image_sha256"] == snapshot["image_sha256"],
                        "Messages, attachment or usage changed after restore")
                require(self.package(info) == identity, "Installed package changed")
                self.record("backup round trip preserved synthetic data")
                if "stats" in checks:
                    self.statistics(info["version_code"])
                if "reject" in checks:
                    self.put_seed("rhqa-invalid.zip", seed(invalid=True))
                    self.launch()
                    self.import_backup("rhqa-invalid.zip", invalid=True)
                    app.ready()
                    require(app.snapshot(self.out, "rejected") == restored, "Bad backup changed data")
                    self.tap("Messages")
                    self.wait(NAME)
                    self.record("rejection preserved chat, attachment, usage and nickname")
                if "safe" in checks:
                    self.rescue(backup)
                    app.ready()
                    require(app.snapshot(self.out, "safe") == restored, "Safe Mode changed recovered data")
                    self.record("Safe Mode restored chat, image and usage")
                if "enhance" in checks:
                    self.enhance(server, media=False)
                    self.enhance(server, media=True)
                    self.media_result(server, backup, "Local-Restored" if "safe" in checks else NAME)
                if "replace" in checks:
                    self.reinstall(apk, info, identity, app, backup, restored, "Local-Restored" if "safe" in checks else NAME)
                require(self.package(info) == identity, "Installed identity changed during QA")
            finally:
                self.adb("forward", "--remove", f"tcp:{port}", check=False)
                self.adb("reverse", "--remove", f"tcp:{MOCK_PORT}", check=False)


def checked_home(directory):
    require(WIN, "Use the dedicated Windows AVD")
    home = directory.resolve(strict=True)
    require(home.is_relative_to(SETUP.resolve()) and home.name == "android-control", "Expected private QA directory")
    avd = home/"avd"/(AVD + ".avd")
    conf = (home/"avd"/(AVD + ".ini")).read_text(encoding="utf-8").splitlines()
    require(avd.resolve() == avd and f"path={avd}" in conf and "target=android-30" in conf, "Unexpected AVD location")
    return home


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=["smoke", "recovery"])
    parser.add_argument("--home", type=Path, required=True, help="Private QA control directory under RikkaHubSetup")
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--code", type=int, required=True)
    parser.add_argument("--qa-picker", action="store_true", help="Build the separate disposable ZIP helper for this emulator only")
    parser.add_argument("--picker-apk", type=Path, help="Reuse an already verified local QA picker")
    parser.add_argument("--picker-sha256", help="SHA-256 of the previous local fixture APK")
    parser.add_argument("--checks", nargs="+", choices=["stats", "reject", "enhance", "safe", "replace"], default=[],
                        help="Disposable AVD only. 'safe' triggers a test crash. 'replace' reinstalls the same APK")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    head(root)
    check_environment(root)
    home = checked_home(args.home)
    apk = args.apk.resolve(strict=True)
    require(apk.is_relative_to(home) and args.code >= 210, "Use a verified personal Release in the QA directory")
    info = verify_signed(root, apk, BT, args.sha256, args.code, args.version)
    out = home / "runs" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True, mode=0o700)
    print("QA directory", out, flush=True)
    require(not args.qa_picker or args.scenario == "recovery", "Use the optional picker only for recovery")
    require(not args.checks or args.scenario == "recovery", "Extra checks require recovery")
    require((not args.picker_apk and not args.picker_sha256) or
            (args.qa_picker and args.picker_apk and args.picker_sha256), "Incomplete QA picker arguments")
    reuse = (args.picker_apk, args.picker_sha256) if args.picker_apk else None
    device = Device(home, out, args.qa_picker, reuse)
    device.record("verified APK", **info)
    with device.start():
        try:
            require(digest(apk) == info["sha256"], "APK changed before installation")
            result = device.adb("install", "--no-streaming", str(apk), timeout=180)
            require(b"Success" in result, "Installation failed")
            device.record("package manager accepted installation")
            identity = device.package(info)
            device.record("installed", **identity)
            device.launch()
            device.launch()
            require(device.package(info) == identity, "Identity changed on relaunch")
            device.record("cold start retained UID, data path and first install time")
            if args.scenario == "recovery":
                device.exercise(apk, info, identity, args.checks)
        except Exception:
            device.diagnostics()
            raise
    device.record("complete", scenario=args.scenario, checks=args.checks)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("QA stopped:", exc, file=sys.stderr)
        sys.exit(1)
