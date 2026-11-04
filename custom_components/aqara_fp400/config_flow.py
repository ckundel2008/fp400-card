"""Set up the isolated FP400 controller without changing existing Matter pairings."""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from homeassistant.components.matter.helpers import get_matter
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryNotReady
import voluptuous as vol

from .const import DOMAIN, PRODUCT_ID_FP400, VENDOR_ID
from .guided_setup import (async_commission, async_has_pending_commission,
                           async_install_app, async_recovery_check, async_status)
from .separate_controller import (
    CONF_CONTROLLER_URL,
    connect_controller,
    original_node_for,
    validate_controller_url,
)

DEFAULT_CONTROLLER_URL = "ws://127.0.0.1:5581/ws"
REPOSITORY_LINK = "https://github.com/ckundel2008/fp400-controller"
REPOSITORY_ADD_LINK = "https://my.home-assistant.io/redirect/supervisor_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fckundel2008%2Ffp400-controller"
CONF_USE_SECONDARY_CONTROLLER = "use_secondary_controller"


def _is_fp400(node) -> bool:
    attrs = node.node_data.attributes
    return attrs.get("0/40/2") == VENDOR_ID and attrs.get("0/40/4") == PRODUCT_ID_FP400


async def async_validate_controller(hass, value: str) -> str | None:
    """Read both controllers and accept only the same physical FP400 on each."""
    try:
        url = validate_controller_url(value)
    except (TypeError, ValueError, AttributeError):
        return "invalid_controller_url"
    if not url:
        return None  # Explicit legacy main-controller mode in the options flow only.
    if not hass.config_entries.async_loaded_entries("matter"):
        return "matter_not_loaded"
    originals = [node for node in get_matter(hass).matter_client.get_nodes() if _is_fp400(node)]
    if not originals:
        return "fp400_not_in_matter"
    client = listener = None
    try:
        client, listener = await connect_controller(hass, url)
        all_nodes = client.get_nodes()
        if len(all_nodes) > 1 or (all_nodes and not _is_fp400(all_nodes[0])):
            return "controller_not_empty"
        nodes = [node for node in all_nodes if _is_fp400(node)]
        if not nodes:
            return "fp400_not_paired"
        matching = [node for node in nodes if original_node_for(node, originals) is not None]
        if not matching:
            return "fp400_mismatch"
        if not any(node.node_data.available for node in matching):
            return "fp400_unavailable"
    except (ConfigEntryNotReady, ConnectionError, OSError, TimeoutError):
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
    return None


class GuidedSetup:
    """Shared setup steps for new and existing entries."""

    async def async_start_guided(self):
        """Reuse a healthy controller without installing or opening a window."""
        if not self.hass.config_entries.async_loaded_entries("matter"):
            return self.async_abort(reason="matter_not_loaded")
        if await async_has_pending_commission(self.hass):
            return await self.async_step_recover()
        if await async_validate_controller(self.hass, DEFAULT_CONTROLLER_URL) is None:
            self._commission_result = "success"
            return await self.async_step_pair_result()
        return await self.async_step_guided()

    async def async_step_recover(self, user_input=None, error=None):
        if user_input is not None:
            if user_input.get("action") == "verify":
                return await self.async_step_select_device()
            result = await async_recovery_check(self.hass, stopped=True)
            if result == "success":
                return await self.async_step_recover_started()
            error = result
        language = getattr(getattr(self.hass, "config", None), "language", "en")
        choices = ({"verify": "Gespeicherten FP400 prüfen", "stopped": "Controller ist gestoppt"}
                   if language.startswith("de") else
                   {"verify": "Verify existing device", "stopped": "Controller stopped"})
        return self.async_show_form(step_id="recover", errors={"base": error} if error else {},
            data_schema=vol.Schema({vol.Required("action"): vol.In(choices)}))

    async def async_step_recover_started(self, user_input=None):
        if user_input is not None:
            result = await async_recovery_check(self.hass, stopped=False)
            if result == "success":
                return await self.async_step_select_device()
            return self.async_show_form(step_id="recover_started", errors={"base": result})
        return self.async_show_form(step_id="recover_started")

    async def async_step_guided(self, user_input=None, error=None):
        if user_input is not None:
            return await (self.async_step_haos() if user_input.get("platform") == "haos"
                          else self.async_step_docker())
        return self.async_show_form(step_id="guided", errors={"base": error} if error else {}, data_schema=vol.Schema({
            vol.Required("platform"): vol.In({"haos": "Home Assistant OS", "docker": "Linux / Docker"})}))

    async def async_step_docker(self, user_input=None):
        if user_input is not None:
            return await self.async_step_select_device()
        return self.async_show_form(step_id="docker", description_placeholders={
            "compose_link": REPOSITORY_LINK, "controller_url": DEFAULT_CONTROLLER_URL})

    async def async_step_haos(self, user_input=None):
        if user_input is not None:
            self._install_task = self.hass.async_create_task(async_install_app(self.hass))
            return await self.async_step_install_progress()
        return self.async_show_form(step_id="haos", description_placeholders={
            "repository_link": REPOSITORY_ADD_LINK})

    async def async_step_install_progress(self, user_input=None):
        if not self._install_task.done():
            return self.async_show_progress(step_id="install_progress", progress_action="install",
                                            progress_task=self._install_task)
        self._install_result = ("app_install_failed" if self._install_task.cancelled()
                                else self._install_task.result())
        return self.async_show_progress_done(next_step_id="install_result")

    async def async_step_install_result(self, user_input=None):
        if self._install_result == "success":
            return await self.async_step_select_device()
        return self.async_show_form(step_id="haos", errors={"base": self._install_result},
                                    description_placeholders={"repository_link": REPOSITORY_ADD_LINK})

    async def async_step_select_device(self, user_input=None):
        if not self.hass.config_entries.async_loaded_entries("matter"):
            return self.async_abort(reason="matter_not_loaded")
        nodes = [n for n in get_matter(self.hass).matter_client.get_nodes() if _is_fp400(n)]
        choices = {str(n.node_id): f"FP400 · {n.node_data.attributes.get('0/40/15') or '?'}"
                   for n in nodes}
        if not choices:
            return self.async_show_form(step_id="select_device", errors={"base": "fp400_not_in_matter"})
        if user_input is not None and user_input.get("node") in choices:
            self._selected_node = next(n for n in nodes if str(n.node_id) == user_input["node"])
            return await self.async_step_confirm_pair()
        return self.async_show_form(step_id="select_device", data_schema=vol.Schema({
            vol.Required("node"): vol.In(choices),
        }))

    async def async_step_confirm_pair(self, user_input=None):
        if user_input is not None:
            self._commission_task = self.hass.async_create_task(
                async_commission(self.hass, self._selected_node))
            return await self.async_step_pair_progress()
        return self.async_show_form(step_id="confirm_pair")

    async def async_step_pair_progress(self, user_input=None):
        if not self._commission_task.done():
            return self.async_show_progress(step_id="pair_progress", progress_action="pair",
                                            progress_task=self._commission_task)
        self._commission_result = ("pairing_uncertain" if self._commission_task.cancelled()
                                   else self._commission_task.result())
        return self.async_show_progress_done(next_step_id="pair_result")

    async def async_step_pair_result(self, user_input=None):
        if self._commission_result == "success":
            if user_input is not None:
                return self.async_create_entry(title=self._success_title(), data={CONF_CONTROLLER_URL: DEFAULT_CONTROLLER_URL})
            return self.async_show_form(step_id="pair_result")
        if self._commission_result == "pairing_uncertain":
            return await self.async_step_recover(error="pairing_uncertain")
        return await self.async_step_guided(error=self._commission_result)


