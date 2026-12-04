import socket
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

from hub.core.config import Settings
from hub.main import create_app


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_auto_start_on_next_hub_start(settings: Settings, tmp_path: Path):
    port = free_port()
    payload = {
        "name": "Auto start",
        "work_dir": str(tmp_path),
        "start_cmd": f"{sys.executable} -m http.server {port} --bind 127.0.0.1",
        "port": port,
        "auto_start": True,
    }

    with TestClient(create_app(settings)) as first_client:
        created = first_client.post("/api/projects", json=payload)
        assert created.status_code == 201
        project_id = created.json()["id"]

    with TestClient(create_app(settings)) as second_client:
        try:
            deadline = time.monotonic() + 5
            project = None
            while time.monotonic() < deadline:
                project = second_client.get(f"/api/projects/{project_id}").json()
                if project["status"] == "running":
                    break
                time.sleep(0.1)
            assert project is not None
            assert project["status"] == "running"
            assert project["pid"] is not None
        finally:
            second_client.post(f"/api/projects/{project_id}/stop")
