"""Static checks for the Home Assistant custom integration."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
COMPONENT = ROOT / "custom_components" / "auto_manager"


def _read(name: str) -> str:
    return (COMPONENT / name).read_text(encoding="utf-8")


def test_manifest_is_valid() -> None:
    manifest = json.loads(_read("manifest.json"))

    assert manifest["domain"] == "auto_manager"
    assert manifest["config_flow"] is True
    assert manifest["integration_type"] == "hub"
    assert manifest["iot_class"] == "local_polling"
    assert manifest["version"]
    assert manifest["requirements"] == []


def test_service_definitions_match_code() -> None:
    const = _read("const.py")
    service_names = set(re.findall(r'^SERVICE_[A-Z_]+: Final = "([a-z_]+)"$', const, re.MULTILINE))
    services_yaml = yaml.safe_load(_read("services.yaml"))

    assert service_names
    assert set(services_yaml) == service_names
    for name, definition in services_yaml.items():
        assert definition["name"]
        assert "description" in definition, name


def test_entities_have_translations() -> None:
    translation_keys: set[str] = set()
    for filename in ("sensor.py", "binary_sensor.py", "button.py"):
        source = _read(filename)
        translation_keys.update(re.findall(r'translation_key="([a-z0-9_]+)"', source))
        translation_keys.update(re.findall(r'_attr_translation_key = "([a-z0-9_]+)"', source))

    assert translation_keys

    strings = json.loads(_read("strings.json"))
    ru = json.loads(_read("translations/ru.json"))
    en = json.loads(_read("translations/en.json"))

    for key in ("sensor", "binary_sensor", "button"):
        assert key in ru["entity"]
        assert key in en["entity"]

    for key in translation_keys:
        found = any(
            key in document["entity"][platform]
            for document in (ru, en)
            for platform in ("sensor", "binary_sensor", "button")
        )
        assert found, f"missing translation for {key}"

    assert strings["config"]["step"]["user"]
    assert ru["config"]["step"]["user"]
    assert en["config"]["step"]["user"]


def test_events_are_declared_and_fired() -> None:
    const = _read("const.py")
    events = set(re.findall(r"^(EVENT_[A-Z_]+): Final =", const, re.MULTILINE))
    init = _read("__init__.py")
    coordinator = _read("coordinator.py")
    button = _read("button.py")

    assert events
    for event in events:
        assert event in init or event in coordinator or event in button, event


def test_platforms_and_files_exist() -> None:
    const = _read("const.py")
    assert 'PLATFORMS: Final = ["sensor", "binary_sensor", "button"]' in const
    for filename in (
        "config_flow.py",
        "coordinator.py",
        "entity.py",
        "diagnostics.py",
        "services.yaml",
    ):
        assert (COMPONENT / filename).is_file()


def test_dashboard_has_required_views() -> None:
    dashboard = yaml.safe_load(
        (ROOT / "dashboard" / "auto_manager_dashboard.yaml").read_text(encoding="utf-8")
    )

    paths = {view["path"] for view in dashboard["views"]}
    assert {"auto-manager", "add-record", "expenses", "reports"} <= paths
    for view in dashboard["views"]:
        assert any(card["type"] == "iframe" for card in view["cards"])
