"""seam ⑥：宿主技能目录与启用开关端点（`GET /skills` / `PATCH /skills/{name}`）。"""

from __future__ import annotations

import json
import os
import stat
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from test_cli_host import (
    HOST_TOKEN,
    _free_port,
    _headers,
    _start_host,
    _stop,
    _wait_for_health,
)

CAPABILITY_KEYS = {
    "allow_danger_full_access",
    "allow_auto_approval",
    "max_sessions",
    "queue_depth",
    "approval_timeout_seconds",
    "schedules",
}


def _skill(root: Path, name: str, description: str) -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    path = directory / "SKILL.md"
    path.write_text(f"---\nname: {name}\ndescription: {description}\n---\n正文\n", encoding="utf-8")
    return path


def _client() -> httpx.Client:
    return httpx.Client(trust_env=False, timeout=10.0)


def _list_skills(port: int) -> list[dict[str, object]]:
    with _client() as client:
        response = client.get(f"http://127.0.0.1:{port}/skills", headers=_headers())
    assert response.status_code == 200, response.text
    return response.json()["skills"]


def _patch(port: int, name: str, body: object) -> httpx.Response:
    with _client() as client:
        return client.patch(f"http://127.0.0.1:{port}/skills/{name}", headers=_headers(), json=body)


def _detail(port: int, name: str) -> httpx.Response:
    with _client() as client:
        return client.get(f"http://127.0.0.1:{port}/skills/{name}", headers=_headers())


def _import(port: int, path: Path) -> httpx.Response:
    with _client() as client:
        return client.post(
            f"http://127.0.0.1:{port}/skills/import", headers=_headers(), json={"path": str(path)}
        )


