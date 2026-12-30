"""Optional, network-free helper for the stock Android 11 picker issue in a disposable QA AVD."""

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import secrets
import subprocess
from zipfile import ZipFile

from apk import require, signature
from results import digest
from verify import BT, SDK

HELPER = "org.rikkahub.qa.document"
LABEL = "Open synthetic recovery ZIP"
SRC = Path(__file__).resolve().with_name("picker")
RESOLVE = ["cmd", "package", "resolve-activity", "--brief", "-a", "android.intent.action.OPEN_DOCUMENT",
           "-c", "android.intent.category.OPENABLE", "-t", "application/zip"]


def build(out):
    # This standalone helper has no permissions and never signs or modifies RikkaHub.
    root = out.resolve() / "qa-picker"
    root.mkdir()
    classes, dex = root/"classes", root/"dex"
    classes.mkdir()
    dex.mkdir()
    library = SDK/"platforms/android-37.0/android.jar"
    java = Path(os.environ["JAVA_HOME"])/"bin/java.exe"
    signer = BT/"lib/apksigner.jar"
    raw, aligned, helper = root/"raw.apk", root/"aligned.apk", root/"fixture.apk"

    def run(*args, env=None):
        with (root/"build.log").open("ab") as stream:
            subprocess.run(args, check=True, env=env, cwd=root, timeout=120, stdin=subprocess.DEVNULL,
                           stdout=stream, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)

    run(java.with_name("javac.exe"), "-source", "8", "-target", "8", "-encoding", "UTF-8",
        "-classpath", library, "-d", classes, SRC/"PickerActivity.java", SRC/"ZipProvider.java")
    run(java.with_name("jar.exe"), "cf", root/"classes.jar", "-C", classes, ".")
    run(java, "-cp", BT/"lib/d8.jar", "com.android.tools.r8.D8", "--min-api", "26", "--lib", library,
        "--output", dex, root/"classes.jar")
    run(BT/"aapt2.exe", "link", "--manifest", SRC/"AndroidManifest.xml", "-I", library, "-o", raw)
    with ZipFile(raw, "a") as z:
        z.write(dex/"classes.dex", "classes.dex")
    run(BT/"zipalign.exe", "4", raw, aligned)
    badging = subprocess.check_output([BT/"aapt2.exe", "dump", "badging", aligned], encoding="utf-8")
    require(badging.startswith(f"package: name='{HELPER}'") and not re.search(r"^uses-permission", badging, re.M),
            "Unexpected helper identity or permissions")
    ephemeral = root/"qa-picker-only.p12"
    require(not ephemeral.exists() and not ephemeral.is_symlink(), "Refuse to replace any key")
    env = dict(os.environ, RH_PICKER_PASS=secrets.token_hex(24))
    try:
        run(java.with_name("keytool.exe"), "-genkeypair", "-alias", "qa-picker-only", "-keyalg", "EC",
            "-groupname", "secp256r1", "-validity", "1", "-dname", "CN=Disposable Local Document Fixture",
            "-keystore", ephemeral, "-storetype", "PKCS12", "-storepass:env", "RH_PICKER_PASS", env=env)
        run(java, "-jar", signer, "sign", "--ks", ephemeral, "--ks-pass", "env:RH_PICKER_PASS", "--out", helper,
            aligned, env=env)
    finally:
        require(ephemeral.resolve().parent == root and not ephemeral.is_symlink(), "Unexpected temporary key location")
        ephemeral.unlink(missing_ok=True)
    run(java, "-jar", signer, "verify", "--verbose", helper)
    return helper


def verified_helper(home, path, sha256):
    path = path.resolve(strict=True)
    require(path.is_relative_to(home/"runs") and path.name == "fixture.apk" and path.parent.name == "qa-picker"
            and digest(path) == sha256, "Unexpected QA helper location or SHA-256")
    require(signature(path, BT).returncode == 0, "Invalid QA helper signature")
    badging = subprocess.check_output([BT/"aapt2.exe", "dump", "badging", path], encoding="utf-8")
    require(badging.startswith(f"package: name='{HELPER}'") and not re.search(r"^uses-permission", badging, re.M),
            "Unexpected helper identity or permissions")
    return path


@contextmanager
def controlled_picker(device, filename, data):
    require(device.identified and data[:4] == b"PK\x03\x04", "Expected synthetic QA ZIP")
    require(re.fullmatch(r"[A-Za-z0-9_.-]+\.zip", filename), "Unexpected fixture file")
    device.identify()
    if not getattr(device, "helper_installed", False):
        stock = device.sh(*RESOLVE).splitlines()[-1]
        require(re.fullmatch(r"com(?:\.google)?\.android\.documentsui/[\w.]+", stock), "Unexpected stock picker")
        require(not device.sh("pm", "list", "packages", HELPER), "Unexpected existing QA helper")
        device.stock = stock
        helper = verified_helper(device.home, *device.reuse) if device.reuse else build(device.out)
        require(b"Success" in device.adb("install", "--no-streaming", str(helper), timeout=180), "QA helper install")
        device.helper_installed = True
        device.record("installed isolated QA picker", reused=bool(device.reuse), sha256=digest(helper), stock=stock)
    sha = hashlib.sha256(data).hexdigest()
    # Keep binary input on Android, avoiding adb.exe console stdin conversion on Windows.
    remote = "/sdcard/Download/" + filename
    require(device.sh("sha256sum", remote).split()[0] == sha, "Fixture changed while reading")
    device.sh(f"cat {remote} | run-as {HELPER} sh -c 'mkdir -p files && cat > files/archive.zip'")
    actual = device.sh("run-as", HELPER, "sha256sum", "files/archive.zip")
    require(actual.split()[0] == sha, "Helper data checksum disagrees: " + actual[:96])
    changed = []
    try:
        if HELPER not in device.sh(*RESOLVE):
            for mode, target in (("disable", device.stock), ("disable-user", device.stock.split("/")[0])):
                result = device.sh("pm", mode, "--user", "0", target, check=False)
                if "disabled" in result.lower():
                    changed.append(target)
                if HELPER in device.sh(*RESOLVE):
                    break
        require(HELPER in device.sh(*RESOLVE), "QA picker unavailable")
        device.record("QA picker selected", sha256=sha)
        yield
    finally:
        for target in reversed(changed):
            device.sh("pm", "default-state", "--user", "0", target, check=False)
        if changed:
            require(device.stock in device.sh(*RESOLVE), "Stock picker did not return")
            device.record("restored stock picker")
