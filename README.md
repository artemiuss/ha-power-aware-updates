# Power-Aware Updates

[Project catalog](https://artemiuss.github.io/ha-power-suite/) · [Installation diagnostics](https://github.com/artemiuss/ha-power-suite/blob/main/docs/diagnostics.md)

Check for updates at a chosen time while accounting for unstable grid power, backup status and optional appliance activity. This blueprint starts in **notification-only mode**.

[![CI](https://github.com/artemiuss/ha-power-aware-updates/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/artemiuss/ha-power-aware-updates/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/artemiuss/ha-power-aware-updates)](https://github.com/artemiuss/ha-power-aware-updates/releases/latest)

[Download the latest release](https://github.com/artemiuss/ha-power-aware-updates/releases/latest) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)

![Power-Aware Updates with simulated readings](docs/preview.png)

## Missed checks

In the automation editor open **Missed checks**. Set 0–6 extra readiness checks and a delay of 5–120 minutes. The defaults keep one check at the scheduled time and logging off. Enable **Record skipped checks in Activity** for a per-target reason, attempt number and retry decision. Only scheduled days and weeks are evaluated.

Each retry reads the current grid, battery, backup, activity and update states. A new calendar day, changed version, invalid assignments, missing update or installation already in progress ends the run. A successful check ends the loop after one notification or one installation request. Failed installations are never retried automatically. Restarting Home Assistant cancels outstanding delays.

## Check before enabling

When creating a rule, turn on **Check only** before the first save. Select your entities, save and choose **Run actions**. Read the result in Home Assistant Notifications. Check the backup timestamp, grid and update entities, battery and power units and the optional plug pairing. Fix any problems and repeat. The report checks one rule at a time. Confirm the device assignments yourself.

While **Check only** is on, automatic triggers stay silent and device actions are skipped. Turn it off after review. Older rules keep their previous behavior by default. Explicitly incompatible units and conflicting selections block the affected actions. Missing unit metadata still requires manual verification.

## Install

[![Import blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fartemiuss%2Fha-power-aware-updates%2Fblob%2Fmain%2Fpower_updates.yaml)

Use the button to preview and import from the main branch. For a specific release use the YAML file from that release. The editor groups settings into **Check your setup**, **Update target**, **Power supply**, **Backup status**, **Schedule**, **Missed checks**, **Plug activity**, **Installation options**. Sections require Home Assistant 2024.10 or newer for this blueprint.

1. Import the raw [power_updates.yaml](power_updates.yaml) URL in Settings → Automations & scenes → Blueprints or copy it into `config/blueprints/automation/artemiuss/` and reload automations.
2. Create one automation per update entity. Choose a day, local time and optionally even or odd ISO weeks. Stagger updates, especially if a restart is expected.
3. Map both binary sensors, grid voltage in volts, charge in percent, the last successful automatic backup timestamp and backup manager. For a smart plug also select its switch. The optional idle power sensor must belong to that switch.
4. Paste [card.yaml](card.yaml) into a Manual card after substituting your entity IDs. If you change the default limits, change them in the note at the top of the card too. Keep the empty Markdown card at the end. It stays hidden and makes Home Assistant load the note. Inspect the automation trace and a successful notification before deciding whether to enable installs. Disable any overlapping update schedules.

The card shows its text through Home Assistant's own Markdown element inside an entities card. This arrangement is not a documented feature. If a future version shows an error in its place, remove the first entity from the card.

## What blocks an update

- No available update, a busy update entity or less than the configured waiting period since its state or attributes changed. The 72 hour default measures entity stability. It cannot determine the actual release date and may reset after restart.
- Grid or inverter link on for less than 30 minutes, voltage outside the open interval 190–260 V, or a voltage report at least two minutes old. These defaults target a 230 V system.
- Charge at or below 50%, a busy backup manager or an automatic backup timestamp outside the last 12 hours.
- A selected plug that has not been off for five minutes. If you explicitly add an idle meter, a powered plug can also qualify below 10 W with a fresh report. Omit this option on equipment that must be off.

Enable pre-install backup only for targets that support it. When an install runs, a follow-up notification checks for an unresolved update after 20 minutes. Restarting Home Assistant interrupts that delay. Keep independent follow-up checks for Core and OS. The blueprint does not roll back firmware or enforce a release channel. Test with automatic installation disabled.

## Upgrade and rollback

Version 0.3 groups the editor fields. Version 0.4 adds optional setup checks and rejects conflicting assignments. All previous input IDs and defaults remain available. Keep the original blueprint path so existing automations still find it.

Save the current blueprint and automation YAML. Disable the affected schedules while updating. Replace the blueprint at its existing path and reload automations. Check each target, local schedule and install option. Verify a notification-only run before enabling installation. To revert, restore both files and reload automations. This only reverts automation logic. It cannot reverse an installed update.

## Verification

CI checks week and day selection, the 72-hour wait, backup age, load freshness, grid status and notification-only behavior. See [local test instructions](CONTRIBUTING.md) and [private security reporting](SECURITY.md).

## Home Assistant Power

[Battery Tray](https://github.com/artemiuss/ha-battery-tray) · [Battery Forecast](https://github.com/artemiuss/ha-battery-forecast) · [Grid Load Manager](https://github.com/artemiuss/ha-grid-load-manager) · **Power-Aware Updates** · [Plug Monitoring](https://github.com/artemiuss/ha-plug-monitoring)

[Browse the collection](https://github.com/search?q=user%3Aartemiuss+topic%3Aha-power-suite&type=repositories)
