"""seam ⑥：宿主技能目录与启用开关端点（`GET /skills` / `PATCH /skills/{name}`）。"""

from __future__ import annotations

import io
import json
import os
import stat
import zipfile
from collections.abc import Iterator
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


def _import(
    port: int, payload: bytes, *, layer: str = "user", overwrite: bool = False
) -> httpx.Response:
    headers = {
        **_headers(),
        "X-Skill-Layer": layer,
        "X-Skill-Overwrite": "true" if overwrite else "false",
    }
    with _client() as client:
        return client.post(
            f"http://127.0.0.1:{port}/skills/import", headers=headers, content=payload
        )


def _package(name: str, files: dict[str, str]) -> bytes:
    """打一个 `<name>/<rel>` 形状的技能包（标准 zip）。"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for relative, text in files.items():
            bundle.writestr(f"{name}/{relative}", text)
    return buffer.getvalue()


def _root_package(files: dict[str, str]) -> bytes:
    """根级直接给 SKILL.md 的包（Claude API 形态）。"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for relative, text in files.items():
            bundle.writestr(relative, text)
    return buffer.getvalue()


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
    assert Path(str(skills[0]["source"])).parts[-4:] == (
        ".mini-harness",
        "skills",
        "review",
        "SKILL.md",
    )
    # 内置层随包发布：来源标 bundled，路径落在包内 builtin_skills 下。
    builtin = skills[1]
    assert builtin["layer"] == "bundled"
    assert Path(str(builtin["source"])).parts[-3:] == (
        "builtin_skills",
        "skill-creator",
        "SKILL.md",
    )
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


