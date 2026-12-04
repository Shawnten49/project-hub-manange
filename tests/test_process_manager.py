import socket
import sys
import time
from pathlib import Path

import psutil

from hub.core.config import Settings
from hub.data.database import Database
from hub.data.project_repository import ProjectRepository
from hub.schemas import ProjectInput
from hub.services.log_store import LogStore
from hub.services.process_manager import ProcessManager, is_port_listening
from hub.services.project_service import ProjectService


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def build_service(settings: Settings) -> ProjectService:
    database = Database(settings.db_path)
    database.initialize()
    repository = ProjectRepository(database)
    log_store = LogStore(settings.log_dir)
    process_manager = ProcessManager(settings, log_store)
    return ProjectService(repository, process_manager, log_store)


def test_start_and_stop_entire_process_tree(settings: Settings, tmp_path: Path):
    port = free_port()
    script = tmp_path / "tree_server.py"
    script.write_text(
        "\n".join(
            [
                "import subprocess",
                "import sys",
                "import time",
                f"child = subprocess.Popen([sys.executable, '-m', 'http.server', '{port}', '--bind', '127.0.0.1'])",
                "print(child.pid, flush=True)",
                "time.sleep(300)",
            ]
        ),
        encoding="utf-8",
    )

    service = build_service(settings)
    project = service.create_project(
        ProjectInput(
            name="Tree test",
            work_dir=str(tmp_path),
            start_cmd=f"{sys.executable} -u tree_server.py",
            port=port,
            auto_start=False,
        )
    )

    started = service.start_project(project.id)
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and started.status != "running":
            time.sleep(0.1)
            started = service.get_project(project.id)

        assert started.status == "running"
        assert started.pid is not None
        root = psutil.Process(started.pid)
        children = root.children(recursive=True)
        assert children
        child_pids = [process.pid for process in children]
        assert is_port_listening(port)

        stopped = service.stop_project(project.id)
        assert stopped.status == "stopped"
        assert stopped.pid is None
        assert not is_port_listening(port)
        assert not psutil.pid_exists(started.pid)
        assert all(not psutil.pid_exists(pid) for pid in child_pids)
    finally:
        current = service.get_project(project.id)
        if current.pid_alive:
            service.stop_project(project.id)
