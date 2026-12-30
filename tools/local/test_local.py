"""Offline tests for the operator tooling. All data is synthetic."""

import json
from io import BytesIO
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from apk import verify_signed
from continuity import assert_identity, chat_hash
from device import BASE_APK, PACKAGE, Device
from instrument import expected_tests, outcomes
from qa_fixture import NAME, PNG, chat_identity, recovery_copy, seed, verify_backup
from replay import BRANCH, REPO, WORKFLOW, evidence, listing, stage_assets, successor_case, validate_listing
from results import collect, compare, digest
from verify import check_environment

FORMAT = """<testsuite name="suite" tests="1" failures="{failed}" errors="0" skipped="{skipped}">
<testcase classname="suite" name="{name}">{item}</testcase></testsuite>"""


class LocalChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "app").mkdir()
        self.path = self.root/"app/TEST-test.xml"

    def report(self, item="", name="test"):
        self.path.write_text(FORMAT.format(failed=int("failure" in item), skipped=int("skipped" in item),
                                           item=item, name=name), encoding="utf-8")
        return collect(self.root, ["app"], flat=True)

    def test_usage_screen_matches_each_signed_version(self):
        class Sample(Device):
            def __init__(self, values):
                self.values = values

            def tap(self, *args):
                pass

            wait = tap

            def nodes(self):
                return [{"text": text} for text in self.values]

            def record(self, _, **fields):
                self.result = fields

        for version, expected, values in (
            (210, 360, ["437", "At least 60 (partly unreported)", "At least 90 (partly unreported)", "25.0%",
                        "only the 3 of 4 requests"]),
            (211, 437, ["437", "60", "90", "20.6%"]),
        ):
            screen = Sample(values)
            screen.statistics(version)
            self.assertEqual(screen.result["denominator"], expected)

    def test_reject_missing_and_old(self):
        with self.assertRaises(ValueError):
            collect(self.root, ["app"], flat=True)
        self.report()
        with self.assertRaises(ValueError):
            collect(self.root, ["app"], since=time.time_ns()+10**9, flat=True)

    def test_reject_wrong_summary(self):
        self.report()
        self.path.write_text(self.path.read_text().replace('tests="1"', 'tests="0"'))
        with self.assertRaises(ValueError):
            collect(self.root, ["app"], flat=True)

    def test_compare_does_not_count_skips_as_success(self):
        old = self.report('<failure type="TestError">synthetic secret at code(File.kt:42)</failure>')
        self.assertNotIn("synthetic secret", json.dumps(old))
        skip = self.report("<skipped/>")
        delta = compare(old, skip)
        self.assertTrue(delta["same_test_set"])
        self.assertFalse(delta["no_longer_failing"])
        self.assertEqual(delta["now_skipped"], [("app", "suite", "test")])
        self.assertTrue(compare(old, self.report())["no_longer_failing"])
        changed = compare(old, self.report(name="other"))
        self.assertFalse(changed["same_test_set"])
        self.assertFalse(changed["no_longer_failing"])
        self.assertTrue(changed["unconfirmed"])

    def test_guard_environment(self):
        with patch.dict("os.environ", {"CHATGPT_TEST_KEYSTORE": "unused-synthetic-path"}, clear=True):
            with self.assertRaises(ValueError):
                check_environment(self.root)

    def test_guard_properties(self):
        (self.root/"gradle.properties").write_text("personalNextCandidate=true\n")
        with patch.dict("os.environ", {"GRADLE_USER_HOME": str(self.root)}, clear=True):
            with self.assertRaises(ValueError):
                check_environment(self.root)

    def test_android_results_detect_skips_crashes_and_junit_failures(self):
        path = self.root / "app/src/androidTest/java"
        path.mkdir(parents=True)
        file = path/"DemoTest.kt"
        file.write_text("package demo\nclass DemoTest {\n@Test fun works() = Unit\n}\n")
        expected = expected_tests(self.root)
        self.assertEqual(expected, ["demo.DemoTest#works"])
        result = ("INSTRUMENTATION_STATUS: test=works\nINSTRUMENTATION_STATUS: class=demo.DemoTest\n"
                  "INSTRUMENTATION_STATUS_CODE: 0\n")
        end = "\nOK (1 test)\n\nINSTRUMENTATION_CODE: -1\n"
        passed = outcomes(result+end, expected)
        self.assertTrue(passed["finished"] and passed["junit_ok"])
        self.assertEqual(passed["passed"], 1)
        self.assertFalse(outcomes(result, expected)["finished"])
        self.assertTrue(outcomes(end, expected)["missing"])
        self.assertTrue(outcomes(result.replace("works", "other")+end, expected)["unexpected"])
        for code in (-1, -2, -3, -4):
            self.assertTrue(outcomes(result.replace("CODE: 0", f"CODE: {code}")+end, expected)["nonpassing"])
        with self.assertRaises(ValueError):
            outcomes(result*2+end, expected)
        file.write_text("package demo\nclass DemoTest {\n@Test fun " + chr(96) + "other id" + chr(96) + "() = Unit\n}")
        with self.assertRaises(ValueError):
            expected_tests(self.root)

    def test_check_apk_digest_before_sdk_tools(self):
        self.path.write_bytes(b"fake bytes")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            verify_signed(self.root, self.path, self.root, "0"*64, 210, "3.3.0-personal.10")

    def test_android_install_path_uses_only_expected_package(self):
        base = f"package:/data/app/~~Tag_1-A==/{PACKAGE}-random_2x==/base.apk"
        self.assertIsNotNone(BASE_APK.fullmatch(base))
        self.assertIsNotNone(BASE_APK.fullmatch(base.replace("~~Tag_1-A==/", "")))
        for wrong in [base.replace(PACKAGE, "other"), base.replace("base.apk", "../base.apk"),
                      base + "\npackage:/unexpected", base + ";echo"]:
            self.assertIsNone(BASE_APK.fullmatch(wrong))

    def test_repeatable_synthetic_seed(self):
        data = seed()
        self.assertEqual(data, seed())
        with ZipFile(BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            config = json.loads(z.read("settings.json"))
            self.assertTrue(config["webServerLocalhostOnly"])
            self.assertEqual(config["displaySetting"]["userNickname"], NAME)
            self.assertEqual(len(config["providers"]), 1)
            self.assertTrue(config["providers"][0]["baseUrl"].startswith("http://127.0.0.1:"))
            self.assertEqual(config["providers"][0]["baseUrl"], config["mediaGenerationProviders"][0]["baseUrl"])
            self.assertEqual(z.read("upload/qa.png"), PNG)
        with ZipFile(BytesIO(seed(invalid=True))) as z:
            with self.assertRaises(ValueError):
                json.loads(z.read("settings.json"))

    def test_media_result_requires_the_original_bytes(self):
        for payload in [None, PNG[:-1], PNG]:
            data = BytesIO(seed())
            with ZipFile(data, "a") as z:
                z.writestr("rikka_hub.db", b"SQLite format 3\0synthetic")
                if payload:
                    z.writestr("media_creation/session/record/out_0.png", payload)
            if payload == PNG:
                self.assertEqual(verify_backup(data.getvalue(), media=True)["entries"], 5)
            else:
                with self.assertRaises(ValueError):
                    verify_backup(data.getvalue(), media=True)

    def test_safe_mode_fixture_only_changes_display_name(self):
        data = BytesIO(seed())
        with ZipFile(data, "a") as z:
            z.writestr("rikka_hub.db", b"SQLite format 3\0synthetic")
            z.writestr("upload/chat.png", PNG)
        original = data.getvalue()
        updated = recovery_copy(original, "Local-Restored")
        with ZipFile(BytesIO(original)) as a, ZipFile(BytesIO(updated)) as b:
            self.assertEqual(a.namelist(), b.namelist())
            for key in a.namelist():
                if key != "settings.json":
                    self.assertEqual(a.read(key), b.read(key))
            old = json.loads(a.read("settings.json"))
            new = json.loads(b.read("settings.json"))
            self.assertEqual(new["displaySetting"]["userNickname"], "Local-Restored")
            new["displaySetting"]["userNickname"] = NAME
            self.assertEqual(old, new)

    def test_normalize_only_known_android_image_prefix(self):
        fname = "upload/00001111-5555-4444-aaaa-12348765abcd.png"
        uri = f"file:///data/user/0/{PACKAGE}/files/{fname}"

        def content(url, text="original", count=120):
            return json.dumps([[[{"type": "text", "text": text}, {"type": "image", "url": url}]],
                               [{"promptTokens": count}]])

        raw = content(uri)
        canonical = chat_identity(raw)[2]
        self.assertEqual(canonical, chat_identity(raw.replace("/user/0/", "/data/"))[2])
        for value in [content(uri, count=119), content(uri, text="updated"), raw.replace("1111", "1222")]:
            self.assertNotEqual(canonical, chat_identity(value)[2])
        for value in [raw.replace("/0/", "/1/"), raw.replace(PACKAGE, "other"), raw.replace("/upload/", "/../"),
                      raw.replace("file:///", "file://host/"), raw.replace(".png", ".png?foo")]:
            with self.assertRaises(ValueError):
                chat_identity(value)

    def test_control_install_cannot_count_as_upgrade(self):
        identity = dict(versionCode="210", versionName="previous", firstInstallTime="first", dataDir="/fixture",
                        primaryCpuAbi="arm64-v8a", userId="10111")
        assert_identity(identity, identity, same_version=True)
        newer = dict(identity, versionCode="211", versionName="candidate")
        assert_identity(identity, newer)
        with self.assertRaises(ValueError):
            assert_identity(identity, identity)
        with self.assertRaises(ValueError):
            assert_identity(newer, identity)
        with self.assertRaises(ValueError):
            assert_identity(identity, newer, same_version=True)
        for key in ("userId", "dataDir", "primaryCpuAbi", "firstInstallTime"):
            with self.assertRaises(ValueError):
                assert_identity(identity, dict(newer, **{key: "different"}))

    def test_preserve_all_branches_and_selection(self):
        node = dict(id="n", selectIndex=1, messages=[dict(id="old", parts=["first"]), dict(id="new", parts=["last"])])
        chat = dict(id="one", assistantId="a", title="local", messages=[node])
        reference = chat_hash(chat)
        self.assertEqual(reference, chat_hash(dict(chat, updateAt=9876)))
        self.assertNotEqual(reference, chat_hash(dict(chat, assistantId="b")))
        self.assertNotEqual(reference, chat_hash(dict(chat, messages=[dict(node, selectIndex=0)])))
        node["messages"][0]["parts"] = ["replaced"]
        self.assertNotEqual(reference, chat_hash(chat))
        node["selectIndex"] = 2
        with self.assertRaises(ValueError):
            chat_hash(chat)

    def test_export_checks_require_real_database_header_and_original_attachments(self):
        for database, expected in [(b"bad", False), (b"SQLite format 3\0", True)]:
            data = BytesIO(seed())
            with ZipFile(data, "a") as z:
                z.writestr("rikka_hub.db", database)
            if expected:
                self.assertEqual(verify_backup(data.getvalue())["entries"], 4)
                with self.assertRaises(ValueError):
                    verify_backup(data.getvalue(), "other")
            else:
                with self.assertRaises(ValueError):
                    verify_backup(data.getvalue())


class ReleaseEvidence(unittest.TestCase):
    def setUp(self):
        self.pin = "1" * 64
        self.sha = "2" * 64
        self.commit = "a" * 40
        self.notes = "QA\n<!-- rikkahub-personal-version-code: 500 -->"
        self.proof = dict(
            source_commit=self.commit, tag=f"custom-4.0.0-personal-{self.commit[:12]}-123-4",
            application_id=PACKAGE, version_code=500, version_name="4.0.0-personal.1", build_variant="githubRelease",
            min_sdk=26, apk_sha256=self.sha, apk_size=222, architectures=["arm64-v8a"],
            certificate_sha256=self.pin, expected_certificate_sha256=self.pin, fixed_certificate_matches=True,
            actions_url="https://github.com/0425-sketch/rikkahub/actions/runs/123", two_clean_restorations_verified=True,
        )
        self.restore = dict(
            source_commit=self.commit, application_id=PACKAGE, certificate_sha256=self.pin, restoration_verified=True,
            clean_builds=[dict(name=f"Restore and build ({role})", id=i, runner_id=i+45, conclusion="success")
                          for i, role in enumerate(["primary", "backup"], 1)],
        )

    def validate(self, **changes):
        return evidence({**self.proof, **changes}, self.restore, self.notes, self.commit, 123, 4, self.sha, self.pin)

    def test_rejects_stale_or_wrong_proof(self):
        self.assertTrue(self.validate().endswith("-arm64.apk"))
        for key, bad in [
            ("tag", self.proof["tag"][:-1] + "2"), ("source_commit", "0"*40), ("version_code", 499),
            ("apk_sha256", "3"*64), ("application_id", "foreign"), ("certificate_sha256", "9"*64),
            ("architectures", ["x86"]), ("build_variant", "githubDebug"), ("two_clean_restorations_verified", False),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.validate(**{key: bad})
        self.notes += "\n" + self.notes
        with self.assertRaises(ValueError):
            self.validate()

    def test_rejects_one_runner_for_two_jobs(self):
        self.restore["clean_builds"][1]["runner_id"] = self.restore["clean_builds"][0]["runner_id"]
        with self.assertRaises(ValueError):
            self.validate()

    def test_stage_binds_files_receipts_and_run_to_the_same_draft(self):
        name = self.validate()
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            run = dict(repository={"full_name": REPO}, id=123, run_attempt=4, head_sha=self.commit,
                       head_branch=BRANCH, path=WORKFLOW, event="workflow_dispatch",
                       status="completed", conclusion="success")
            for file in ["primary.apk", "backup.apk", "next-candidate.apk", "build-provenance.json",
                         "signing-restoration-verification.json", "release-notes.txt", name+".sha256",
                         "runtime-primary.txt", "runtime-backup.txt"]:
                (base/file).write_bytes(("mock data for " + file).encode())
            for role in ("primary", "backup"):
                receipt = dict(schema=1, source=role, application_id=PACKAGE, certificate_sha256=self.pin,
                               source_commit=self.commit, run_id="123", run_attempt="4", private_key_verified=True)
                (base/f"signing-restoration-{role}.json").write_text(json.dumps(receipt))
            assets = [dict(name=p.name, state="uploaded", size=p.stat().st_size, digest="sha256:" + digest(p))
                      for p in base.iterdir()]
            draft = dict(tag_name="qa-personal-123-4", draft=True, target_commitish=self.commit, assets=assets)

            def verify(stage=run, entry=draft):
                (base/"stage-run.json").write_text(json.dumps(stage))
                (base/"draft.json").write_text(json.dumps(entry))
                return stage_assets(base, self.commit, 123, 4, self.pin, name)

            self.assertEqual(len(verify()), 11)
            for key, value in (("status", "in_progress"), ("conclusion", "failure"), ("run_attempt", 5),
                               ("head_sha", "b"*40), ("repository", {"full_name": "other/project"})):
                with self.assertRaises(ValueError):
                    verify(stage=dict(run, **{key: value}))
            for key, value in (("tag_name", "other"), ("draft", False), ("assets", assets + assets[:1]),
                               ("assets", assets[1:])):
                with self.assertRaises(ValueError):
                    verify(entry=dict(draft, **{key: value}))
            for file in ["backup.apk", "next-candidate.apk", "runtime-primary.txt"]:
                original = (base/file).read_bytes()
                (base/file).write_bytes(b"!" * len(original))
                with self.assertRaises(ValueError):
                    verify()
                (base/file).write_bytes(original)
            stale = base/"signing-restoration-backup.json"
            stale.write_text(json.dumps(dict(receipt, run_attempt="3")))
            with self.assertRaisesRegex(ValueError, "receipt"):
                verify()

    def test_rejects_foreign_or_ambiguous_listing(self):
        expected = listing(self.proof, b"test", self.validate(), self.notes)
        # Release 1 on API 30 parses GitHub's whole-second UTC timestamps (literal Z).
        self.assertRegex(expected["published_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        validate_listing(expected, expected)
        for bad in [dict(draft=True), dict(prerelease=True), dict(target_commitish="wrong"),
                    dict(assets=expected["assets"]*2), dict(assets=expected["assets"][:1])]:
            with self.assertRaises(ValueError):
                validate_listing({**expected, **bad}, expected)
        replaced = [dict(a, browser_download_url="https://example.invalid/") for a in expected["assets"]]
        with self.assertRaises(ValueError):
            validate_listing(dict(expected, assets=replaced), expected)

    def test_qa_only_next_is_distinct_from_primary(self):
        second = dict(version_name="4.0.0-personal.2", version_code=501, sha256="3"*64, size=444)
        proof, row = successor_case(self.proof, second)
        self.assertTrue(json.loads(proof)["qa_only"])
        self.assertNotIn("qa_only", self.proof)
        self.assertEqual(self.proof["version_code"], 500)
        self.assertIn(second["version_name"], row["assets"][1]["name"])
        for changes in [dict(version_code=500), dict(sha256=self.sha)]:
            with self.assertRaises(ValueError):
                successor_case(self.proof, dict(second, **changes))


if __name__ == "__main__":
    unittest.main()
