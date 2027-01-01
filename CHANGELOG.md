# Changelog

## v0.8.1

- Wait for a power reading received after the plug turned on before treating its appliance as idle. A 0 W reading from before that no longer allows an update.
- Do not warn about an unconfirmed installation when the requested version is installed and the next one is already available.

[Compare with v0.8.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.8.0...v0.8.1)

## v0.8.0

- Replace the six readings on the example card with one line: ready, or what updates are waiting for. It is now a standard Markdown card. The blueprint is unchanged. Paste the new [card.yaml](card.yaml) and keep your entity IDs.

[Compare with v0.7.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.7.0...v0.8.0)

## v0.7.0

- Explain in small print on the example card what the readings are for and which default limits they must meet. The blueprint is unchanged.

[Compare with v0.6.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.6.0...v0.7.0)

## v0.6.0

- Expand tests for invalid readings, update progress, future backups and one-shot requests with and without a backup.
- Link to the [collection site](https://artemiuss.github.io/ha-power-suite/).
- Configure weekly Dependabot checks for the repository workflows.

[Compare with v0.5.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.5.0...v0.6.0)

## v0.5.0

- Retry temporary readiness failures within the original day with bounded delays.
- Record optional skip reasons and retry decisions in Home Assistant Activity.
- Keep installation requests single-shot and stop retries on version changes.

[Compare with v0.4.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.4.0...v0.5.0)

## v0.4.0

- Run a setup check from the automation editor without operating devices.
- Check the backup timestamp, grid and update entities, battery and power units and the optional plug pairing.
- Exercise manual checks, silent scheduled triggers and invalid assignments in CI.

[Compare with v0.3.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.3.0...v0.4.0)

## v0.3.0

- Import from the README and configure the automation in grouped Home Assistant editor sections.
- Keep all existing input IDs, defaults and automation behavior.
- Test section visibility and opt-in defaults alongside the existing simulated device tests.

[Compare with v0.2.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.2.0...v0.3.0)

## v0.2.0

- Run checks against Home Assistant Core 2026.11.3 and 2026.12.3.
- Test week and day selection, the 72-hour wait, backup age, load freshness, grid status and notification-only behavior.
- Publish tested assets with SHA-256 checksums when a version tag passes CI.
- Document upgrades, rollback, contributions and private security reporting.

The packaged files match v0.1.0 byte for byte. Existing installations can keep their current configuration.

[Compare with v0.1.0](https://github.com/artemiuss/ha-power-aware-updates/compare/v0.1.0...v0.2.0)

## v0.1.0

Scheduled checks for grid, battery, backup and load conditions with notification-only defaults.

[Initial release](https://github.com/artemiuss/ha-power-aware-updates/releases/tag/v0.1.0)
