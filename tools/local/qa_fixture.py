"""Synthetic test data for the dedicated, disposable local Android emulator."""

import base64
from contextlib import contextmanager
import hashlib
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import re
import threading
import time
import uuid
from zipfile import ZipFile, ZipInfo

from apk import PACKAGE, require

MODEL = "abc00000-0000-4000-8000-000000000001"
NAME = "Local-QA"
MOCK_PORT = 18412
APP_PORT = 18413
# Uniform 32 px PNG from the project's synthetic QA fixture (c6ddd141).
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAALUlEQVR4nGMU87rFQEvARFPTRy0Y"
    "tWDUglELRi0YtWDUglELRi0YtWDUAioCAG0YAXq0bZtrAAAAAElFTkSuQmCC"
)


def settings(name=NAME):
    return {
        "displaySetting": {"userNickname": name, "showTokenUsage": True},
        "providers": [{
            "type": "openai", "name": "RikkaHub local QA", "id": "abc00000-0000-4000-8000-000000000002",
            "apiKey": "synthetic-only", "baseUrl": f"http://127.0.0.1:{MOCK_PORT}/v1",
            "models": [{"id": MODEL, "modelId": "migration-fixture", "displayName": "Local QA",
                        "inputModalities": ["TEXT", "IMAGE"]}],
        }],
        "mediaGenerationProviders": [{
            "type": "openai", "name": "Local media fixture", "id": "abc00000-0000-4000-8000-000000000003",
            "apiKey": "synthetic-only", "baseUrl": f"http://127.0.0.1:{MOCK_PORT}/v1",
            "models": [{"modelId": "fixture-image", "kind": "IMAGE", "displayName": "Local image"}],
        }],
        "chatModelId": MODEL, "fastModelId": MODEL, "promptEnhancementModelId": MODEL,
        "webServerEnabled": True, "webServerLocalhostOnly": True, "webServerPort": APP_PORT,
        "webServerJwtEnabled": False, "enableAutoTitle": False, "enableSuggestion": False,
        "promptEnhancementDefaults206Migrated": True, "launchCount": 7,
    }


def seed(name=NAME, invalid=False):
    out = BytesIO()
    with ZipFile(out, "w") as z:
        z.writestr(ZipInfo("settings.json"), b"{" if invalid else json.dumps(settings(name)).encode())
        z.writestr(ZipInfo("upload/qa.png"), PNG)
        z.writestr(ZipInfo("images/local/qa.png"), PNG)
    return out.getvalue()


def verify_backup(data, name=NAME, media=False):
    with ZipFile(BytesIO(data)) as z:
        require(z.testzip() is None and len(set(z.namelist())) == len(z.namelist()), "Invalid backup archive")
        config = json.loads(z.read("settings.json"))
        require(config["displaySetting"]["userNickname"] == name, "Nickname lost")
        require(config.get("webServerLocalhostOnly"), "Web binding changed")
        require(z.read("rikka_hub.db").startswith(b"SQLite format 3\0"), "Missing database")
        for key in ("upload/qa.png", "images/local/qa.png"):
            require(z.read(key) == PNG, f"Changed attachment {key}")
        entries = config.get("mediaGenerationProviders", [])
        require(len(entries) == 1 and entries[0].get("type") == "openai"
                and entries[0].get("baseUrl") == f"http://127.0.0.1:{MOCK_PORT}/v1"
                and entries[0]["models"][0]["modelId"] == "fixture-image", "Expected local media provider")
        if media:
            require(any(key.startswith("media_creation/") and z.read(key) == PNG for key in z.namelist()),
                    "No byte-identical local media result in backup")
        return {"entries": len(z.namelist()), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def recovery_copy(data, name):
    """Change just the synthetic nickname in a copy of the app's own export."""
    verify_backup(data)
    out = BytesIO()
    with ZipFile(BytesIO(data)) as src, ZipFile(out, "w") as dest:
        for key in src.namelist():
            value = src.read(key)
            if key == "settings.json":
                config = json.loads(value)
                config["displaySetting"]["userNickname"] = name
                value = json.dumps(config, ensure_ascii=False).encode()
            dest.writestr(ZipInfo(key), value)
    result = out.getvalue()
    verify_backup(result, name=name)
    return result


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        if self.path not in ("/v1/chat/completions", "/v1/images/generations") or not 0 < size <= 2_000_000:
            self.send_error(404)
            return
        try:
            body = json.loads(self.rfile.read(size))
            if self.path == "/v1/images/generations":
                if body.get("model") != "fixture-image" or body.get("prompt") != "Synthetic enhanced prompt":
                    self.send_error(400)
                    return
                self.server.events.append({"fixture_image": True})
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"data": [{"b64_json": base64.b64encode(PNG).decode()}]}).encode())
                return
            valid = body.get("model") == "migration-fixture" and isinstance(body.get("messages"), list)
        except (ValueError, AttributeError):
            valid = False
        if not valid:
            self.send_error(400)
            return
        last = json.dumps(body["messages"][-1:])
        missing = "MISSING-OUTPUT-FIXTURE" in last
        prompt = next((value for value in ("rewrite synthetic text", "draw a synthetic picture") if value in last), None)
        usage = {"prompt_tokens": 77} if missing else {
            "prompt_tokens": 120, "completion_tokens": 20, "total_tokens": 140,
            "prompt_tokens_details": {"cached_tokens": 30},
        }
        stream = body.get("stream", False)
        self.server.events.append(dict(stream=stream, missing=missing, image="image_url" in json.dumps(body["messages"]),
                                       enhancement=prompt))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if stream else "application/json")
        self.end_headers()
        if not stream:
            self.wfile.write(json.dumps({"id": "fixture", "model": body["model"], "choices": [{
                "index": 0, "message": {"role": "assistant", "content": "Synthetic enhanced prompt"},
                "finish_reason": "stop"}], "usage": usage}).encode())
            return

        def event(choices, **kwargs):
            value = {"id": "fixture", "object": "chat.completion.chunk", "model": body["model"],
                     "choices": choices, **kwargs}
            self.wfile.write(b"data: " + json.dumps(value).encode() + b"\n\n")
            self.wfile.flush()

        first, second = ("Synthetic enhanced", " prompt") if prompt else ("Synthetic reply", " from ARM64 fixture")
        event([{"index": 0, "delta": {"role": "assistant", "content": first}, "finish_reason": None}])
        time.sleep(1.7)
        event([{"index": 0, "delta": {"content": second}, "finish_reason": None}])
        event([{"index": 0, "delta": {}, "finish_reason": "stop"}])
        event([], usage=usage)
        self.wfile.write(b"data: [DONE]\n\n")


