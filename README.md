# FP400

**Aqara FP400 live positions, zones, radar and floorplan cards in Home Assistant.**

The Home Assistant integration is the entry point. A separate **FP400 Controller** service supplies the additional Matter connection. Your existing Matter server and pairings stay in place. This is an independent MIT-licensed fork of [RAR/ha-aqara-fp400](https://github.com/RAR/ha-aqara-fp400), not an official Aqara product.

> **Isolated setup beta, not a stable replacement.** This branch starts from release 1.4.1 and deliberately excludes the later unpublished card experiments. Do not use it to overwrite a working installation before the migration and hardware acceptance in [PRUEFSTAND.md](PRUEFSTAND.md) are complete. The controller source is available separately; Docker Compose builds it locally, without requiring a published registry image. This integration beta is not offered as the normal stable update yet.

![FP400 radar with a real seated-person test](docs/images/04-radar-sitztest-echt.jpg)

## Install

1. Install **FP400** as an integration through HACS (HA 2026.10 and earlier) or the built-in Marketplace (HA 2026.11+). The repository address remains `ckundel2008/fp400-card`. Restart HA after installing integration files.
2. Open **Settings → Devices & services → Add integration → FP400**. Keep the FP400 already paired through HA's regular Matter integration.
3. Follow the guided setup. Home Assistant OS uses the separate [FP400 Controller app repository](https://github.com/ckundel2008/fp400-controller). Linux HA Container uses the same controller with a [Docker Compose setup](https://github.com/ckundel2008/fp400-controller/blob/main/compose.yaml) on the same host. Do not install both controller variants.
4. Select the existing FP400. Reuse a working additional pairing, or explicitly permit the assistant to create one. Do not delete the original Matter device.
5. Add **FP400 Radar** or **FP400 Grundriss** through the dashboard's card picker and choose entities from the same device.

[Deutsche Schritt-für-Schritt-Anleitung](ANLEITUNG.md) · [English guide](docs/setup-en.md) · [Existing installations and migration](docs/migration.md) · [Architecture](docs/setup-architecture.md)

## What each part does

| Part | Purpose | Updates |
| --- | --- | --- |
| FP400 integration, this repository | Setup, entities, radar/floorplan cards and zone actions | HACS / Marketplace |
| FP400 Controller, separate repository | Persistent additional Matter fabric and live connection | HA Apps, or a pinned Docker image |

The app never installs integration files. A healthy existing controller is reused; migration is not triggered by an ordinary integration update. No YAML or ZIP upload is needed for the intended HA OS installation. The Docker path requires a Linux host with IPv6/multicast connectivity and Compose administration. Remote controllers and Docker Desktop are outside this beta's supported scope.

## Existing users

Keep the current app running for an integration-only update. Moving to the new controller repository changes its Supervisor identity and therefore requires a verified export/import. Follow [the migration guide](docs/migration.md); the old app must remain installed but stopped until the new connection is accepted. Never start both controllers on port 5581.

## Features and limits

- Radar and floorplan visual editors, zones, region settings, central zone names and live target positions.
- Existing entity/device identities and automations are preserved. The integration domain remains `aqara_fp400`; do not install this fork and the original as competing managers of the same directory.
- This beta sets up one additional FP400 controller pairing. Do not interpret multiple selectable existing FP400 devices as support for commissioning several devices into this controller yet.
- No dog/baby classification or shared person identities across sensors. Older seated/walking tests do not constitute acceptance of the new setup flow.

## Development

Python 3.13 and Node 22+ are required. Run `python3.13 tools/build_package.py`, `node --test tests/*.test.mjs`, and the four Python test scripts listed in `.github/workflows/checks.yml`. The package contains only the integration and public documentation. Controller and transition-app suites live in their respective projects. Beta CI uploads artifacts; it does not publish or promote a stable release.

[HACS admission #12425](https://github.com/hacs/default/pull/12425) was merged on 4 November 2026. This is catalog admission, not an endorsement or a hardware acceptance of this beta. [License](LICENSE) · [Attribution](THIRD-PARTY.md)
