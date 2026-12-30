# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import hashlib
import http.server
import pathlib
import threading

import pytest

import spack.error
from spack.extensions.bootstrap import specfile

CONTENT = bytes(range(256)) * 1000


class Flaky(http.server.BaseHTTPRequestHandler):
    """Sends at most 100000 bytes per request."""

    def do_GET(self) -> None:
        self.server.requests.append(self.path)  # type: ignore[attr-defined]
        if self.path != "/a.tar.gz":
            self.send_error(404)
            return
        offset = int(self.headers.get("Range", "bytes=0-")[len("bytes=") : -1])
        self.send_response(206 if offset else 200)
        self.send_header("Content-Length", str(len(CONTENT) - offset))
        self.end_headers()
        self.wfile.write(CONTENT[offset : offset + 100000])

    def log_message(self, *args) -> None:
        pass


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(specfile.time, "sleep", lambda _: None)
    httpd = http.server.HTTPServer(("127.0.0.1", 0), Flaky)
    httpd.requests = []  # type: ignore[attr-defined]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def test_mirror_resumes_and_continues(server, tmp_path: pathlib.Path):
    url = f"http://127.0.0.1:{server.server_port}"
    sha256 = hashlib.sha256(CONTENT).hexdigest()
    sources = [
        {"url": f"{url}/missing.tar.gz", "sha256": "0" * 64},
        {"url": f"{url}/a.tar.gz", "sha256": sha256},
    ]
    data = {"spec": {"nodes": [{"name": "a", "sources": sources}]}}
    with pytest.raises(spack.error.SpackError) as e:
        specfile.mirror(data, "", str(tmp_path))
    assert "missing.tar.gz" in e.value.long_message and "/a.tar.gz" not in e.value.long_message
    result = tmp_path / "_source-cache" / "archive" / sha256[:2] / f"{sha256}.tar.gz"
    assert result.read_bytes() == CONTENT
    assert server.requests.count("/a.tar.gz") == 3


def test_mirror_wrong_checksum(server, tmp_path: pathlib.Path):
    source = {"url": f"http://127.0.0.1:{server.server_port}/a.tar.gz", "sha256": "1" * 64}
    with pytest.raises(spack.error.SpackError):
        specfile.mirror({"spec": {"nodes": [{"sources": [source]}]}}, "", str(tmp_path))
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
