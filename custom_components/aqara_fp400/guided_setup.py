"""Bounded commissioning of an already paired FP400 to its local controller."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib

from homeassistant.components.matter.helpers import get_matter

from .const import PRODUCT_ID_FP400, VENDOR_ID
from .separate_controller import connect_controller

URL = "ws://127.0.0.1:5581/ws"
UNCERTAIN = "aqara_fp400_commission_uncertain"
REPOSITORY = "https://github.com/ckundel2008/fp400-controller"


async def async_has_pending_commission(hass):
    """Treat unreadable or malformed stored state as uncertain."""
    from homeassistant.helpers.storage import Store
    try:
        saved = await Store(hass, 1, "aqara_fp400_commission").async_load()
        return saved is not None and (not isinstance(saved, dict) or saved.get("uncertain") is not False)
    except Exception:
        return True


async def async_recovery_check(hass, *, stopped):
    """Record observed offline state, then require explicit fresh empty check."""
    from homeassistant.helpers.storage import Store
    lock = hass.data.setdefault("aqara_fp400_commission_lock", asyncio.Lock())
    async with lock:
        store = Store(hass, 1, "aqara_fp400_commission")
        client = listener = None
        try:
            saved = await store.async_load()
            if not isinstance(saved, dict) or saved.get("uncertain") is not True:
                return "pairing_uncertain"
            if stopped:
                try:
                    async with asyncio.timeout(5):
                        _, writer = await asyncio.open_connection("127.0.0.1", 5581)
                    writer.close()
                    await writer.wait_closed()
                    return "controller_still_running"
                except ConnectionRefusedError:
                    await store.async_save({**saved, "offline_observed": True})
                    return "success"
                except Exception:
                    return "pairing_uncertain"
            try:
                async with asyncio.timeout(20):
                    client, listener = await connect_controller(hass, URL)
            except Exception:
                return "cannot_connect"
            if saved.get("offline_observed") is not True:
                return "pairing_uncertain"
            info = client.server_info
            if (getattr(info, "fabric_id", None), getattr(info, "schema_version", None),
                getattr(info, "min_supported_schema_version", None)) != (400, 14, 11):
                return "unsupported_controller"
            async with asyncio.timeout(20):
                nodes = await client.send_command("get_nodes")
            if nodes != []:
                return "controller_not_empty"
            await store.async_save({"uncertain": False})
            return "success"
        except Exception:
            return "pairing_uncertain"
        finally:
            if listener is not None:
                listener.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await listener
            if client is not None:
                with contextlib.suppress(Exception):
                    async with asyncio.timeout(5):
                        await client.disconnect()


async def async_install_app(hass):
    """Install/start only the app belonging to the explicitly added repository."""
    try:
        from homeassistant.components.hassio import get_supervisor_client
        api = get_supervisor_client(hass)
        async with asyncio.timeout(300):
            store = (await api.store.info()).to_dict()
            repositories = [r["slug"] for r in store["repositories"]
                            if r.get("source", "").rstrip("/") == REPOSITORY]
            apps = [a for a in store["addons"] if a.get("repository") in repositories
                    and a.get("slug", "").endswith("_fp400_setup")]
            if len(apps) != 1:
                return "app_not_found"
            app = apps[0]
            slug = app["slug"]
            if not app.get("installed"):
                await api.store.install_addon(slug)
            info = await api.addons.addon_info(slug)
            state = getattr(info.state, "value", info.state)
            if state == "started":
                return "success"
            if state != "stopped":
                return "app_install_failed"
            await api.addons.start_addon(slug)
            return "success"
    except Exception:
        return "app_install_failed"


async def async_status(hass):
    """Read controller status without changing nodes or exposing fabric identifiers."""
    client = listener = None
    try:
        async with asyncio.timeout(20):
            client, listener = await connect_controller(hass, URL)
            info = client.server_info
            nodes = await client.send_command("get_nodes")
        fabric = getattr(info, "fabric_id", None)
        schema = getattr(info, "schema_version", None)
        sdk = getattr(info, "sdk_version", None)
        minimum = getattr(info, "min_supported_schema_version", None)
        # Pinned matterjs-server v1.5.2 WebSocketControllerHandler advertises
        # schema 14/minimum 11; other versions have not been verified here.
        compatibility = ("compatible" if (fabric, schema, minimum) == (400, 14, 11)
                         else "unknown")
        return {"fabric": str(fabric) if type(fabric) is int else "unknown",
                "schema": str(schema) if type(schema) is int else "unknown",
                "sdk": sdk if isinstance(sdk, str) else "unknown",
                "availability": ("unknown" if not isinstance(nodes, list) else
                                 "available" if len(nodes) == 1 and _available(nodes[0]) else "unavailable"),
                "compatibility": compatibility}
    except Exception:
        return {"fabric": "unknown", "schema": "unknown", "sdk": "unknown",
                "availability": "unreachable", "compatibility": "unknown"}
    finally:
        if listener is not None:
            listener.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await listener
        if client is not None:
            with contextlib.suppress(Exception):
                async with asyncio.timeout(5):
                    await client.disconnect()


def _attrs(node):
    return node.get("attributes", {}) if isinstance(node, dict) else node.node_data.attributes


def _same(node, serial):
    attrs = _attrs(node)
    return (attrs.get("0/40/2") == VENDOR_ID and attrs.get("0/40/4") == PRODUCT_ID_FP400
            and attrs.get("0/40/15") == serial)


def _available(node):
    return node.get("available") is True if isinstance(node, dict) else node.node_data.available


def select_discovered(parsed, discovered):
    """Require one advertisement for the generated code, including non-FP400 devices."""
    if not isinstance(parsed, dict) or not isinstance(discovered, list):
        raise ValueError("unsupported_controller")
    if parsed.get("type") == "qr":
        payloads = parsed.get("payloads")
        if not isinstance(payloads, list) or len(payloads) != 1:
            raise ValueError("invalid_code")
        payload = payloads[0]
    elif parsed.get("type") == "manual":
        payload = parsed
    else:
        raise ValueError("unsupported_controller")
    if not isinstance(payload, dict) or type(payload.get("setup_pin_code")) is not int:
        raise ValueError("invalid_code")
    if payload.get("vendor_id") not in (None, 0, VENDOR_ID) or payload.get("product_id") not in (None, 0, PRODUCT_ID_FP400):
        raise ValueError("wrong_device")
    long = payload.get("discriminator")
    short = payload.get("short_discriminator")
    if type(long) is not int and type(short) is not int:
        raise ValueError("invalid_code")
    matching = [d for d in discovered if isinstance(d, dict)
                and type(d.get("long_discriminator")) is int
                and (d["long_discriminator"] == long if type(long) is int
                     else d["long_discriminator"] >> 8 == short)]
    if len(matching) != 1:
        raise ValueError("ambiguous_device" if matching else "not_discovered")
    device = matching[0]
    if device.get("vendor_id") != VENDOR_ID or device.get("product_id") != PRODUCT_ID_FP400:
        raise ValueError("wrong_device")
    discriminator = device["long_discriminator"]
    if not 0 <= discriminator <= 4095:
        raise ValueError("invalid_code")
    return {"setup_pin_code": payload["setup_pin_code"], "filter_type": 2,
            "filter": discriminator, "discovery_timeout_s": 90}


async def async_commission(hass, original):
    """Serialize commissioning attempts across configuration flows."""
    lock = hass.data.setdefault("aqara_fp400_commission_lock", asyncio.Lock())
    async with lock:
        return await _async_commission_locked(hass, original)


async def _async_commission_locked(hass, original):
    """Pair only after checking controller is empty and target identity is unique.

    Once a commission command may have reached the server, latch uncertainty even
    if the task is cancelled. Only a verified serial match clears the latch.
    """
    serial = _attrs(original).get("0/40/15")
    originals = [n for n in get_matter(hass).matter_client.get_nodes() if _same(n, serial)]
    if not isinstance(serial, str) or not serial.strip() or len(originals) != 1 or originals[0].node_id != original.node_id:
        return "fp400_mismatch"
    from homeassistant.helpers.storage import Store
    store = Store(hass, 1, "aqara_fp400_commission")
    target = hashlib.sha256(serial.encode("utf-8")).hexdigest()
    client = listener = None
    try:
        saved = await store.async_load()
        if saved is not None and not isinstance(saved, dict):
            return "pairing_uncertain"
        async with asyncio.timeout(20):
            client, listener = await connect_controller(hass, URL)
            nodes = await client.send_command("get_nodes")
        if not isinstance(nodes, list):
            return "unsupported_controller"
        if nodes:
            if len(nodes) == 1 and _same(nodes[0], serial) and _available(nodes[0]):
                if saved and saved.get("uncertain"):
                    if saved.get("target") != target:
                        return "pairing_uncertain"
                    await store.async_save({"uncertain": False})
                return "success"
            return "controller_not_empty"
        if saved and saved.get("uncertain") is not False:
            return "pairing_uncertain"
        info = client.server_info
        if (getattr(info, "fabric_id", None), getattr(info, "schema_version", None),
            getattr(info, "min_supported_schema_version", None)) != (400, 14, 11):
            return "unsupported_controller"
        try:
            async with asyncio.timeout(30):
                parameters = await get_matter(hass).matter_client.open_commissioning_window(original.node_id, timeout=300)
                parsed = await client.send_command("parse_onboarding_payload", code=parameters.setup_manual_code)
                discovered = await client.send_command("discover")
                args = select_discovered(parsed, discovered)
        except ValueError as err:
            return str(err)
        except Exception:
            return "unsupported_controller"
        # Persist before sending; even a cancellation or HA restart must not retry.
        await store.async_save({"uncertain": True, "target": target})
        try:
            async with asyncio.timeout(240):
                await client.send_command("commission_on_network", **args)
            async with asyncio.timeout(20):
                nodes = await client.send_command("get_nodes")
            if isinstance(nodes, list) and len(nodes) == 1 and _same(nodes[0], serial) and _available(nodes[0]):
                await store.async_save({"uncertain": False})
                return "success"
        except Exception:
            pass
        return "pairing_uncertain"
    except Exception:
        return "cannot_connect"
    finally:
        if listener is not None:
            listener.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await listener
        if client is not None:
            with contextlib.suppress(Exception):
                async with asyncio.timeout(5):
                    await client.disconnect()