def _package(tmp_path: Path, name: str, files: dict[str, str]) -> Path:
    """打一个 `<name>/<rel>` 形状的技能包。"""
    path = tmp_path / f"{name}.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        for relative, text in files.items():
            bundle.writestr(f"{name}/{relative}", text)
    return path


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("host-skills")
    home = root / "home"
    home.mkdir()
    _skill(root / ".mini-harness" / "skills", "review", "代码评审")
    _skill(root / ".mini-harness" / "skills", "tdd", "先写判据")
    port = _free_port()
    previous = os.environ.get("MINIHNS_HOME")
    os.environ["MINIHNS_HOME"] = str(home)
    try:
        process = _start_host(root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"))
        _wait_for_health(port)
    finally:
        if previous is None:
            os.environ.pop("MINIHNS_HOME", None)
        else:
            os.environ["MINIHNS_HOME"] = previous
    yield SimpleNamespace(root=root, home=home, port=port)
    _stop(process)


def test_the_list_reports_source_and_enabled(host: SimpleNamespace) -> None:
    skills = _list_skills(host.port)

    assert [item["name"] for item in skills] == ["review", "skill-creator", "tdd"]
    assert [item["enabled"] for item in skills] == [True, True, True]
    assert skills[0]["description"] == "代码评审"
    assert str(skills[0]["source"]).endswith(".mini-harness/skills/review/SKILL.md")
    # 内置层随包发布：来源标 bundled，路径落在包内 builtin_skills 下。
    builtin = skills[1]
    assert builtin["layer"] == "bundled"
    assert str(builtin["source"]).endswith("builtin_skills/skill-creator/SKILL.md")
    assert skills[0]["layer"] == "project"


def test_the_toggle_round_trips_and_writes_a_0600_file(host: SimpleNamespace) -> None:
    response = _patch(host.port, "tdd", {"enabled": False})

    assert response.status_code == 200, response.text
    assert response.json()["skill"]["enabled"] is False
    listed = {item["name"]: item["enabled"] for item in _list_skills(host.port)}
    assert listed["tdd"] is False
    assert listed["review"] is True

    store = host.home / "skills.json"
    assert json.loads(store.read_text(encoding="utf-8")) == {"version": 1, "disabled": ["tdd"]}
    if os.name == "posix":
        assert stat.S_IMODE(store.stat().st_mode) == 0o600

    restored = _patch(host.port, "tdd", {"enabled": True})
    assert restored.status_code == 200, restored.text
    assert {item["name"]: item["enabled"] for item in _list_skills(host.port)}["tdd"] is True


def test_an_unknown_skill_is_404_and_writes_nothing(host: SimpleNamespace) -> None:
    store = host.home / "skills.json"
    before = store.read_text(encoding="utf-8") if store.exists() else None

    response = _patch(host.port, "nope", {"enabled": False})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SKILL_NOT_FOUND"
    assert (store.read_text(encoding="utf-8") if store.exists() else None) == before


def test_a_non_boolean_enabled_is_400_and_writes_nothing(host: SimpleNamespace) -> None:
    store = host.home / "skills.json"
    before = store.read_text(encoding="utf-8") if store.exists() else None

    for body in ({"enabled": "yes"}, {}):
        response = _patch(host.port, "review", body)
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "INVALID_ARGUMENT"

    assert (store.read_text(encoding="utf-8") if store.exists() else None) == before


def test_health_still_reports_protocol_one(host: SimpleNamespace) -> None:
    with _client() as client:
        health = client.get(f"http://127.0.0.1:{host.port}/health").json()

    assert health["protocol"] == 1
    assert set(health["capabilities"]) == CAPABILITY_KEYS


def test_the_toggle_survives_a_restart(tmp_path: Path) -> None:
    root = tmp_path / "restart"
    home = root / "home"
    home.mkdir(parents=True)
    _skill(root / ".mini-harness" / "skills", "tdd", "先写判据")
    previous = os.environ.get("MINIHNS_HOME")
    os.environ["MINIHNS_HOME"] = str(home)
    port = _free_port()
    try:
        first = _start_host(root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"))
        _wait_for_health(port)
        assert _patch(port, "tdd", {"enabled": False}).status_code == 200
        _stop(first)

        second = _start_host(root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"))
        _wait_for_health(port)
        try:
            assert {item["name"]: item["enabled"] for item in _list_skills(port)}["tdd"] is False
        finally:
            _stop(second)
    finally:
        if previous is None:
            os.environ.pop("MINIHNS_HOME", None)
        else:
            os.environ["MINIHNS_HOME"] = previous


def test_the_detail_endpoint_returns_the_body_without_frontmatter(host: SimpleNamespace) -> None:
    response = _detail(host.port, "review")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["skill"]["name"] == "review"
    assert payload["skill"]["layer"] == "project"
    assert payload["skill"]["enabled"] is True
    # 正文已剥掉 frontmatter：第一行不是 `---`，也不再重复 name/description。
    assert payload["body"].splitlines()[0].strip() != "---"
    assert "name: review" not in payload["body"]


def test_the_detail_of_an_unknown_skill_is_404(host: SimpleNamespace) -> None:
    response = _detail(host.port, "nope")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SKILL_NOT_FOUND"


def test_a_zip_is_imported_into_the_user_layer(tmp_path: Path, host: SimpleNamespace) -> None:
    archive = _package(
        tmp_path,
        "imported",
        {
            "SKILL.md": "---\nname: imported\ndescription: 新导入的技能\n---\n\n正文\n",
            "scripts/helper.py": "print('hi')\n",
        },
    )

    response = _import(host.port, archive)

    assert response.status_code == 201, response.text
    skill = response.json()["skill"]
    assert skill["name"] == "imported"
    assert skill["layer"] == "user"
    assert Path(str(skill["source"])) == host.home / "skills" / "imported" / "SKILL.md"
    assert (host.home / "skills" / "imported" / "scripts" / "helper.py").is_file()
    assert "imported" in [item["name"] for item in _list_skills(host.port)]


def test_importing_the_same_name_twice_is_409(tmp_path: Path, host: SimpleNamespace) -> None:
    archive = _package(
        tmp_path, "twice", {"SKILL.md": "---\nname: twice\ndescription: d\n---\n正文\n"}
    )
    assert _import(host.port, archive).status_code == 201

    again = _import(host.port, archive)

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "SKILL_EXISTS"


def test_a_path_escaping_archive_is_rejected(tmp_path: Path, host: SimpleNamespace) -> None:
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("evil/SKILL.md", "---\nname: evil\ndescription: d\n---\n")
        bundle.writestr("evil/../../escaped.txt", "outside\n")

    response = _import(host.port, archive)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
    assert not (host.home / "escaped.txt").exists()
    assert not (host.home / "skills" / "evil").exists()


def test_an_invalid_skill_md_rolls_the_import_back(tmp_path: Path, host: SimpleNamespace) -> None:
    archive = _package(
        tmp_path, "no-description", {"SKILL.md": "---\nname: no-description\n---\n正文\n"}
    )

    response = _import(host.port, archive)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
    # 不合格的包不留在用户目录里。
    assert not (host.home / "skills" / "no-description").exists()


def test_a_non_zip_path_is_400(tmp_path: Path, host: SimpleNamespace) -> None:
    plain = tmp_path / "not-a-skill.txt"
    plain.write_text("hello\n", encoding="utf-8")

    response = _import(host.port, plain)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
