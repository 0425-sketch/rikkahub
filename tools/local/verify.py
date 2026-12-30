"""Local checks for the personal GitHub Release. Never signs, installs or publishes."""

import argparse
import contextlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

from apk import verify_signed, verify_unsigned
from results import INSTRUMENTATION, MODULES, collect, compare, digest, task

WIN = os.name == "nt"
HOME = Path.home()
SETUP = HOME / ("AppData/Local/RikkaHubSetup" if WIN else ".local/share/rikkahub")
ROBO = Path(os.environ.get("RH_ROBO", SETUP / "robolectric-sdks"))
SDK = Path(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or
           HOME / ("AppData/Local/Android/Sdk" if WIN else "Android/Sdk"))
BT = SDK / "build-tools/37.0.0"
PY = SETUP / "ci-python" / ("Scripts/python.exe" if WIN else "bin/python")
SDK_HASH = {
    "15-robolectric-14663667-2-i7": "e2eaa7eb7ddc939e24b3d34205cb727469e979d4228a2b16a28436f8f62605a15991b701b202e5b3dfc36a6a9b4d19538d4f37a0b92275d9eccf380561df8145",
    "17-robolectric-16653203-i7": "4f3f5dfe017d905949e5c1c1efaf77e9207032d156178a390f8e9f5079a82165b10368fcabd0ffef8b8960a50d1acbd442da10b43fa0564b9cff469308ce4ace",
}
REMOTE = "https://github.com/0425-sketch/rikkahub.git"
GRADLE = ["--no-daemon", "--no-configuration-cache", "--max-workers=2", "--console=plain",
          "-Dorg.gradle.jvmargs=-Xmx4g -Dfile.encoding=UTF-8", "-Pkotlin.compiler.execution.strategy=in-process"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run_text(argv, cwd=None):
    return subprocess.check_output(argv, cwd=cwd, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace").strip()


def git(root, *args):
    return run_text(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args], root)


def head(root):
    require(Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root, "Select the Git root with --repo")
    require((root / "docs/chatgpt-personal-signing.json").is_file(), "Not a personal RikkaHub checkout")
    return git(root, "rev-parse", "HEAD")


def source_info(root):
    import hashlib
    status = git(root, "status", "--porcelain=v1", "--untracked-files=all")
    diff = subprocess.check_output(["git", "--no-optional-locks", "diff", "--no-ext-diff", "--binary", "HEAD"], cwd=root)
    untracked = subprocess.check_output(["git", "ls-files", "-z", "--others", "--exclude-standard"], cwd=root)
    state = hashlib.sha256(diff)
    for raw in sorted(filter(None, untracked.split(b"\0"))):
        p = root / os.fsdecode(raw)
        require(not p.is_symlink() and p.resolve().is_relative_to(root) and p.is_file(),
                "Inspect untracked symlinks or nested repositories first")
        state.update(raw + b"\0" + digest(p).encode())
    return dict(head=head(root), dirty=bool(status), changes_sha256=state.hexdigest(),
                wrapper_sha256=digest(root / "gradle/wrapper/gradle-wrapper.jar"),
                web_lock_sha256=digest(root / "web-ui/pnpm-lock.yaml"))


def check_environment(root):
    for name in os.environ:
        if re.match(r"^(CHATGPT_TEST_|RIKKAHUB_.*SIGN|ORG_GRADLE_PROJECT_personal|JAVA_TOOL_OPTIONS$|"
                    r"JDK_JAVA_OPTIONS$|_JAVA_OPTIONS$|GRADLE_OPTS$|JAVA_OPTS$|KOTLIN_BRIDGE_LIB$)", name, re.I) and os.environ[name]:
            raise ValueError("Remove injected signing/build options from this process before proceeding")
    gradle = Path(os.environ.get("GRADLE_USER_HOME", HOME / ".gradle"))
    for path in [root / "gradle.properties", gradle / "gradle.properties"]:
        if path.exists():
            require(not re.search(r"(?im)^\s*(?:systemProp\.org\.gradle\.project\.)?personal(?:Unsigned|NextCandidate)\b",
                                  path.read_text(encoding="utf-8-sig")), "Persistent personal build override detected")
    require(not os.environ.get("ANDROID_SDK_ROOT") or Path(os.environ["ANDROID_SDK_ROOT"]).resolve() == SDK.resolve(),
            "ANDROID_HOME and ANDROID_SDK_ROOT disagree")


def check_robolectric():
    import hashlib
    for version, expected in SDK_HASH.items():
        path = ROBO / f"android-all-instrumented-{version}.jar"
        with path.open("rb") as f:
            require(hashlib.file_digest(f, "sha512").hexdigest() == expected, f"Invalid Robolectric SDK {version}")


def doctor(root, online, github):
    print(f"root={root} HEAD={head(root)}")
    print(f"branch={git(root, 'branch', '--show-current')} rules_HEAD={git(root, 'rev-parse', 'HEAD:AGENTS.md')}"
          f" rules_worktree={git(root, 'hash-object', 'AGENTS.md')}")
    print(f"dirty={bool(git(root, 'status', '--porcelain'))} setup={SETUP} sdk={SDK}")
    for push in [False, True]:
        remote = git(root, "remote", "get-url", *(["--push"] if push else []), "--all", "origin")
        matches = remote in (REMOTE, REMOTE[:-4], "git@github.com:0425-sketch/rikkahub.git")
        print(f"origin {'push' if push else 'fetch'} matches personal repository={matches}")
    for who in ("AUTHOR", "COMMITTER"):
        try:
            identity = git(root, "var", f"GIT_{who}_IDENT")
        except subprocess.CalledProcessError:
            identity = ""
        print(f"{who} configured={bool(identity)} GitHub noreply={'@users.noreply.github.com>' in identity}")
    if online:
        remote = git(root, "-c", "credential.helper=", "-c", "credential.interactive=false",
                     "-c", "http.extraHeader=", "ls-remote", "--symref", REMOTE, "HEAD")
        print(remote)
        require(f"{head(root)}\tHEAD" in remote.splitlines(), "Remote HEAD differs from checkout")
    if github:
        repo = "repos/0425-sketch/rikkahub"
        for endpoint, query in [
            ("user", '.login=="0425-sketch"'),
            (repo, "{default_branch,permissions}"),
            (repo + "/actions/workflows/chatgpt-test-apk.yml", "{path,state}"),
            (repo + "/releases?per_page=100", "[.[] | select(.draft)] | length"),
        ]:
            result = run_text(["gh", "api", "--hostname", "github.com", endpoint, "--jq", query], root)
            print(f"{endpoint} {result}")
            if endpoint == "user":
                require(result == "true", "Unexpected or unavailable GitHub account")
            elif endpoint == repo:
                permissions = json.loads(result)["permissions"]
                require(permissions.get("pull") and permissions.get("push"), "Missing GitHub repository permissions")
            elif "/actions/workflows/" in endpoint:
                workflow = json.loads(result)
                require(workflow == {"path": ".github/workflows/chatgpt-test-apk.yml", "state": "active"},
                        "Personal Release workflow is missing or inactive")
    check_environment(root)
    check_robolectric()
    missing = []
    for tool in ["git", "java", "javac", "keytool", "node", "pnpm.cmd" if WIN else "pnpm"]:
        location = shutil.which(tool)
        print(f"{tool}={location}")
        if not location:
            missing.append(tool)
    for p in [PY, SDK/"platforms/android-37.0/android.jar", SDK/"platforms/android-37.2/android.jar",
              BT/("aapt2.exe" if WIN else "aapt2"), SDK/"build-tools/36.0.0"/("aapt2.exe" if WIN else "aapt2"),
              BT/("apksigner.bat" if WIN else "apksigner"), BT/("zipalign.exe" if WIN else "zipalign"),
              SDK/"cmdline-tools/latest/bin"/("apkanalyzer.bat" if WIN else "apkanalyzer"),
              SDK/"platform-tools"/("adb.exe" if WIN else "adb"), SDK/"ndk/28.2.13676358/source.properties",
              SDK/"cmake/3.22.1/bin"/("cmake.exe" if WIN else "cmake"), SDK/"cmake/3.22.1/bin"/("ninja.exe" if WIN else "ninja"),
              SDK/"licenses/android-sdk-license", root/"gradle/wrapper/gradle-wrapper.jar"]:
        if not p.is_file() or not p.stat().st_size:
            missing.append(str(p))
    require(not missing, "Missing tools: " + ", ".join(missing))
    for tool in ["git", "javac", "node"]:
        print(tool, run_text([tool, "--version"]))
    print("Wrapper SHA-256", digest(root/"gradle/wrapper/gradle-wrapper.jar"))
    gradle = Path(os.environ.get("GRADLE_USER_HOME", HOME / ".gradle"))
    init_scripts = [p for p in [gradle/"init.gradle", gradle/"init.gradle.kts", *(gradle/"init.d").glob("*.gradle*")]
                    if p.is_file()]
    print(f"Gradle user initialization scripts={len(init_scripts)} (review before building)")
    for p in (gradle/"caches/modules-2/files-2.1/com.github.rikkahub/sqlite-android").glob("*/*/*.aar"):
        print("Cached SQLite AAR SHA-256", digest(p))
    if WIN:
        print("gh", shutil.which("gh"), "emulator", (SDK/"emulator/emulator.exe").exists(),
              "R: available", not Path("R:/").exists() and not mapping())
    print(run_text([PY, "-I", "-B", "-c", "import sys,sqlite3,nacl,nacl.bindings; print(sys.version.split()[0],sqlite3.sqlite_version,nacl.__version__)"]))
    print("Robolectric SHA-512 OK. No builds, downloads or device commands.")


@contextlib.contextmanager
def jvm_tmp(out):
    if not WIN:
        yield None
        return
    import ctypes
    tmp = (out / "jvm-tmp").resolve()
    tmp.mkdir()
    require(not ctypes.windll.kernel32.GetLogicalDrives() & (1 << 17) and not mapping(), "R: is occupied")
    subprocess.run(["subst.exe", "R:", str(tmp)], check=True)
    try:
        require(mapping() == tmp, "Unexpected drive mapping")
        yield "R:/"
    finally:
        if mapping() == tmp:
            subprocess.run(["subst.exe", "R:", "/D"], check=True)
        else:
            print("R: changed externally, leaving it untouched", file=sys.stderr)


def mapping():
    for line in run_text(["subst.exe"]).splitlines():
        if line.upper().startswith("R:") and ">" in line:
            return Path(line.split(">", 1)[1].strip()).resolve()
    return None


class Run:
    def __init__(self, args, root):
        self.args, self.root = args, root
        self.env = os.environ.copy()
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"):
            self.env.pop(key, None)
        self.env.update(ANDROID_HOME=str(SDK), ANDROID_SDK_ROOT=str(SDK), CI="1")
        if args.proxy_port:
            port = args.proxy_port
            require(1 <= port <= 65535, "Invalid proxy port")
            self.env.update(HTTP_PROXY=f"http://127.0.0.1:{port}", HTTPS_PROXY=f"http://127.0.0.1:{port}",
                            NO_PROXY="localhost,127.0.0.1,::1", GRADLE_OPTS=" ".join(
                                f"-D{proto}.proxyHost=127.0.0.1 -D{proto}.proxyPort={port}" for proto in ("http", "https")))
        self.gradle = [str(root / ("gradlew.bat" if WIN else "gradlew")), *GRADLE]
        if args.offline:
            self.gradle.append("--offline")
        self.info = dict(action=args.action, platform=platform.system(), source=source_info(root),
                         verifier_sha256=digest(__file__), offline_requested=args.offline,
                         helper_sha256={name: digest(Path(__file__).with_name(name)) for name in ("apk.py", "results.py")},
                         started=datetime.now(timezone.utc).isoformat(), steps={}, success=False)
        base = Path(args.out or SETUP/"runs").resolve()
        require(not base.is_relative_to(root), "Store reports outside the source checkout")
        self.out = base / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ-") + args.action)
        self.out.mkdir(parents=True, mode=0o700)
        print("Run directory", self.out, flush=True)
        self.save()

    def save(self):
        (self.out/"report.json").write_text(json.dumps(self.info, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")

    def step(self, name, argv, cwd=None, check=True):
        print("Running", name, flush=True)
        start = time.monotonic()
        with (self.out / f"{name}.log").open("xb") as log:
            rc = subprocess.run(argv, cwd=cwd or self.root, env=self.env, stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL).returncode
        self.info["steps"][name] = dict(exit=rc, seconds=round(time.monotonic()-start, 2))
        self.save()
        print(f"{name} exit={rc}", flush=True)
        if check:
            require(rc == 0, f"{name} failed. See local log.")
        return rc

    def web(self):
        web = self.root / "web-ui"
        pnpm = "pnpm.cmd" if WIN else "pnpm"
        self.step("install", [pnpm, "install", "--frozen-lockfile", *(["--offline"] if self.args.offline else [])], web)
        self.step("typecheck", [pnpm, "run", "typecheck"], web, check=False)
        self.step("web-build", [pnpm, "run", "build"], web)
        self.static_check()
        self.step("oxlint", [pnpm, "exec", "oxlint", "app"], web, check=False)
        self.step("fmt-check", [pnpm, "run", "fmt:check"], web, check=False)

    def static_check(self):
        def manifest(base):
            return {str(p.relative_to(base)): digest(p) for p in base.rglob("*") if p.is_file()}
        files = manifest(self.root/"web-ui/build/client")
        require("index.html" in files and files == manifest(self.root/"web/src/main/resources/static"),
                "Web static copy is missing, stale or incomplete")
        self.info["static_files"] = len(files)

    def python_tests(self):
        self.step("python", [PY, "-X", "utf8", "-B", "-W", "error::ResourceWarning", "-m", "unittest",
                             "discover", "-s", "tools/tests", "-p", "test_*.py"], check=False)
        report = (self.out/"python.log").read_text(encoding="utf-8", errors="replace")
        count = re.search(r"^Ran (\d+) tests? in ", report, re.M)
        require(count and int(count[1]) > 0, "Missing Python test count")
        self.info["python_tests"] = int(count[1])
        self.save()

    def jvm(self):
        check_robolectric()
        modules = MODULES
        command = [*self.gradle, "--continue"]
        if self.args.action == "test-target":
            modules = [self.args.module]
            command.extend([f":{modules[0]}:{task(modules[0])}", "--rerun"])
            for name in self.args.tests:
                require(re.fullmatch(r"[A-Za-z0-9._$*]+", name), "Invalid test selector")
                command.extend(["--tests", name])
        else:
            self.python_tests()
            command.extend(["--rerun-tasks", *(f":{m}:{task(m)}" for m in modules), INSTRUMENTATION])
        with jvm_tmp(self.out) as tmp:
            self.env["JAVA_TOOL_OPTIONS"] = (
                (f"-Djava.io.tmpdir={tmp} " if tmp else "") +
                f'-Drobolectric.offline=true "-Drobolectric.dependency.dir={ROBO}"')
            started = time.time_ns()
            self.step("jvm", command, check=False)
        summary = collect(self.root, modules, started)
        for mod in modules:
            path = self.root / mod / "build/test-results" / task(mod)
            (self.out / mod).mkdir()
            for xml in path.glob("TEST-*.xml"):
                if xml.stat().st_mtime_ns >= started:
                    shutil.copy2(xml, self.out / mod / xml.name)
        self.info["jvm"] = summary
        self.save()
        print({k: v for k, v in summary.items() if isinstance(v, int)}, flush=True)
        for suite in getattr(self.args, "required_suites", []):
            require(any((self.out/"app").glob(f"TEST-*.{suite}.xml")), f"Missing required test class {suite}")
        if getattr(self.args, "required_suites", []):
            require(summary["skipped"] == 0, "A required test was skipped")
        if self.args.action != "test-target":
            log = (self.out/"jvm.log").read_text(encoding="utf-8", errors="replace")
            require(re.search(rf"^> Task {INSTRUMENTATION}\s*$", log, re.M),
                    "No fresh, successful instrumentation source compilation")
            for mod in modules:
                require(re.search(rf"^> Task :{mod}:{task(mod)}(?: FAILED)?\s*$", log, re.M),
                        f"No fresh test task for {mod}")
            self.static_check()
        require(summary["failures"] + summary["errors"] == 0, "JVM tests failed. Inspect report.json.")

    def release(self):
        app = self.root / "app/build"
        output = app / "outputs/apk/github/release"
        apk = output / "app-github-arm64-v8a-release-unsigned.apk"
        require(not any(p for p in output.glob("*.apk") if not p.name.endswith("-unsigned.apk")),
                "Signed or unknown outputs present. Use a separate checkout.")
        self.info["preexisting_apk"] = apk.exists()
        self.step("assemble", [*self.gradle, "-PpersonalUnsigned=true", ":app:assembleGithubRelease"])
        self.info["apk"] = verify_unsigned(self.root, apk, BT)
        self.static_check()
        mapping = app / "outputs/mapping/githubRelease"
        self.info["r8"] = {}
        for name in ["mapping.txt", "usage.txt", "configuration.txt"]:
            path = mapping / name
            require(path.stat().st_size > 0, f"Empty R8 {name}")
            self.info["r8"][name] = digest(path)
        config = (mapping/"configuration.txt").read_text(encoding="utf-8", errors="replace")
        require(not re.search(r"^\s*-(dontshrink|dontoptimize)\b", config, re.M), "R8 optimizations disabled")
        self.info["r8"]["obfuscation_disabled"] = bool(re.search(r"^\s*-dontobfuscate\b", config, re.M))
        manifest = app / "intermediates/merged_manifests/githubRelease/processGithubReleaseManifest/arm64-v8a/AndroidManifest.xml"
        self.info["manifest_sha256"] = digest(manifest)
        self.step("runtime", [*self.gradle, "-PpersonalUnsigned=true", ":app:dependencies",
                              "--configuration", "githubReleaseRuntimeClasspath"])
        inspector = Path(__file__).resolve().parents[1] / "verify-release-runtime.py"
        self.info["inspector_sha256"] = digest(inspector)
        self.step("inspect", [PY, "-B", "-X", "utf8", inspector,
                              "--apk", apk, "--merged-manifest", manifest, "--runtime-dependencies", self.out/"runtime.log",
                              "--build-tools", BT])
        if self.args.repeat:
            self.step("incremental", [*self.gradle, "-PpersonalUnsigned=true", ":app:assembleGithubRelease"])
            require(self.info["apk"] == verify_unsigned(self.root, apk, BT), "Incremental APK differs")
        print(self.info["apk"])

    def lint(self):
        self.step("lint", [*self.gradle, "-PpersonalUnsigned=true", ":app:lintGithubRelease"], check=False)
        self.step("spotless", [*self.gradle, "spotlessCheck"], check=False)

    def execute(self):
        finished = False
        try:
            target = self.root / "web/src/main/resources/static"
            require(target.resolve() == target and not target.is_symlink(), "Unexpected static output path")
            require(not git(self.root, "ls-files", "--", "web/src/main/resources/static"),
                    "Static output would overwrite tracked files")
            action = self.args.action
            if action == "web-check":
                self.web()
            elif action == "release-check":
                self.release()
            elif action == "lint":
                self.lint()
            elif action == "python":
                self.python_tests()
            else:
                self.jvm()
            require(all(s["exit"] == 0 for s in self.info["steps"].values()), "One or more checks failed")
            finished = True
        finally:
            self.info["finished"] = datetime.now(timezone.utc).isoformat()
            self.info["source_unchanged"] = False
            self.save()
            self.info["source_unchanged"] = self.info["source"] == source_info(self.root)
            self.info["success"] = finished and self.info["source_unchanged"]
            self.save()
            require(self.info["source_unchanged"], "Source changed during verification")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Git root (default: current directory)")
    parser.add_argument("--out", type=Path, help="Parent directory for new, timestamped reports")
    parser.add_argument("--offline", action="store_true", help="Ask Gradle and pnpm install to use cached dependencies")
    parser.add_argument("--proxy-port", type=int, help="Optional local HTTP proxy port for this run")
    commands = parser.add_subparsers(dest="action")
    probe = commands.add_parser("doctor", help="Local preflight unless online options are explicit")
    probe.add_argument("--online", action="store_true", help="Compare HEAD to GitHub without credentials")
    probe.add_argument("--github", action="store_true", help="Read owner, permissions, workflow and draft count using gh")
    commands.add_parser("web-check", help="Frozen install, typecheck, build/copy, oxlint and format check")
    commands.add_parser("python", help="Synthetic Python tests")
    commands.add_parser("test-windows", help="Full Windows diagnostic regression")
    commands.add_parser("test-linux", help="Full Linux regression in a native checkout")
    target = commands.add_parser("test-target", help="Rerun one module with explicit selectors")
    target.add_argument("--module", choices=MODULES, required=True)
    target.add_argument("--tests", action="append", required=True)
    commands.add_parser("release-check", help="Unsigned local Release and runtime checks").add_argument("--repeat", action="store_true")
    commands.add_parser("lint", help="Release lint and Spotless checks, no fixes")
    signed = commands.add_parser("verify-public", help="Read-only check against known independent release metadata")
    signed.add_argument("--apk", type=Path, required=True)
    signed.add_argument("--sha256", required=True)
    signed.add_argument("--code", type=int, required=True)
    signed.add_argument("--version", required=True)
    delta = commands.add_parser("compare", help="Compare two JVM report.json files")
    delta.add_argument("reports", nargs=2, type=Path)
    args = parser.parse_args()
    if args.action is None:
        parser.print_help()
        return
    if args.action == "compare":
        reports = [json.loads(p.read_text(encoding="utf-8"))["jvm"] for p in args.reports]
        print(json.dumps(compare(*reports), indent=2, ensure_ascii=False))
        return
    root = args.repo.resolve()
    head(root)
    if args.action == "doctor":
        doctor(root, args.online, args.github)
        return
    check_environment(root)
    if args.action == "verify-public":
        print(json.dumps(verify_signed(root, args.apk, BT, args.sha256, args.code, args.version), indent=2))
        return
    if args.action == "test-linux":
        require(platform.system() == "Linux" and not re.match(r"^/mnt/[a-zA-Z]/", str(root)),
                "Run test-linux from a Linux filesystem checkout")
    if args.action == "test-windows":
        require(WIN, "Use test-windows on Windows")
    Run(args, root).execute()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print("Check stopped:", exc, file=sys.stderr)
        sys.exit(1)
