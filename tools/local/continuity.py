"""Compare app data across installations on a synthetic, single-user QA device."""

import hashlib
from io import BytesIO
import json
import re
import time
import uuid
from zipfile import ZipFile

from apk import require
from qa_fixture import PNG, chat_identity

MARKER = "rikkaforkmarker"


def assert_identity(previous, current, *, same_version=False):
    for name in ("userId", "firstInstallTime", "dataDir", "primaryCpuAbi"):
        require(previous[name] == current[name], "Changed install field " + name)
    if same_version:
        require(previous == current, "Unexpected version during reinstall control")
    else:
        require(int(current["versionCode"]) > int(previous["versionCode"]), "Expected an upgrade")


def chat_hash(chat):
    # All branches, their IDs, selection and usage. Wall clock / active job fields are transient.
    nodes = []
    for node in chat["messages"]:
        versions = [{k: m.get(k) for k in ("id", "role", "parts", "usage", "lastUsage", "modelId")}
                    for m in node["messages"]]
        selected = node["selectIndex"]
        require(0 <= selected < len(versions), "Invalid branch selection")
        nodes.append([node["id"], selected, versions])
    value = [chat["id"], chat["assistantId"], chat["title"], nodes]
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def update_time(device, package):
    info = device.sh("dumpsys", "package", package)
    row = re.search(r"^\s*lastUpdateTime=([^\r\n]+)", info, re.M)
    require(row, "No package update timestamp")
    return row[1].strip()


class History:
    def __init__(self, app, backup):
        self.app = app
        original = app.request(app.chat)
        self.first = original["assistantId"]
        with ZipFile(BytesIO(backup)) as z:
            assistants = json.loads(z.read("settings.json"))["assistants"]
        options = [a["id"] for a in assistants if a["id"] != self.first]
        require(options, "Fixture requires a second synthetic assistant")
        self.second = options[0]
        old_id = original["messages"][-1]["messages"][0]["id"]
        created = app.request(app.chat + "/fork", {"messageId": old_id})
        self.fork_id = str(uuid.UUID(created["conversationId"]))
        require(self.fork_id != original["id"], "Fork reused the original conversation")
        self.fork = "/conversations/" + self.fork_id
        branch = app.request(self.fork)
        require(len(branch["messages"]) == 8, "Incomplete fork")
        last = branch["messages"][-1]
        message = str(uuid.UUID(last["messages"][0]["id"]))
        node = str(uuid.UUID(last["id"]))
        app.request(self.fork + "/messages/" + message + "/edit",
                    {"parts": [{"type": "text", "text": MARKER}]})
        for selected in [0, 1]:
            app.request(self.fork + "/nodes/" + node + "/select", {"selectIndex": selected})
            current = app.request(self.fork)["messages"][-1]
            require(len(current["messages"]) == 2 and current["selectIndex"] == selected, "Branch switch failed")
        app.request(self.fork + "/move", {"assistantId": self.second})
        require(chat_hash(app.request(app.chat)) == chat_hash(original), "Fork changed its source conversation")

    def capture(self):
        def visible(assistant):
            self.app.request("/settings/assistant", {"assistantId": assistant})
            for _ in range(15):
                listing = self.app.request("/conversations")
                if listing and all(c["assistantId"] == assistant for c in listing):
                    return {c["id"] for c in listing}
                time.sleep(.3)
            raise RuntimeError("Assistant change did not settle")

        original, branch = self.app.request(self.app.chat), self.app.request(self.fork)
        require(branch["assistantId"] == self.second and original["assistantId"] == self.first,
                "Incorrect conversation owner")
        try:
            second = visible(self.second)
        finally:
            first = visible(self.first)
        require(self.fork_id in second and original["id"] in first and first.isdisjoint(second),
                "Assistant conversation lists overlap")
        leaf = branch["messages"][-1]
        require(len(leaf["messages"]) == 2 and leaf["selectIndex"] == 1
                and leaf["messages"][1]["parts"][0]["text"] == MARKER, "Branch contents changed")
        self.app.request("/settings/assistant", {"assistantId": self.second})
        try:
            for _ in range(40):
                hits = self.app.request("/conversations/search?query=" + MARKER)
                if hits and {h["conversationId"] for h in hits} == {self.fork_id}:
                    break
                time.sleep(.4)
            else:
                raise RuntimeError("Branch not found in text index")
        finally:
            self.app.request("/settings/assistant", {"assistantId": self.first})
        parts = branch["messages"][0]["messages"][0]["parts"]
        _, path, _ = chat_identity(json.dumps([[parts], []]))
        require(self.app.request("/files/path/" + path, raw=True) == PNG, "Unreadable fork attachment")
        return {"original": chat_hash(original), "fork": chat_hash(branch), "search_hits": len(hits),
                "assistant_counts": [len(first), len(second)], "branches": len(leaf["messages"])}