class FP400ConfigFlow(GuidedSetup, ConfigFlow, domain=DOMAIN):
    """Validate the dedicated controller before creating a single entry."""

    VERSION = 1

    def _success_title(self):
        return "FP400"

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return FP400OptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Keep the address out of the first-run dialog; the app uses a fixed local port."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if not self.hass.config_entries.async_loaded_entries("matter"):
            return self.async_abort(reason="matter_not_loaded")
        errors = {}
        if user_input is not None:
            if user_input.get("guided_setup"):
                return await self.async_start_guided()
            error = await async_validate_controller(self.hass, DEFAULT_CONTROLLER_URL)
            if error is None:
                return self.async_create_entry(
                    title="FP400",
                    data={CONF_CONTROLLER_URL: DEFAULT_CONTROLLER_URL},
                )
            errors["base"] = error
        return self.async_show_form(step_id="user", errors=errors,
            data_schema=vol.Schema({vol.Optional("guided_setup", default=True): bool}))


class FP400OptionsFlow(GuidedSetup, OptionsFlow):
    """Optionally use the isolated local FP400 controller."""

    def _success_title(self):
        return ""

    async def async_step_status(self, user_input=None):
        if user_input is not None:
            return await self.async_step_init()
        status = await async_status(self.hass)
        status["repository_link"] = REPOSITORY_LINK
        language = getattr(getattr(self.hass, "config", None), "language", "en")
        if language.startswith("de"):
            labels = {"available": "erreichbar", "unavailable": "nicht erreichbar",
                      "unreachable": "Controller nicht erreichbar", "unknown": "unbekannt",
                      "compatible": "geprüftes API-Schema"}
        else:
            labels = {"available": "available", "unavailable": "unavailable",
                      "unreachable": "controller unreachable", "unknown": "unknown",
                      "compatible": "verified API schema"}
        for key in ("availability", "compatibility"):
            status[key] = labels.get(status.get(key), labels["unknown"])
        for key in ("fabric", "schema", "sdk"):
            if status.get(key) == "unknown":
                status[key] = labels["unknown"]
        return self.async_show_form(step_id="status", description_placeholders=status)

    async def async_step_init(self, user_input=None):
        errors = {}
        saved_url = self.config_entry.options.get(
            CONF_CONTROLLER_URL, self.config_entry.data.get(CONF_CONTROLLER_URL, DEFAULT_CONTROLLER_URL)
        )
        use_secondary = bool(saved_url)
        if user_input is not None:
            if user_input.get("show_status"):
                return await self.async_step_status()
            if user_input.get("guided_setup"):
                return await self.async_start_guided()
            # Retain API compatibility for clients that still submit the old URL field.
            if CONF_USE_SECONDARY_CONTROLLER in user_input:
                use_secondary = user_input[CONF_USE_SECONDARY_CONTROLLER]
                url = DEFAULT_CONTROLLER_URL if use_secondary else ""
            else:
                url = user_input.get(CONF_CONTROLLER_URL, saved_url)
                use_secondary = bool(url)
            error = await async_validate_controller(self.hass, url)
            if error is None:
                return self.async_create_entry(title="", data={CONF_CONTROLLER_URL: url})
            errors["base"] = error
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Optional(
                CONF_USE_SECONDARY_CONTROLLER, default=use_secondary,
            ): bool, vol.Optional("guided_setup", default=False): bool,
            vol.Optional("show_status", default=False): bool}),
            errors=errors,
        )
