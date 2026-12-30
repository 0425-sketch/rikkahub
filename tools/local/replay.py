"""Verify real release/stage evidence, then exercise the app's own updater with local inputs."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys

from apk import PACKAGE, require, verify_signed
from results import digest
from verify import BT, Run, check_environment, head

REPO = "0425-sketch/rikkahub"
BRANCH = "custom-3.2.0"
WORKFLOW = ".github/workflows/chatgpt-test-apk.yml"
HERE = Path(__file__).resolve().parent


def evidence(proof, restore, notes, commit, run, attempt, apk_sha, cert):
    version = re.fullmatch(r"(\d+\.\d+\.\d+)-personal\.([1-9]\d*)", proof["version_name"])
    require(version and re.fullmatch(r"[a-f0-9]{40}", commit) and run > 0 and attempt > 0, "Invalid source or run")
    tag = f"custom-{version[1]}-personal-{commit[:12]}-{run}-{attempt}"
    code = proof["version_code"]
    require(type(code) is int and code >= 210 and type(proof["apk_size"]) is int and proof["apk_size"] > 0,
            "Invalid version or size")
    require(re.fullmatch(r"[0-9a-f]{64}", apk_sha) and proof["apk_sha256"] == apk_sha, "Wrong APK SHA-256")
    require(proof["tag"] == tag and proof["actions_url"] == f"https://github.com/{REPO}/actions/runs/{run}",
            "Wrong tag or Actions run")
    require(proof["build_variant"] == "githubRelease" and proof["architectures"] == ["arm64-v8a"]
            and proof["min_sdk"] == 26, "Wrong APK type")
    require(proof["two_clean_restorations_verified"] is True and proof["fixed_certificate_matches"] is True
            and proof["expected_certificate_sha256"] == cert, "Missing restoration verification")
    for item in (proof, restore):
        require(item["source_commit"] == commit and item["application_id"] == PACKAGE and
                item["certificate_sha256"] == cert, "Inconsistent signing identity or source")
    jobs = restore["clean_builds"]
    require(restore["restoration_verified"] is True and len(jobs) == 2
            and {job["name"] for job in jobs} == {"Restore and build (primary)", "Restore and build (backup)"}
            and all(job["conclusion"] == "success" for job in jobs)
            and all(len({j[k] for j in jobs}) == 2 and all(type(j[k]) is int and j[k] > 0 for j in jobs)
                    for k in ("id", "runner_id")),
            "Expected distinct successful restoration jobs")
    require(re.findall(r"^<!-- rikkahub-personal-version-code: ([1-9]\d*) -->\r?$", notes, re.M) == [str(code)],
            "Missing, conflicting or stale version hint")
    return f"rikkahub-{proof['version_name']}-{commit[:12]}-arm64.apk"


def listing(proof, proof_bytes, name, notes):
    prefix = f"https://github.com/{REPO}/releases/download/{proof['tag']}/"

    def asset(filename, checksum, size):
        return dict(name=filename, state="uploaded", size=size, digest=f"sha256:{checksum}",
                    browser_download_url=prefix + filename)

    return dict(tag_name=proof["tag"], target_commitish=proof["source_commit"], draft=False, prerelease=False,
                published_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), body=notes,
                assets=[asset("build-provenance.json", hashlib.sha256(proof_bytes).hexdigest(), len(proof_bytes)),
                        asset(name, proof["apk_sha256"], proof["apk_size"])])


def validate_listing(actual, expected):
    for key in ["tag_name", "target_commitish", "draft", "prerelease", "body"]:
        require(actual[key] == expected[key], f"Wrong release field {key}")
    require(actual["published_at"], "Unpublished release")
    require(len(actual["assets"]) == len(expected["assets"]), "Unexpected public asset count")
    for wanted in expected["assets"]:
        require([a for a in actual["assets"] if a["name"] == wanted["name"]] == [wanted], "Wrong public asset")


def stage_assets(base, commit, run, attempt, cert, name):
    """Check sanitized GitHub API records and the bytes downloaded from that exact private draft."""
    record = json.loads((base/"stage-run.json").read_bytes())
    require(record["repository"]["full_name"] == REPO and record["id"] == run and record["run_attempt"] == attempt
            and record["head_sha"] == commit and record["head_branch"] == BRANCH
            and record["path"] == WORKFLOW and record["event"] == "workflow_dispatch"
            and record["status"] == "completed" and record["conclusion"] == "success", "Mismatched stage run")
    draft = json.loads((base/"draft.json").read_bytes())
    require(draft["draft"] is True and draft["tag_name"] == f"qa-personal-{run}-{attempt}"
            and draft["target_commitish"] == commit, "Wrong private draft identity")
    required = {"primary.apk", "backup.apk", "next-candidate.apk", "build-provenance.json", "release-notes.txt",
                "signing-restoration-verification.json", name+".sha256"}
    for role in ("primary", "backup"):
        receipt = f"signing-restoration-{role}.json"
        required.update([receipt, f"runtime-{role}.txt"])
        meta = json.loads((base/receipt).read_bytes())
        require(meta["schema"] == 1 and meta["source"] == role and meta["application_id"] == PACKAGE
                and meta["certificate_sha256"] == cert and meta["source_commit"] == commit
                and meta["run_id"] == str(run) and meta["run_attempt"] == str(attempt)
                and meta["private_key_verified"] is True, "Stale or invalid restoration receipt")
    assets = draft["assets"]
    require(len(assets) == len(required) and {a["name"] for a in assets} == required, "Wrong draft attachments")
    hashes = {}
    for asset in assets:
        filename = asset["name"]
        file = base/filename
        require(file.resolve(strict=True).parent == base and not file.is_symlink(), "Unexpected attachment path")
        require(asset["state"] == "uploaded" and asset["size"] == file.stat().st_size > 0
                and asset["digest"] == "sha256:" + digest(file), "Draft asset mismatch: " + filename)
        hashes[filename] = asset["digest"].removeprefix("sha256:")
    return hashes


def successor_case(primary, inspected):
    # QA-only metadata. Never overwrite the draft's release files.
    require(inspected["version_code"] == primary["version_code"] + 1
            and inspected["sha256"] != primary["apk_sha256"], "Invalid second hop")
    data = {k: primary[k] for k in ("tag", "application_id", "architectures", "source_commit", "certificate_sha256")}
    data.update(version_code=inspected["version_code"], version_name=inspected["version_name"],
                apk_sha256=inspected["sha256"], apk_size=inspected["size"], qa_only=True)
    proof = json.dumps(data).encode()
    filename = "rikkahub-{}-{}-arm64.apk".format(data["version_name"], data["source_commit"][:12])
    notes = "QA only\n<!-- rikkahub-personal-version-code: {} -->".format(data["version_code"])
    return proof, listing(data, proof, filename, notes)


def load_case(args, root):
    base = args.metadata.resolve(strict=True)
    proof_bytes = (base/"build-provenance.json").read_bytes()
    proof = json.loads(proof_bytes)
    receipt = json.loads((base/"signing-restoration-verification.json").read_bytes())
    cert = json.loads((root/"docs/chatgpt-personal-signing.json").read_bytes())["certificate_sha256"]
    notes = (base/"release-notes.txt").read_text(encoding="utf-8")
    name = evidence(proof, receipt, notes, args.commit, args.run, args.attempt, args.sha256, cert)
    checksum = (base/(name+".sha256")).read_text(encoding="ascii").strip()
    require(checksum == f"{args.sha256}  {name}", "Wrong checksum file")
    apk = args.apk.resolve(strict=True)
    require(apk.stat().st_size == proof["apk_size"], "Wrong APK length")
    info = verify_signed(root, apk, BT, args.sha256, proof["version_code"], proof["version_name"])
    fixture = listing(proof, proof_bytes, name, notes)
    if args.mode == "public":
        actual = json.loads((base/"release.json").read_bytes())
        for sidecar in (name + ".sha256", "signing-restoration-verification.json"):
            file = base/sidecar
            prefix = f"https://github.com/{REPO}/releases/download/{proof['tag']}/"
            fixture["assets"].append(dict(name=sidecar, state="uploaded", size=file.stat().st_size,
                                          digest="sha256:" + digest(file), browser_download_url=prefix + sidecar))
        fixture["body"] = fixture["body"].rstrip("\n")
        actual["body"] = actual["body"].replace("\r\n", "\n").rstrip("\n")
        validate_listing(actual, fixture)
        fixture = actual
        require(apk.name == name, "Unexpected public APK name")
    else:
        require(head(root) == args.commit and apk == (base/"primary.apk").resolve(), "Wrong stage checkout or primary")
        hashes = stage_assets(base, args.commit, args.run, args.attempt, cert, name)
        require(hashes["primary.apk"] == args.sha256, "Wrong stage APK digest")
        require(args.installed and 210 <= args.installed < proof["version_code"], "Candidate is not newer")
        props = (root/"gradle.properties").read_text(encoding="utf-8")
        for k, value in [("personalVersionCode", proof["version_code"]), ("personalVersionName", proof["version_name"])]:
            require(re.findall(rf"^{k}=(.*)$", props, re.M) == [str(value)], "Mismatched version in source")
        for role in ["backup", "next-candidate"]:
            sibling = base/(role + ".apk")
            version = info["version_name"]
            code = info["version_code"]
            if role == "next-candidate":
                version = version.rsplit(".", 1)[0] + "." + str(int(version.rsplit(".", 1)[1]) + 1)
                code += 1
            info[role] = verify_signed(root, sibling, BT, hashes[sibling.name], code, version)
        info["draft_asset_sha256"] = hashes
    return proof_bytes, fixture, info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--out", type=Path)
    parser.add_argument("--metadata", type=Path, required=True, help="Local proof, receipt, notes and checksum directory")
    parser.add_argument("--mode", required=True, choices=["public", "stage"])
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="Independent public or accepted candidate hash")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run", type=int, required=True)
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--installed", type=int, help="Installed public code before the first hop (required for stage)")
    args = parser.parse_args()
    root = args.repo.resolve()
    head(root)
    check_environment(root)
    require(not os.environ.get("RH_QA_DATA") and not os.environ.get("RH_QA_SOURCE"), "Unexpected replay overrides")
    proof_bytes, release, info = load_case(args, root)
    args.action, args.offline, args.proxy_port = "feed-replay", True, None
    run = Run(args, root)
    run.info["mode"] = args.mode
    run.info["apk"] = info
    run.info["apk_source"] = args.commit
    run.info["updater_source"] = run.info["source"]
    run.info["stage_run"] = args.run
    run.info["stage_attempt"] = args.attempt
    run.info["device_acceptance"] = False
    run.info["replay_sha256"] = digest(__file__)
    run.info["replay_init_sha256"] = digest(HERE/"replay.init.gradle")
    run.info["replay_test_sha256"] = digest(HERE/"replay/LocalReleaseReplayTest.kt")
    run.save()
    (run.out/"listing.json").write_text(json.dumps([release], ensure_ascii=False), encoding="utf-8")
    (run.out/"build-provenance.json").write_bytes(proof_bytes)
    run.env.update(RH_QA_SOURCE=str(HERE/"replay"), RH_QA_DATA=str(run.out), RH_QA_APK=str(args.apk.resolve()))
    if args.mode == "stage":
        run.env["RH_QA_BASELINE"] = str(args.installed)
        run.env["RH_QA_NEXT"] = str((args.metadata/"next-candidate.apk").resolve())
        proof2, rows2 = successor_case(json.loads(proof_bytes), info["next-candidate"])
        (run.out/"qa-next-proof.json").write_bytes(proof2)
        (run.out/"qa-next-listing.json").write_text(json.dumps([rows2]), encoding="utf-8")
    else:
        run.env.pop("RH_QA_BASELINE", None)
        run.env.pop("RH_QA_NEXT", None)
    run.gradle.extend(["--init-script", str(HERE/"replay.init.gradle")])
    args.action, args.module = "test-target", "app"
    args.required_suites = ["LocalReleaseReplayTest", "PersonalReleaseFeedTest", "PersonalUpdateInstallerTest", "UpdateDownloadTest"]
    args.tests = ["*." + name for name in args.required_suites]
    run.execute()
    print("Local updater replay complete. Device installation and release approval are separate checks.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, TypeError, KeyError, ValueError, RuntimeError) as exc:
        print("Replay stopped:", exc, file=sys.stderr)
        sys.exit(1)