@contextmanager
def model_server():
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        server.events = []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def chat_identity(content):
    """Rebase just the one test image, as PendingRestore.resolveInside does for Android user 0."""
    parts, usage = json.loads(content)
    require(len(parts[0]) == 2 and parts[0][1]["type"] == "image", "Expected one fixture attachment")
    image = parts[0][1]
    path = re.fullmatch(r"file:///data/(user/0|data)/" + re.escape(PACKAGE) +
                        r"/files/(upload/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.png)", image["url"])
    require(path, "Fixture was moved outside its managed upload directory")
    image["url"] = "file:///data/data/" + PACKAGE + "/files/" + path[2]
    canonical = json.dumps([parts, usage], sort_keys=True).encode()
    return path[1], path[2], hashlib.sha256(canonical).hexdigest()


class App:
    def __init__(self, port):
        self.port = port
        self.chat = "/conversations/" + str(uuid.uuid4())

    def request(self, path, data=None, mime="application/json", raw=False):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=20)
        try:
            if data is not None and not isinstance(data, bytes):
                data = json.dumps(data).encode()
            conn.request("GET" if data is None else "POST", "/api" + path, body=data, headers={"Content-Type": mime})
            response = conn.getresponse()
            require(200 <= response.status < 300, f"QA app HTTP {response.status}")
            return response.read() if raw else json.loads(response.read())
        finally:
            conn.close()

    def ready(self):
        for _ in range(50):
            try:
                self.request("/conversations")
                return
            except (OSError, ValueError):
                time.sleep(1)
        raise RuntimeError("Local QA app endpoint did not start")

    def upload(self):
        data = (b'--rhqa\r\nContent-Disposition: form-data; name="file"; filename="fixture.png"\r\n'
                b'Content-Type: image/png\r\n\r\n' + PNG + b'\r\n--rhqa--\r\n')
        upload = self.request("/files/upload", data, "multipart/form-data; boundary=rhqa")["files"][0]
        self.file_id = int(upload["id"])
        return upload["url"]

    def message(self, i):
        parts = [{"type": "text", "text": "MISSING-OUTPUT-FIXTURE" if i == 3 else f"Local QA {i}"}]
        if i == 0:
            parts.append({"type": "image", "url": self.upload()})
        self.request(self.chat + "/messages", {"parts": parts})
        end = time.monotonic() + 90
        partial = False
        while time.monotonic() < end:
            time.sleep(.35)
            result = self.request(self.chat)
            if len(result["messages"]) < 2 * (i + 1):
                continue
            message = result["messages"][-1]["messages"][-1]
            text = "".join(p.get("text", "") for p in message["parts"])
            partial |= "Synthetic reply" in text and "ARM64" not in text
            usage = message.get("usage")
            if "ARM64" not in text or not usage or result.get("isGenerating", False):
                continue
            if i == 3:
                require(usage["promptTokens"] == 77, "Input accounting changed")
                for key in ("completionTokens", "cachedTokens"):
                    require(not usage.get(key + "Reported", usage.get(key, 0) > 0), "Missing usage treated as known")
            else:
                require([usage.get(k) for k in ("promptTokens", "completionTokens", "cachedTokens")] == [120, 20, 30],
                        "Unexpected usage for complete record")
            return dict(partial=partial, missing=i == 3)
        raise RuntimeError("No complete synthetic reply")

    def snapshot(self, out, label):
        result = self.request(self.chat)
        messages = result["messages"]
        require(len(messages) == 8, "Incomplete conversation")
        usage = [m["messages"][-1].get("usage") for m in messages[1::2]]
        require([u["promptTokens"] for u in usage] == [120, 120, 120, 77], "Usage did not persist")
        only_content = [m["messages"][-1]["parts"] for m in messages]
        content = json.dumps([only_content, usage], sort_keys=True).encode()
        # Only used on the empty QA AVD, with an explicitly seeded, synthetic chat.
        (out / f"{label}-chat.json").write_bytes(content)
        prefix, path, canonical = chat_identity(content)
        attachment = self.request(f"/files/id/{self.file_id}", raw=True)
        require(attachment == PNG, "Managed image missing or changed")
        require(self.request("/files/path/" + path, raw=True) == PNG, "Managed path unreadable or changed")
        return {"chat_sha256": hashlib.sha256(content).hexdigest(), "path_prefix": prefix,
                "canonical_chat_sha256": canonical,
                "image_sha256": hashlib.sha256(attachment).hexdigest()}
