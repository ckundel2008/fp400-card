# FP400 guided setup (beta)

This beta separates the integration from its permanent controller. Install the integration through HACS/Marketplace; install the controller through HA Apps or Linux Docker. Do not replace a working setup until the acceptance checklist in `PRUEFSTAND.md` is complete.

## Home Assistant OS

1. Make a complete backup, including your existing controller app. Keep your FP400 in HA's regular Matter integration.
2. Install FP400 through HACS/Marketplace and restart HA. Open Settings → Devices & services → Add integration → FP400. Existing entries use Configure instead.
3. Choose HA OS. A working controller is reused. Otherwise follow the repository link to `https://github.com/ckundel2008/fp400-controller`, then return to the assistant. Explicitly confirm installing/starting the controller app.
4. Select your existing FP400. Additional pairing is an explicit action; the integration opens a window of at most 300 seconds. Never reset/remove the original device. A timeout with an uncertain result is not permission to repeatedly commission it.
5. After verification, add FP400 Radar or FP400 Grundriss using the dashboard card picker. Select entities belonging to the same device. Keep the controller running and included in backups.

## Linux HA Container

Use the controller repository's Compose template on the same Linux host as HA. Both containers need host networking with working IPv6/multicast. Back up the persistent controller volume. Pin the tested image tag; the template's planned beta tag is not evidence of an already published image. Build locally if no accepted image is available. There is no standalone web wizard in Docker.

In HA's guided setup choose Docker, then select the existing FP400 and explicitly start additional pairing if needed. Communication stays at `ws://127.0.0.1:5581/ws`; do not expose it to the internet. Docker Desktop, remote controllers and bridge networking are outside this beta's supported scope.

## Updates and migration

Integration/card updates come from HACS/Marketplace. Controller updates come from HA Apps or a deliberately changed Docker tag. The controller never overwrites integration files. An integration update does not require controller migration. See [migration](migration.md) before changing the controller's repository; retain the old app, stopped, until the new connection is accepted.

Never post sharing codes, Matter keys, tokens or household floorplans in public issues.
