"""Read-only identity checks for the personal arm64 APK, with no signing key access."""

import json
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from results import digest

PACKAGE = "me.rerere.rikkahub.personal"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def inspect(apk, build_tools):
    ext = ".exe" if os.name == "nt" else ""
    aapt = build_tools / ("aapt2" + ext)
    result = subprocess.check_output([aapt, "dump", "badging", apk], encoding="utf-8")
    identity = re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", result, re.M)
    require(identity and identity[1] == PACKAGE, "Wrong APK package")
    require(re.search(r"^native-code: 'arm64-v8a'\s*$", result, re.M), "Expected arm64 only")
    require(not re.search(r"^application-debuggable", result, re.M), "Debuggable package")
    require(re.search(r"^(?:minSdkVersion|sdkVersion):'26'", result, re.M), "Unexpected minimum SDK")
    require(re.search(r"^targetSdkVersion:'37'", result, re.M), "Unexpected target SDK")
    subprocess.check_output([build_tools / ("zipalign" + ext), "-c", "4", apk])
    with ZipFile(apk) as archive:
        require(archive.testzip() is None, "Corrupt APK")
        require("classes.dex" in archive.namelist(), "Missing DEX")
        libraries = [name for name in archive.namelist() if name.startswith("lib/") and name.endswith(".so")]
        require(libraries and all(name.startswith("lib/arm64-v8a/") for name in libraries), "Invalid native libraries")
    return dict(package=identity[1], version_code=int(identity[2]), version_name=identity[3],
                size=apk.stat().st_size, sha256=digest(apk), libraries=len(libraries))


def signature(apk, build_tools):
    java = Path(os.environ["JAVA_HOME"]) / "bin" / ("java.exe" if os.name == "nt" else "java")
    return subprocess.run([java, "-jar", build_tools / "lib/apksigner.jar", "verify", "--verbose", "--print-certs", apk],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")


def verify_signed(root, apk, build_tools, sha256, code, version):
    require(re.fullmatch(r"[0-9a-f]{64}", sha256) and digest(apk) == sha256, "Unexpected APK SHA-256")
    expected = json.loads((root / "docs/chatgpt-personal-signing.json").read_text(encoding="utf-8"))
    require(expected["application_id"] == PACKAGE, "Invalid signing policy")
    signer = signature(apk, build_tools)
    require(signer.returncode == 0 and re.search(r"^Verified using v2 scheme .*: true\s*$", signer.stdout, re.M)
            and re.search(r"^Number of signers: 1\s*$", signer.stdout, re.M), "Invalid APK signature or signer count")
    fingerprints = re.findall(r"certificate SHA-256 digest: ([\da-fA-F]{64})", signer.stdout)
    require({f.lower() for f in fingerprints} == {expected["certificate_sha256"]}, "Unexpected signer")
    info = inspect(apk, build_tools)
    require(info["version_code"] == code and info["version_name"] == version, "Wrong version")
    require(info["sha256"] == sha256, "APK changed during inspection")
    return dict(**info, certificate_sha256=expected["certificate_sha256"])


def verify_unsigned(root, apk, build_tools):
    info = inspect(apk, build_tools)
    properties = (root / "gradle.properties").read_text(encoding="utf-8")
    for key, value in (("personalVersionCode", info["version_code"]), ("personalVersionName", info["version_name"])):
        require(re.findall(rf"^{key}=(.*)$", properties, re.M) == [str(value)], f"Unexpected {key}")
    signer = signature(apk, build_tools)
    require(signer.returncode != 0 and "DOES NOT VERIFY" in signer.stdout
            and "Missing META-INF/MANIFEST.MF" in signer.stdout, "Expected the specific unsigned APK diagnostic")
    return dict(**info, signed=False)
