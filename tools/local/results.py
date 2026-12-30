"""Read Gradle JUnit reports without collecting stdout, file paths or exception messages."""

import hashlib
import re
from pathlib import Path
from xml.etree import ElementTree as ET

CI = "oauth ai common mediagen ui search speech workspace app".split()
EXTRA = "document material3 terminal web".split()
MODULES = CI + EXTRA
INSTRUMENTATION = ":app:compileGithubDebugAndroidTestKotlin"


def task(module):
    return "testGithubDebugUnitTest" if module == "app" else "testDebugUnitTest"


def digest(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read_suite(path):
    suite = ET.parse(path).getroot()
    if suite.tag != "testsuite":
        raise ValueError("Expected a Gradle testsuite")
    counts = dict.fromkeys(("tests", "failures", "errors", "skipped"), 0)
    issues = []
    ids = []
    for case in suite.findall("testcase"):
        counts["tests"] += 1
        ids.append((case.get("classname", suite.get("name")), case.get("name")))
        if not all(ids[-1]):
            raise ValueError(f"Unnamed test in {path.name}")
        for kind, key in (("failure", "failures"), ("error", "errors"), ("skipped", "skipped")):
            item = case.find(kind)
            if item is None:
                continue
            counts[key] += 1
            frame = re.search(r"\(([\w.-]+\.(?:kt|java):\d+)\)", item.text or "")
            issues.append(dict(suite=case.get("classname", suite.get("name")), test=case.get("name"),
                               outcome=kind, exception=item.get("type"), location=frame[1] if frame else None))
            break
    if any(int(suite.get(k, "0")) != v for k, v in counts.items()):
        raise ValueError(f"JUnit counts disagree in {path.name}")
    return counts, issues, ids


def collect(root, modules, since=0, flat=False):
    totals = dict.fromkeys(("tests", "failures", "errors", "skipped"), 0)
    results = {}
    issues = []
    names = []
    for module in modules:
        directory = root / module if flat else root / module / "build/test-results" / task(module)
        paths = sorted(p for p in directory.glob("TEST-*.xml") if p.stat().st_mtime_ns >= since)
        if not paths:
            raise ValueError(f"No fresh XML for {module}")
        counts = dict.fromkeys(totals, 0)
        for path in paths:
            data, cases, ids = read_suite(path)
            names.extend((module, *case) for case in ids)
            for key, value in data.items():
                counts[key] += value
                totals[key] += value
            issues.extend(dict(module=module, **case) for case in cases)
        if not counts["tests"]:
            raise ValueError(f"No tests executed for {module}")
        results[module] = dict(**counts, xml=len(paths))
    signature = hashlib.sha256()
    for item in sorted(names):
        signature.update(("\0".join(item) + "\0").encode())
    return dict(**totals, test_set_sha256=signature.hexdigest(),
                passed=totals["tests"]-sum(totals[k] for k in ("errors", "failures", "skipped")),
                modules=results, issues=issues)


def compare(old, new):
    def cases(report, skipped):
        return {(i["module"], i["suite"], i["test"]) for i in report["issues"] if (i["outcome"] == "skipped") == skipped}
    if set(old["modules"]) != set(new["modules"]):
        raise ValueError("Compare only reports covering the same modules")
    before, after = cases(old, False), cases(new, False)
    skips = cases(new, True)
    same = old["test_set_sha256"] == new["test_set_sha256"]
    changed = sorted(before - after - skips)
    return dict(added=sorted(after - before), no_longer_failing=changed if same else [],
                unconfirmed=changed if not same else [],
                common=sorted(before & after), now_skipped=sorted(skips - cases(old, True)),
                same_test_set=same, count_difference=new["tests"] - old["tests"])