def test_a_zip_is_imported_into_the_user_layer(host: SimpleNamespace) -> None:
    archive = _package(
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


def test_a_skill_suffix_is_a_compatibility_alias(host: SimpleNamespace) -> None:
    archive = _package(
        "alias-demo", {"SKILL.md": "---\nname: alias-demo\ndescription: d\n---\n正文\n"}
    )

    response = _import(host.port, archive, layer="project")

    assert response.status_code == 201, response.text
    skill = response.json()["skill"]
    assert skill["layer"] == "project"
    assert Path(str(skill["source"])) == (
        host.root / ".mini-harness" / "skills" / "alias-demo" / "SKILL.md"
    )


def test_the_import_ignores_the_extension(host: SimpleNamespace) -> None:
    """没有扩展名、甚至叫 `.txt` 的字节，只要 magic 是 zip 就收。"""
    archive = _package(
        "magic-demo", {"SKILL.md": "---\nname: magic-demo\ndescription: d\n---\n正文\n"}
    )

    response = _import(host.port, archive)

    assert response.status_code == 201, response.text


def test_a_root_level_skill_md_is_wrapped_into_a_directory(host: SimpleNamespace) -> None:
    archive = _root_package(
        {
            "SKILL.md": "---\nname: root-demo\ndescription: d\n---\n正文\n",
            "scripts/run.py": "print('x')\n",
        }
    )

    response = _import(host.port, archive)

    assert response.status_code == 201, response.text
    assert (host.home / "skills" / "root-demo" / "SKILL.md").is_file()
    assert (host.home / "skills" / "root-demo" / "scripts" / "run.py").is_file()


def test_importing_the_same_name_twice_is_409_and_writes_nothing(host: SimpleNamespace) -> None:
    archive = _package("twice", {"SKILL.md": "---\nname: twice\ndescription: d\n---\n正文\n"})
    assert _import(host.port, archive).status_code == 201

    again = _import(host.port, archive)

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "SKILL_EXISTS"
    assert "用户级" in again.json()["error"]["detail"]


def test_a_cross_layer_conflict_is_409_until_overwrite(host: SimpleNamespace) -> None:
    seeded = host.root / ".mini-harness" / "skills" / "shadow-demo"
    seeded.mkdir(parents=True)
    (seeded / "SKILL.md").write_text(
        "---\nname: shadow-demo\ndescription: 旧的项目级技能\n---\n旧\n", encoding="utf-8"
    )
    archive = _package(
        "shadow-demo",
        {"SKILL.md": "---\nname: shadow-demo\ndescription: 新的用户级技能\n---\n新\n"},
    )

    conflict = _import(host.port, archive)

    assert conflict.status_code == 409
    detail = conflict.json()["error"]["detail"]
    assert "shadow-demo" in detail and "项目级" in detail and "覆盖" in detail
    assert not (host.home / "skills" / "shadow-demo").exists()

    replaced = _import(host.port, archive, overwrite=True)

    assert replaced.status_code == 201, replaced.text
    assert replaced.json()["skill"]["layer"] == "user"
    assert not seeded.exists()
    listed = [item for item in _list_skills(host.port) if item["name"] == "shadow-demo"]
    assert len(listed) == 1
    assert listed[0]["layer"] == "user"


def test_the_bundled_skill_cannot_be_overwritten(host: SimpleNamespace) -> None:
    archive = _package(
        "skill-creator",
        {"SKILL.md": "---\nname: skill-creator\ndescription: 冒名顶替\n---\n正文\n"},
    )

    response = _import(host.port, archive, overwrite=True)

    assert response.status_code == 409
    assert "内置" in response.json()["error"]["detail"]


def test_three_invalid_packages_are_rejected_with_actionable_text(host: SimpleNamespace) -> None:
    cases = {
        "no-skill-md": _package("no-skill-md", {"notes.txt": "hello\n"}),
        "bad-frontmatter": _package("bad-frontmatter", {"SKILL.md": "# 标题\n\n正文\n"}),
        "bad-name": _package(
            "bad-name", {"SKILL.md": "---\nname: Bad Name\ndescription: d\n---\n正文\n"}
        ),
    }

    for name, archive in cases.items():
        response = _import(host.port, archive)
        detail = response.json()["error"]["detail"]
        assert response.status_code == 400, (name, response.text)
        assert "INVALID_ARGUMENT" not in detail
        assert "SKILL_" not in detail
        assert not (host.home / "skills" / name).exists(), name

    missing = _import(host.port, cases["no-skill-md"]).json()["error"]["detail"]
    assert "SKILL.md" in missing and "第一层" in missing
    frontmatter = _import(host.port, cases["bad-frontmatter"]).json()["error"]["detail"]
    assert "frontmatter" in frontmatter and "第一行" in frontmatter
    bad_name = _import(host.port, cases["bad-name"]).json()["error"]["detail"]
    assert "小写" in bad_name


def test_a_path_escaping_archive_is_rejected(host: SimpleNamespace) -> None:
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("evil/SKILL.md", "---\nname: evil\ndescription: d\n---\n")
        bundle.writestr("evil/../../escaped.txt", "outside\n")

    response = _import(host.port, archive.getvalue())

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
    assert not (host.home / "escaped.txt").exists()
    assert not (host.home / "skills" / "evil").exists()


def test_a_non_zip_payload_is_400(host: SimpleNamespace) -> None:
    response = _import(host.port, b"hello\n")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
    assert "zip" in response.json()["error"]["detail"]


def test_an_unknown_layer_is_400(host: SimpleNamespace) -> None:
    archive = _package("layer-demo", {"SKILL.md": "---\nname: layer-demo\ndescription: d\n---\n"})

    response = _import(host.port, archive, layer="global")

    assert response.status_code == 400
    assert "user 或 project" in response.json()["error"]["detail"]


def test_an_oversized_payload_is_413(host: SimpleNamespace) -> None:
    response = _import(host.port, b"x" * (8 * 1024 * 1024 + 1))

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "SKILL_TOO_LARGE"


def _archive(entries: list[tuple[str, bytes]]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for name, payload in entries:
            bundle.writestr(name, payload)
    return buffer.getvalue()


def test_archive_guards_reject_empty_symlink_and_oversized() -> None:
    from mini_harness.cli.host import _archive_files, _ImportRejected

    with pytest.raises(_ImportRejected, match="空的"):
        _archive_files(_archive([]))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        info = zipfile.ZipInfo("demo/link")
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        bundle.writestr(info, "")
    with pytest.raises(_ImportRejected, match="符号链接"):
        _archive_files(buffer.getvalue())

    too_many = _archive([(f"demo/file-{index}.txt", b"x") for index in range(201)])
    with pytest.raises(_ImportRejected, match="文件数超过"):
        _archive_files(too_many)

    too_big = _archive([("demo/SKILL.md", b"x" * (4 * 1024 * 1024 + 1))])
    with pytest.raises(_ImportRejected, match="4 MiB"):
        _archive_files(too_big)

    with pytest.raises(_ImportRejected, match="kebab-case"):
        _archive_files(_archive([("Bad_Name/SKILL.md", b"---\nname: Bad_Name\n---\n")]))


def test_archive_root_shape_returns_no_name() -> None:
    from mini_harness.cli.host import _archive_files

    name, files = _archive_files(_archive([("SKILL.md", b"---\nname: demo\n---\n")]))

    assert name is None
    assert files == {Path("SKILL.md"): b"---\nname: demo\n---\n"}


def test_layer_labels_are_user_facing() -> None:
    from mini_harness.cli.host import _layer_label

    assert _layer_label("user") == "用户级"
    assert _layer_label("project") == "项目级"
    assert _layer_label("bundled") == "内置层"
    assert _layer_label("preset:abc") == "其它层"


def _seed_copy(directory: Path, name: str, description: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n正文\n", encoding="utf-8"
    )


@pytest.fixture()
def isolated_host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    """独立宿主（自己的 workspace 与 HOME）：允许把目标路径占成文件构造写失败。

    模块级 `host` 的 workspace 里已经有别的用例依赖的技能目录，占位会互相污染，
    所以这两条回滚判据各起一个只属于自己的宿主。
    """
    root = tmp_path / "ws"
    home = tmp_path / "home"
    (root / "sessions").mkdir(parents=True)
    home.mkdir(parents=True)
    monkeypatch.setenv("MINIHNS_HOME", str(home))
    port = _free_port()
    process = _start_host(root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"))
    try:
        _wait_for_health(port)
        yield SimpleNamespace(root=root, home=home, port=port)
    finally:
        _stop(process)


def test_a_failed_write_keeps_every_existing_copy(isolated_host: SimpleNamespace) -> None:
    """P2：目标层的父路径建不出来时，两层旧副本、原位置与列表计数都不变。

    失败用「把 `.mini-harness` 占成普通文件」构造，不依赖权限位（Windows 上
    `chmod 0o555` 不阻止建文件，靠它制造失败会让判据在 Windows 静默变成 201）。
    """
    name = "atomic-demo"
    user_dir = isolated_host.home / "skills" / name
    shared_dir = isolated_host.root / ".minihns" / "skills" / name
    _seed_copy(user_dir, name, "用户级旧版")
    _seed_copy(shared_dir, name, "项目共享层旧版")
    (isolated_host.root / ".mini-harness").write_text("occupied\n", encoding="utf-8")
    archive = _package(name, {"SKILL.md": f"---\nname: {name}\ndescription: 新版\n---\n新\n"})

    response = _import(isolated_host.port, archive, layer="project", overwrite=True)

    assert response.status_code == 500
    assert "旧版" in (user_dir / "SKILL.md").read_text(encoding="utf-8")
    assert "旧版" in (shared_dir / "SKILL.md").read_text(encoding="utf-8")
    assert not list(user_dir.parent.glob(f"{name}.tmp-*"))
    assert not list(user_dir.parent.glob(".skill-import-backup-*"))
    assert not list(shared_dir.parent.glob(".skill-import-backup-*"))
    listed = [item for item in _list_skills(isolated_host.port) if item["name"] == name]
    assert len(listed) == 1


def test_a_failed_replace_restores_the_overwritten_target(isolated_host: SimpleNamespace) -> None:
    """覆盖时先挪旧副本；最后的替换失败必须逐份还原，不能只剩临时目录。"""
    name = "rollback-demo"
    user_dir = isolated_host.home / "skills" / name
    shared_dir = isolated_host.root / ".minihns" / "skills" / name
    _seed_copy(user_dir, name, "用户级旧版")
    _seed_copy(shared_dir, name, "项目共享层旧版")
    target_parent = isolated_host.root / ".mini-harness" / "skills"
    target_parent.mkdir(parents=True)
    # 目标路径占成普通文件并保持打开：POSIX 上目录替换文件报 ENOTDIR，
    # Windows 上打开的目标文件带共享冲突，最后的 os.replace 同样失败。
    blocker = target_parent / name
    blocker.write_text("blocker\n", encoding="utf-8")
    archive = _package(name, {"SKILL.md": f"---\nname: {name}\ndescription: 新版\n---\n新\n"})

    with blocker.open("rb"):
        response = _import(isolated_host.port, archive, layer="project", overwrite=True)

    assert response.status_code == 500
    assert "旧版" in (user_dir / "SKILL.md").read_text(encoding="utf-8")
    assert "旧版" in (shared_dir / "SKILL.md").read_text(encoding="utf-8")
    assert (target_parent / name).read_text(encoding="utf-8") == "blocker\n"
    assert not list(target_parent.glob(f"{name}.tmp-*"))
    assert not list(target_parent.glob(".skill-import-backup-*"))
    assert not list(user_dir.parent.glob(".skill-import-backup-*"))
    assert not list(shared_dir.parent.glob(".skill-import-backup-*"))
    listed = [item for item in _list_skills(isolated_host.port) if item["name"] == name]
    assert len(listed) == 1
