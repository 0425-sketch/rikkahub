"""Build development APKs or run their instrumentation suite on the project's empty AVD."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

from apk import require, signature
from device import Device, checked_home
from results import digest
from verify import BT, Run, WIN, check_environment, head, source_info

DEBUG = "me.rerere.rikkahub.debug"
TEST = DEBUG + ".test"
RUNNER = "androidx.test.runner.AndroidJUnitRunner"


def expected_tests(root):
    cases = []
    for file in sorted((root/"app/src/androidTest/java").rglob("*.kt")):
        source = file.read_text(encoding="utf-8")
        if not re.search(r"@Test\b", source):
            continue
        package = re.search(r"^package ([\w.]+)", source, re.M)
        suites = re.findall(r"^class (\w+Test)\b", source, re.M)
        tests = re.findall(r"@Test\s+fun\s+(\w+)\(", source)
        require(package and len(suites) == 1 and len(tests) == len(re.findall(r"@Test\b", source)),
                "Review new instrumented test pattern in " + file.name)
        cases.extend(f"{package[1]}.{suites[0]}#{name}" for name in tests)
    require(cases and len(cases) == len(set(cases)), "Empty or duplicated Android tests")
    return sorted(cases)


def outcomes(log, expected):
    status = {}
    results = {}
    for line in log.splitlines():
        field = re.fullmatch(r"INSTRUMENTATION_STATUS: (class|test)=(.+)", line)
        result = re.fullmatch(r"INSTRUMENTATION_STATUS_CODE: (-?\d+)", line)
        if field:
            status[field[1]] = field[2].strip()
        if result:
            code = int(result[1])
            if code <= 0:
                require(set(status) == {"class", "test"}, "Incomplete instrumented result")
                name = status["class"] + "#" + status["test"]
                require(name not in results, "Duplicate instrumented result")
                results[name] = code
            status.clear()
    return dict(expected=len(expected), passed=sum(code == 0 for code in results.values()),
                nonpassing={name: code for name, code in results.items() if code != 0},
                missing=sorted(set(expected) - results.keys()), unexpected=sorted(results.keys() - set(expected)),
                finished=bool(re.search(r"^INSTRUMENTATION_CODE: -1\s*$", log, re.M)),
                junit_ok=bool(re.search(rf"^OK \({len(expected)} tests?\)\s*$", log, re.M)), outcomes=results)


def debug_files(root):
    base = root/"app/build/outputs/apk"
    app = base/"github/debug/app-github-x86_64-debug.apk"
    matches = [f for f in base.rglob("*.apk") if "androidtest" in f.name.lower()
               and "github" in f.name.lower() and "debug" in f.name.lower()]
    require(len(matches) == 1, "Expected one GitHub Debug test APK")
    production = json.loads((root/"docs/chatgpt-personal-signing.json").read_bytes())["certificate_sha256"]
    files = {}
    for package, path in [(DEBUG, app), (TEST, matches[0])]:
        require(path.resolve(strict=True) == path and path.is_relative_to(root), "Unexpected build location")
        data = subprocess.check_output([BT/"aapt2.exe", "dump", "badging", path], encoding="utf-8")
        require(data.startswith(f"package: name='{package}'"), "Unexpected Debug package")
        if package == DEBUG:
            require("application-debuggable" in data and re.search(r"^native-code: 'x86_64'\s*$", data, re.M),
                    "Expected x86_64 development APK")
        cert = signature(path, BT)
        fingerprints = re.findall(r"certificate SHA-256 digest: ([a-fA-F0-9]{64})", cert.stdout)
        require(cert.returncode == 0 and len(fingerprints) == 1 and fingerprints[0].lower() != production.lower(),
                "Invalid development signature or unexpected production certificate")
        files[package] = dict(path=path.relative_to(root).as_posix(), sha256=digest(path),
                              certificate=fingerprints[0].lower())
    require(files[DEBUG]["certificate"] == files[TEST]["certificate"], "Mismatched development certificates")
    return files


def build(args, root):
    require(root != Path(__file__).resolve().parents[2], "Use a separate test checkout for Debug outputs")
    args.action = "instrument-build"
    run = Run(args, root)
    try:
        run.info["instrument_sha256"] = digest(__file__)
        run.info["tests"] = expected_tests(root)
        run.step("assemble-debug", [*run.gradle, "-PpersonalUnsigned=true", ":app:assembleGithubDebug",
                                    ":app:assembleGithubDebugAndroidTest"])
        run.static_check()
        run.info["debug"] = debug_files(root)
        run.info["source_unchanged"] = source_info(root) == run.info["source"]
        require(run.info["source_unchanged"], "Source changed during instrumentation build")
        run.info["success"] = True
        print(f"Prepared {len(run.info['tests'])} Android tests. No device commands.")
    finally:
        run.info["finished"] = datetime.now(timezone.utc).isoformat()
        run.save()


def run_suite(args, root):
    home = checked_home(args.home)
    report = json.loads(args.report.read_bytes())
    require(report["action"] == "instrument-build" and report["success"] is True
            and report["source"] == source_info(root), "Wrong test build or checkout changed")
    packages = debug_files(root)
    expected = expected_tests(root)
    require(report["debug"] == packages and report["tests"] == expected, "APK or tests changed since build")
    out = home/"instrumentation"/datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True, mode=0o700)
    print("Instrumentation directory", out, flush=True)
    device = Device(home, out)
    device.record("development build verified", source=report["source"], debug=packages, expected=len(expected))
    with device.start():
        for package, file in packages.items():
            apk = root/file["path"]
            require(digest(apk) == file["sha256"], "APK changed before installation")
            result = device.adb("install", "--no-streaming", "-t", str(apk), timeout=180)
            require(b"Success" in result, "Debug install failed")
            path = device.sh("pm", "path", package)
            require(re.fullmatch(r"package:/data/app/(?:~~[\w=+-]+/)?" + re.escape(package)
                                 + r"-[\w=+-]+/base\.apk", path), "Unexpected installed location")
            require(device.sh("sha256sum", path[8:]).split()[0] == file["sha256"], "Installed bytes differ")
            device.record("installed development APK", package=package)
        runner = TEST + "/" + RUNNER
        require(f"instrumentation:{runner} (target={DEBUG})" in device.sh("pm", "list", "instrumentation", DEBUG),
                "Wrong instrumentation target")
        log = device.adb("shell", "am", "instrument", "-w", "-r", runner, timeout=900, check=False)
        (out/"instrumentation.log").write_bytes(log)
        summary = outcomes(log.decode("utf-8", "replace"), expected)
        (out/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        device.record("Android results", **{k: v for k, v in summary.items() if k != "outcomes"})
        require(summary["finished"] and summary["junit_ok"] and not summary["nonpassing"]
                and not summary["missing"] and not summary["unexpected"], "Incomplete or failing instrumentation")
    device.record("complete", scenario="instrumentation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("build", help="Only build development APKs in a separate checkout")
    prep.add_argument("--out", type=Path)
    prep.add_argument("--offline", action="store_true")
    prep.add_argument("--proxy-port", type=int)
    run = commands.add_parser("run", help="Install the verified development pair only on a fresh, temporary AVD")
    run.add_argument("--home", required=True, type=Path)
    run.add_argument("--report", required=True, type=Path, help="Successful instrument-build report.json")
    args = parser.parse_args()
    require(WIN, "Use the dedicated Windows QA environment")
    root = args.repo.resolve(strict=True)
    head(root)
    check_environment(root)
    if args.action == "build":
        build(args, root)
    else:
        run_suite(args, root)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("Instrumentation stopped:", exc, file=sys.stderr)
        sys.exit(1)
