from pathlib import Path


def project_payload(tmp_path: Path, **overrides):
    payload = {
        "name": "Demo",
        "name_zh": "演示",
        "description": "test project",
        "work_dir": str(tmp_path),
        "start_cmd": "python app.py",
        "port": 18080,
        "url": "http://127.0.0.1:18080",
        "github_url": "",
        "auto_start": False,
    }
    payload.update(overrides)
    return payload


def test_health_and_dashboard(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["service"] == "local-project-hub"

    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert "/static/js/main.js" in dashboard.text
    assert "/static/favicon.svg" in dashboard.text

    favicon = client.get("/favicon.ico")
    assert favicon.status_code == 200
    assert favicon.headers["content-type"].startswith("image/svg+xml")


def test_project_crud_and_logs(client, tmp_path):
    created = client.post("/api/projects", json=project_payload(tmp_path))
    assert created.status_code == 201
    project = created.json()
    project_id = project["id"]
    assert project["status"] == "stopped"
    assert project["url"] == "http://127.0.0.1:18080"

    updated_payload = project_payload(tmp_path, name="Demo updated", description="changed")
    updated = client.put(f"/api/projects/{project_id}", json=updated_payload)
    assert updated.status_code == 200
    assert updated.json()["name"] == "Demo updated"

    listed = client.get("/api/projects")
    assert listed.status_code == 200
    assert listed.json()["summary"]["total"] == 1

    logs = client.get(f"/api/projects/{project_id}/logs?lines=100")
    assert logs.status_code == 200
    assert logs.json()["content"] == ""

    cleared = client.delete(f"/api/projects/{project_id}/logs")
    assert cleared.status_code == 200

    deleted = client.delete(f"/api/projects/{project_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_relative_work_directory_is_rejected(client, tmp_path):
    response = client.post(
        "/api/projects",
        json=project_payload(tmp_path, work_dir="relative/path"),
    )
    assert response.status_code == 422
    assert "绝对路径" in response.json()["detail"]
