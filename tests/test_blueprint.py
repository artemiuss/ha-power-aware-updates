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
from homeassistant.helpers.template import Template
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


def check_card(hass):
    """The card must name exactly the readings that keep the blueprint waiting."""
    card = load_yaml(str(ROOT / "card.yaml"))
    assert card["type"] == "markdown"
    grid, link = "binary_sensor.inverter_grid", "binary_sensor.inverter_connection"
    voltage, battery = "sensor.inverter_grid_l1_voltage", "sensor.inverter_battery"
    manager, backup = "sensor.backup_backup_manager_state", "sensor.backup_last_successful_automatic_backup"
    now = time.time()
    hours = lambda n: datetime.fromtimestamp(now - n * 3600, UTC).isoformat()
    good = {grid: ("on", 1801), link: ("on", 1801), voltage: (230, 0), battery: (51, 0),
            manager: ("idle", 0), backup: (hours(11.9), 0)}

    def shown(**changes):
        for key, (value, age) in (good | changes).items():
            hass.states.async_remove(key)
            if value is not None:
                hass.states.async_set(key, str(value), timestamp=now - age)
        text = Template(card["content"], hass).async_render(parse_result=False)
        assert text.count("<small>") == 1
        return text.split("\n")[0]

    assert shown() == "**Power and backup are ready**"
    power, recent = "grid power", "an automatic backup from the last 12 hours"
    volts = "a fresh voltage reading of 190–260 V"
    for change, reason in [
        ({grid: ("off", 9999)}, power), ({grid: ("unavailable", 9999)}, power), ({grid: (None, 0)}, power),
        ({grid: ("on", 1700)}, "30 minutes of stable grid power"),
        ({link: ("off", 9999)}, "the inverter link"), ({link: (None, 0)}, "the inverter link"),
        ({link: ("on", 1700)}, "30 minutes of stable inverter link"),
        ({voltage: (190, 0)}, volts), ({voltage: (260, 0)}, volts), ({voltage: (230, 130)}, volts),
        ({voltage: (None, 0)}, volts), ({battery: (50, 0)}, "charge above 50%"),
        ({battery: ("unknown", 0)}, "charge above 50%"), ({manager: ("create_backup", 0)}, "an idle backup manager"),
        ({backup: (hours(12.1), 0)}, recent), ({backup: ("unknown", 0)}, recent), ({backup: (hours(-1), 0)}, recent),
    ]:
        assert shown(**change) == "**Waiting for** " + reason, (change, shown(**change))
    # During an outage the voltage says nothing new.
    assert shown(**{grid: ("off", 60), voltage: (6, 0), battery: (47, 0), backup: (hours(22), 0)}) == \
        "**Waiting for** grid power, charge above 50%, " + recent
    print("PASS card names what updates wait for")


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
    assert set(sections) == {'setup', 'target_device', 'power_supply', 'backup_status', 'timing', 'retries', 'activity', 'installation'}
    assert set(blueprint.inputs) == set('check_only upgrade grid connection voltage battery backup_time manager weekday schedule week age retry_count retry_minutes log_skips load idle_meter install backup'.split())
    assert blueprint.inputs["install"]["default"] is False
    for section in sections.values():
        if section.get("collapsed"):
            assert all("default" in field for field in section["input"].values())
    print("PASS editor sections, stable input IDs and opt-in defaults")
    check_card(hass)
    assert blueprint.inputs["check_only"]["default"] is False
    calls = []
    reports = []

    async def report(call):
        reports.append(call.data["message"])
        calls.append("persistent_notification.create")

    hass.services.async_register("persistent_notification", "create", report)

    async def compile_rule(*, fast=False, **options):
        values = BlueprintInputs(
            blueprint, {"use_blueprint": {"input": {**INPUTS, **options}}}
        )
        values.validate()
        raw = values.async_substitute()
        if fast:
            # Only replace the wait in the simulated retry cases.
            step = raw["actions"][-1]["repeat"]["sequence"][0]["then"][0]
            assert step["delay"]["minutes"] == 5
            step["delay"] = {"milliseconds": 1}
            follow_up = raw["actions"][-1]["repeat"]["sequence"][2]["then"][0]["then"][1]
            assert follow_up["delay"] == "00:20:00"
            follow_up["delay"] = {"milliseconds": 1}
        config = await async_validate_config_item(hass, "test", raw)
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

    requests = []
    installed = None

    async def record(call):
        requests.append(dict(call.data))
        calls.append(f"{call.domain}.{call.service}")
        if installed:
            installed()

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
    # A reading taken before the plug turned on says nothing about the appliance. The value never changes here,
    # so only the report time tells the readings apart.
    powered = await compile_rule(weekday=day, load="switch.plug", idle_meter="sensor.watts",
                                 retry_minutes=5, install=True, fast=True)
    for last, turned_on, report, expected in (
        (45, 5, None, ()),  # no report since the plug turned on
        (5, 5, None, ()),  # the same moment is not after it either
        (45, 5, (500, 1), ()),
        (45, 5, (0, 1), ("update.install", notification)),
        # After a restart the switch counts as just changed, and any later report is enough.
        (20, 20, (0, 10), ("update.install", notification)),
    ):
        for key in ("switch.plug", "sensor.watts"):
            hass.states.async_remove(key)
        moment = time.time()
        hass.states.async_set("switch.plug", "off", timestamp=moment - 900)
        hass.states.async_set("sensor.watts", "0", timestamp=moment - last)
        hass.states.async_set("switch.plug", "on", timestamp=moment - turned_on)
        if report:
            hass.states.async_set("sensor.watts", str(report[0]), timestamp=moment - report[1])
        await expect(powered, f"power read {last} s ago, plug on for {turned_on} s, then {report}", *expected)
    hass.states.async_remove("sensor.watts")
    await expect(powered, "missing power meter")
    set_state("upgrade", "off")
    await expect(rule, "no update available")
    set_state("upgrade", "on")
    await expect(rule, "waiting period after update appears")

    assert blueprint.inputs["retry_count"]["default"] == 0
    assert blueprint.inputs["log_skips"]["default"] is False
    logs = []
    recovery = None

    async def log(call):
        print("ACTIVITY", call.data["message"])
        logs.append(call.data["message"])
        calls.append("log")
        if recovery:
            recovery()

    hass.services.async_register("logbook", "log", log)
    single = await compile_rule(weekday=day, log_skips=True)
    await expect(single, "record stability skip", "log")
    assert "stability" in logs[-1]
    set_state("upgrade", "off")
    await expect(single, "record missing update", "log")
    assert "No available update" in logs[-1]
    set_state("upgrade", "on", age=73 * 3600, attrs={"latest_version":"1.1"})
    set_state("battery", 30)
    retry = await compile_rule(weekday=day, retry_count=2, retry_minutes=5, log_skips=True, fast=True)
    # The daily boundary is a deliberate limit even for accelerated tests.
    if (now + timedelta(minutes=5)).date() == today:
        await expect(retry, "bounded retries", "log", "log", "log")
        assert "Battery too low" in logs[-1] and "No more" in logs[-1]
        recovery = lambda: set_state("battery", 80)
        await expect(retry, "one notification after recovery", "log", notification)
        await expect(retry, "success cancels remaining attempts", notification)
        install_once = await compile_rule(weekday=day, retry_count=2, retry_minutes=5,
                                          install=True, backup=True, log_skips=True, fast=True)
        await expect(install_once, "one simulated install even if unconfirmed", "update.install", notification)
        set_state("battery", 30)
        recovery = lambda: set_state("upgrade", "on", attrs={"latest_version":"1.2"})
        await expect(retry, "changed target stops retry", "log", "log")
        assert "version changed" in logs[-1]
    else:
        await expect(retry, "no retry across midnight", "log")
    recovery = None
    set_state("battery", 80)
    set_state("upgrade", "off")
    set_state("upgrade", "on", age=73 * 3600, attrs={"in_progress": True})
    await expect(retry, "busy updater cannot be retried", "log")
    assert "already in progress" in logs[-1]
    set_state("upgrade", "off")
    set_state("upgrade", "on", age=73 * 3600)
    for value in (101, -1, "nan", "unavailable"):
        set_state("battery", value)
        await expect(single, f"invalid charge {value}", "log")
        assert "Battery" in logs[-1]
    set_state("battery", 80)
    for value in (190, 260, "unavailable", "nan"):
        set_state("voltage", value)
        await expect(single, f"invalid voltage {value}", "log")
        assert "Voltage" in logs[-1]
    set_state("voltage", 232)
    set_state("backup_time", (now + timedelta(hours=1)).isoformat())
    await expect(single, "future backup cannot satisfy readiness", "log")
    set_state("backup_time", (now - timedelta(hours=1)).isoformat())
    for backup in (True, False):
        install = await compile_rule(weekday=day, retry_count=2, retry_minutes=5,
                                     install=True, backup=backup, fast=True)
        requests.clear()
        await expect(install, f"single simulated installation with backup={backup}", "update.install", notification)
        assert len(requests) == 1 and requests[0].get("backup", False) is backup
    # The follow-up asks about the version requested by this run, not about a later one.
    follow_up = await compile_rule(weekday=day, retry_minutes=5, install=True, fast=True)
    newer = {"installed_version": "1.1", "latest_version": "1.2", "in_progress": False}
    firmware = "20230913-112003/v1.14.0-gcb84623"
    for label, before, state, after, confirmed in (
        ("requested version, next one available", ("1.0", "1.1"), "on", newer, True),
        ("requested version, next one installing", ("1.0", "1.1"), "on", newer | {"in_progress": True}, True),
        ("no update left", ("1.0", "1.1"), "off", {"installed_version": "1.1", "latest_version": "1.1"}, True),
        ("newer than requested", ("1.9", "1.10"), "on", {"installed_version": "1.11", "latest_version": "1.12"}, True),
        ("requested version that cannot be compared", ("old", firmware), "on",
         {"installed_version": firmware, "latest_version": "new"}, True),
        ("old version", ("1.0", "1.1"), "on", {"installed_version": "1.0", "latest_version": "1.1"}, False),
        ("old version, next one available", ("1.0", "1.1"), "on", newer | {"installed_version": "1.0"}, False),
        ("old version, still installing", ("1.0", "1.1"), "on",
         {"installed_version": "1.0", "latest_version": "1.1", "in_progress": True}, False),
        ("older than requested", ("1.8", "1.10"), "on", {"installed_version": "1.9", "latest_version": "1.10"}, False),
        ("1.1 is not 1.10", ("1.0", "1.10"), "on", {"installed_version": "1.1", "latest_version": "1.10"}, False),
        ("other version that cannot be compared", ("old", firmware), "on",
         {"installed_version": "other", "latest_version": firmware}, False),
        ("version unchanged though it compares as newer", ("2.0", "1.1"), "on",
         {"installed_version": "2.0", "latest_version": "1.2"}, False),
        ("unavailable entity", ("1.0", "1.1"), "unavailable", {}, False),
        ("unknown state without versions", ("1.0", "1.1"), "unknown",
         {"installed_version": None, "latest_version": None}, False),
        ("no version attributes at all", None, "on", {}, False),
        ("removed entity", ("1.0", "1.1"), None, {}, False),
    ):
        set_state("upgrade", "off")
        set_state("upgrade", "on", age=73 * 3600,
                  attrs=dict(zip(("installed_version", "latest_version"), before)) if before else None)
        installed = lambda: set_state("upgrade", state, attrs=after) if state else hass.states.async_remove(INPUTS["upgrade"])
        await expect(follow_up, f"follow-up with {label}", "update.install", *([] if confirmed else [notification]))
        assert confirmed or "has not confirmed completion" in reports[-1]
    await hass.async_stop(force=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(run(directory))
