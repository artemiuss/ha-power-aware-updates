"""Run the published blueprint through Home Assistant without physical devices."""

import asyncio
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from homeassistant import bootstrap, config_entries, loader
from homeassistant.components.automation.config import (
    AUTOMATION_BLUEPRINT_SCHEMA,
    async_validate_config_item,
)
from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.script import Script
from homeassistant.util.yaml import load_yaml

ROOT = Path(__file__).resolve().parents[1]
FILENAME = "power_updates.yaml"
INPUTS = {
    "grid": "binary_sensor.grid",
    "connection": "binary_sensor.connected",
    "voltage": "sensor.voltage",
    "upgrade": "update.example",
    "backup_time": "sensor.last_backup",
    "manager": "sensor.manager",
    "battery": "sensor.battery",
}


async def run(directory):
    hass = HomeAssistant(directory)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    source = load_yaml(str(ROOT / FILENAME))
    blueprint = Blueprint(
        source, expected_domain="automation", schema=AUTOMATION_BLUEPRINT_SCHEMA
    )
    assert not blueprint.validate()
    sections = source["blueprint"]["input"]
    assert set(sections) == {'setup', 'target_device', 'power_supply', 'backup_status', 'timing', 'activity', 'installation'}
    assert set(blueprint.inputs) == set('check_only upgrade grid connection voltage battery backup_time manager weekday schedule week age load idle_meter install backup'.split())
    assert blueprint.inputs["install"]["default"] is False
    for section in sections.values():
        if section.get("collapsed"):
            assert all("default" in field for field in section["input"].values())
    print("PASS editor sections, stable input IDs and opt-in defaults")
    assert load_yaml(str(ROOT / "card.yaml"))["show_header_toggle"] is False
    assert blueprint.inputs["check_only"]["default"] is False
    calls = []
    reports = []

    async def report(call):
        reports.append(call.data["message"])
        calls.append("persistent_notification.create")

    hass.services.async_register("persistent_notification", "create", report)

    async def compile_rule(**options):
        values = BlueprintInputs(
            blueprint, {"use_blueprint": {"input": {**INPUTS, **options}}}
        )
        values.validate()
        config = await async_validate_config_item(hass, "test", values.async_substitute())
        assert config["triggers"]
        return Script(
            hass, config["actions"], "test", "automation", variables=config["variables"]
        )

    def set_state(key, value, age=0, attrs=None):
        hass.states.async_set(
            INPUTS.get(key, key), str(value), attrs, timestamp=time.time() - age
        )

    async def expect(rule, label, *expected, variables=None):
        calls.clear()
        await asyncio.wait_for(rule.async_run(variables or {}, Context()), timeout=5)
        assert calls == list(expected), (label, calls, expected)
        print("PASS", label)

    async def record(call):
        calls.append(f"{call.domain}.{call.service}")

    hass.services.async_register("update", "install", record)
    assert blueprint.inputs["install"]["default"] is False
    assert blueprint.inputs["age"]["default"] == 72
    now = datetime.now(UTC)
    today = now.date()
    days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    day = days[today.weekday()]
    wrong_week = "even" if today.isocalendar().week % 2 else "odd"
    rule = await compile_rule(weekday=day)
    notification = "persistent_notification.create"
    set_state("upgrade", "on", age=73 * 3600)
    set_state("grid", "on", age=1900)
    set_state("connection", "on", age=1900)
    set_state("battery", 76)
    set_state("voltage", 230)
    set_state("manager", "idle")
    set_state("backup_time", (now - timedelta(seconds=3600)).isoformat())
    check = await compile_rule(check_only=True, weekday=day, install=True)
    await expect(check, "safe setup with install requested", notification)
    assert "Inputs look valid" in reports[-1]
    await expect(check, "scheduled check remains silent", variables={"trigger": {"platform": "time"}})
    await expect(await compile_rule(check_only=True, idle_meter="sensor.idle"), "unpaired idle meter report", notification)
    assert "Choose a switch" in reports[-1]
    await expect(await compile_rule(weekday=day, idle_meter="sensor.idle"), "orphan meter blocked")
    await expect(await compile_rule(weekday=day, connection=INPUTS["grid"]), "duplicate grid assignment")
    set_state("battery", 76, attrs={"unit_of_measurement": "V"})
    await expect(rule, "wrong charge units")
    set_state("battery", 76, attrs={"unit_of_measurement": "%"})
    await expect(rule, "ready, notification only", notification)
    await expect(await compile_rule(weekday=days[today.weekday() - 1]), "wrong day")
    await expect(await compile_rule(weekday=day, week=wrong_week), "wrong ISO week")
    for key, bad, good, age in (
        ("battery", 50, 76, 0),
        ("battery", "unknown", 76, 0),
        ("manager", "busy", "idle", 0),
        ("backup_time", "unknown", (now - timedelta(seconds=60)).isoformat(), 0),
        ("backup_time", (now - timedelta(seconds=43205)).isoformat(), (now - timedelta(seconds=60)).isoformat(), 0),
        ("voltage", 190, 230, 0),
        ("voltage", 260, 230, 0),
        ("connection", "off", "on", 1900),
        ("grid", "off", "on", 1900),
    ):
        set_state(key, bad)
        await expect(rule, f"blocked by {key} = {bad}")
        set_state(key, good, age=age)
    set_state("voltage", 231, age=125)
    await expect(rule, "stale voltage")
    set_state("voltage", 232)
    plug = await compile_rule(weekday=day, load="switch.plug", idle_meter="sensor.watts")
    set_state("switch.plug", "on")
    set_state("sensor.watts", 10)
    await expect(plug, "active load")
    set_state("sensor.watts", 4, age=125)
    await expect(plug, "stale power")
    set_state("sensor.watts", 3)
    await expect(plug, "fresh idle reading", notification)
    set_state("upgrade", "off")
    await expect(rule, "no update available")
    set_state("upgrade", "on")
    await expect(rule, "waiting period after update appears")

    await hass.async_stop(force=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(run(directory))
