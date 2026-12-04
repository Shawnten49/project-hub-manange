import socket
import subprocess
import sys
import time
from pathlib import Path

import psutil

from hub.services.process_manager import is_port_listening


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_port(port: int, expected: bool, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_port_listening(port) == expected:
            return True
        time.sleep(0.05)
    return is_port_listening(port) == expected


def start_external_server(cwd: Path, port: int) -> subprocess.Popen:
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "http.server",
            str(port),
            "--bind",
            "127.0.0.1",
        ],
        cwd=cwd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    assert wait_for_port(port, True)
    return process


def terminate_external_server(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)


def project_payload(work_dir: Path, port: int) -> dict:
    return {
        "name": "External server",
        "work_dir": str(work_dir),
        "start_cmd": "python unused.py",
        "port": port,
        "url": f"http://127.0.0.1:{port}",
        "auto_start": False,
    }


def test_force_stop_verified_project_listener(client, tmp_path: Path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    port = free_port()
    external = start_external_server(project_dir, port)
    try:
        created = client.post("/api/projects", json=project_payload(project_dir, port))
        project_id = created.json()["id"]

        preview = client.post(f"/api/projects/{project_id}/force-stop/preview")
        assert preview.status_code == 200
        data = preview.json()
        assert data["can_force"] is True
        assert external.pid in data["tree_pids"]
        assert data["force_token"]

        stopped = client.post(
            f"/api/projects/{project_id}/force-stop",
            json={
                "force_token": data["force_token"],
                "expected_pids": data["tree_pids"],
            },
        )
        assert stopped.status_code == 200
        result = stopped.json()
        assert result["ok"] is True
        assert result["port_released"] is True
        assert external.pid in result["killed_pids"]
        assert not psutil.pid_exists(external.pid)
        assert not is_port_listening(port)

        replay = client.post(
            f"/api/projects/{project_id}/force-stop",
            json={
                "force_token": data["force_token"],
                "expected_pids": data["tree_pids"],
            },
        )
        assert replay.status_code == 409
    finally:
        terminate_external_server(external)


def test_force_stop_rejects_unrelated_project_listener(client, tmp_path: Path):
    project_dir = tmp_path / "project"
    other_dir = tmp_path / "other"
    project_dir.mkdir()
    other_dir.mkdir()
    port = free_port()
    external = start_external_server(other_dir, port)
    try:
        created = client.post("/api/projects", json=project_payload(project_dir, port))
        project_id = created.json()["id"]

        preview = client.post(f"/api/projects/{project_id}/force-stop/preview")
        assert preview.status_code == 200
        data = preview.json()
        assert data["can_force"] is False
        assert data["force_token"] is None
        assert "拒绝" in data["reason"]
        assert psutil.pid_exists(external.pid)
        assert is_port_listening(port)
    finally:
        terminate_external_server(external)
