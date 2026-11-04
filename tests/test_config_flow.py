"""Exercise first-run/options behavior without a live Home Assistant or Matter device.

Only framework services are stubbed; the actual flow, URL restriction and physical
device matching code are imported from the distributable integration.
"""

import asyncio
import importlib
import json
from pathlib import Path
from string import Formatter
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


def stub(name):
    module = types.ModuleType(name)
    sys.modules[name] = module
    return module


for name in (
    "homeassistant", "homeassistant.components", "homeassistant.components.matter",
    "homeassistant.helpers", "matter_server",
):
    stub(name)


class NotReady(Exception):
    pass


stub("homeassistant.exceptions").ConfigEntryNotReady = NotReady
stub("homeassistant.core").callback = lambda callback: callback
stub("homeassistant.components.matter.helpers").get_matter = lambda hass: hass.matter
stub("homeassistant.helpers.aiohttp_client").async_get_clientsession = lambda hass: object()
stub("homeassistant.helpers.event").async_call_later = lambda *args: None
class Store:
    def __init__(self, hass, version, key):
        self.hass, self.key = hass, key
        if not hasattr(hass, "storage"):
            hass.storage = {}
    async def async_load(self):
        return self.hass.storage.get(self.key)
    async def async_save(self, value):
        self.hass.storage[self.key] = value
stub("homeassistant.helpers.storage").Store = Store
stub("matter_server.client").MatterClient = object


class Flow:
    def __init_subclass__(cls, **kwargs):
        pass

    def _async_current_entries(self):
        return getattr(self, "entries", [])

    def async_abort(self, **kwargs):
        return {"type": "abort", **kwargs}

    def async_show_form(self, **kwargs):
        return {"type": "form", **kwargs}

    def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}

    def async_show_progress(self, **kwargs):
        return {"type": "progress", **kwargs}

    def async_show_progress_done(self, **kwargs):
        return {"type": "progress_done", **kwargs}


entries_module = stub("homeassistant.config_entries")
entries_module.ConfigFlow = Flow
entries_module.OptionsFlow = Flow
entries_module.ConfigFlowResult = dict


class OptionalKey:
    def __init__(self, key, default=None):
        self.key = key
        self.default = default


vol = stub("voluptuous")
vol.Schema = lambda schema: schema
vol.Optional = OptionalKey
vol.Required = OptionalKey
vol.In = lambda choices: choices

package = stub("aqara_fp400")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/aqara_fp400")]
module = importlib.import_module("aqara_fp400.config_flow")


def node(node_id, serial="FP400-SERIAL", vendor=module.VENDOR_ID, product=module.PRODUCT_ID_FP400, available=True):
    return types.SimpleNamespace(node_id=node_id, node_data=types.SimpleNamespace(available=available, attributes={
        "0/40/15": serial, "0/40/2": vendor, "0/40/4": product,
    }))


class ReadOnlyClient:
    """There is deliberately no write/commission/remove API in the fake client."""

    def __init__(self, nodes):
        self.nodes = nodes
        self.disconnected = False

    def get_nodes(self):
        return self.nodes

    async def disconnect(self):
        self.disconnected = True


class FlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.hass = types.SimpleNamespace(
            config_entries=types.SimpleNamespace(async_loaded_entries=lambda domain: [object()]),
            matter=types.SimpleNamespace(matter_client=ReadOnlyClient([node(32)])),
        )
        self.flow = module.FP400ConfigFlow()
        self.flow.hass = self.hass

    async def connection(self, nodes):
        client = ReadOnlyClient(nodes)
        listener = asyncio.create_task(asyncio.Event().wait())
        return client, listener

    async def test_initial_dialog_has_no_technical_address_field_or_connection_side_effect(self):
        with patch.object(module, "connect_controller", new_callable=AsyncMock) as connect:
            result = await self.flow.async_step_user()
        self.assertEqual(result["type"], "form")
        self.assertEqual(result["errors"], {})
        self.assertEqual(next(iter(result["data_schema"])).key, "guided_setup")
        connect.assert_not_called()

    async def test_success_uses_secondary_controller_and_releases_probe_connection(self):
        client, listener = await self.connection([node(1)])
        with patch.object(module, "connect_controller", new_callable=AsyncMock,
                          return_value=(client, listener)) as connect:
            result = await self.flow.async_step_user({})
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["data"], {"controller_url": module.DEFAULT_CONTROLLER_URL})
        connect.assert_awaited_once_with(self.hass, module.DEFAULT_CONTROLLER_URL)
        self.assertTrue(client.disconnected)
        self.assertTrue(listener.cancelled())

    async def test_existing_entry_is_not_duplicated(self):
        self.flow.entries = [object()]
        result = await self.flow.async_step_user({})
        self.assertEqual(result["reason"], "single_instance_allowed")

    async def test_missing_main_matter_aborts_without_creating_entry(self):
        self.hass.config_entries.async_loaded_entries = lambda _: []
        result = await self.flow.async_step_user({})
        self.assertEqual(result["reason"], "matter_not_loaded")

    async def test_main_controller_without_fp400_gives_actionable_error(self):
        self.hass.matter.matter_client.nodes = [node(32, vendor=123)]
        with patch.object(module, "connect_controller", new_callable=AsyncMock) as connect:
            result = await self.flow.async_step_user({})
        self.assertEqual(result["errors"], {"base": "fp400_not_in_matter"})
        connect.assert_not_called()

    async def test_unreachable_secondary_controller_keeps_dialog_open(self):
        with patch.object(module, "connect_controller", new_callable=AsyncMock,
                          side_effect=NotReady("not started")):
            result = await self.flow.async_step_user({})
        self.assertEqual(result["errors"], {"base": "cannot_connect"})
        self.assertEqual(result["type"], "form")

    async def test_no_secondary_fp400_requires_pairing_and_cleans_up(self):
        for nodes in ([], [node(1, vendor=123)], [node(1, product=123)]):
            client, listener = await self.connection(nodes)
            with patch.object(module, "connect_controller", new_callable=AsyncMock,
                              return_value=(client, listener)):
                result = await self.flow.async_step_user({})
            self.assertEqual(result["errors"], {"base": "fp400_not_paired" if not nodes else "controller_not_empty"})
            self.assertTrue(client.disconnected)
            self.assertTrue(listener.cancelled())

    async def test_wrong_serial_or_ambiguous_original_never_accepts(self):
        for nodes, originals in (
            ([node(1, serial="OTHER")], [node(32)]),
            ([node(1, serial="")], [node(32, serial="")]),
            ([node(1)], [node(32), node(33)]),
        ):
            self.hass.matter.matter_client.nodes = originals
            client, listener = await self.connection(nodes)
            with patch.object(module, "connect_controller", new_callable=AsyncMock,
                              return_value=(client, listener)):
                result = await self.flow.async_step_user({})
            self.assertEqual(result["errors"], {"base": "fp400_mismatch"})
            self.assertTrue(client.disconnected)

    async def test_physical_identity_requires_vendor_and_product_as_well_as_serial(self):
        for original in (node(32, vendor=123), node(32, product=123)):
            self.assertIsNone(module.original_node_for(node(1), [original]))

    async def test_stored_offline_pairing_does_not_count_as_successful_setup(self):
        client, listener = await self.connection([node(1, available=False)])
        with patch.object(module, "connect_controller", new_callable=AsyncMock,
                          return_value=(client, listener)):
            result = await self.flow.async_step_user({})
        self.assertEqual(result["errors"], {"base": "fp400_unavailable"})
        self.assertEqual(result["type"], "form")
        self.assertTrue(client.disconnected)

    async def test_cancelled_validation_releases_probe(self):
        client = ReadOnlyClient([])
        listener = asyncio.create_task(asyncio.Event().wait())
        entered = asyncio.Event()

        def get_nodes():
            entered.set()
            raise asyncio.CancelledError

        client.get_nodes = get_nodes
        with patch.object(module, "connect_controller", new_callable=AsyncMock,
                          return_value=(client, listener)):
            with self.assertRaises(asyncio.CancelledError):
                await module.async_validate_controller(self.hass, module.DEFAULT_CONTROLLER_URL)
        self.assertTrue(client.disconnected)
        self.assertTrue(listener.cancelled())

    async def test_options_blank_keeps_legacy_mode_without_probing(self):
        flow = module.FP400OptionsFlow()
        flow.hass = self.hass
        flow.config_entry = types.SimpleNamespace(data={}, options={})
        with patch.object(module, "connect_controller", new_callable=AsyncMock) as connect:
            result = await flow.async_step_init({"controller_url": ""})
        self.assertEqual(result["data"], {"controller_url": ""})
        connect.assert_not_called()

    async def test_options_default_reads_new_data_and_old_options(self):
        for data, options, expected in (
            ({"controller_url": module.DEFAULT_CONTROLLER_URL}, {}, True),
            ({"controller_url": module.DEFAULT_CONTROLLER_URL}, {"controller_url": ""}, False),
            ({}, {"controller_url": module.DEFAULT_CONTROLLER_URL}, True),
            ({}, {}, True),
        ):
            flow = module.FP400OptionsFlow()
            flow.hass = self.hass
            flow.config_entry = types.SimpleNamespace(data=data, options=options)
            result = await flow.async_step_init()
            key = next(iter(result["data_schema"]))
            self.assertEqual(key.key, "use_secondary_controller")
            self.assertEqual(key.default, expected)

    async def test_invalid_legacy_api_addresses_never_connect(self):
        for value in ("ws://example.com:5581/ws", "ws://127.0.0.1:5580/ws",
                      "ws://127.0.0.1:5581/ws?token=secret"):
            flow = module.FP400OptionsFlow()
            flow.hass = self.hass
            flow.config_entry = types.SimpleNamespace(data={}, options={})
            with patch.object(module, "connect_controller", new_callable=AsyncMock) as connect:
                result = await flow.async_step_init({"controller_url": value})
            self.assertEqual(result["errors"], {"base": "invalid_controller_url"})
            self.assertTrue(next(iter(result["data_schema"])).default)
            connect.assert_not_called()

    async def test_options_checkbox_off_explicitly_persists_blank_legacy_mode(self):
        flow = module.FP400OptionsFlow()
        flow.hass = self.hass
        flow.config_entry = types.SimpleNamespace(data={}, options={})
        with patch.object(module, "connect_controller", new_callable=AsyncMock) as connect:
            result = await flow.async_step_init({"use_secondary_controller": False})
        self.assertEqual(result["data"], {"controller_url": ""})
        connect.assert_not_called()

    async def test_options_checkbox_on_validates_and_persists_fixed_local_url(self):
        flow = module.FP400OptionsFlow()
        flow.hass = self.hass
        flow.config_entry = types.SimpleNamespace(data={}, options={"controller_url": ""})
        client, listener = await self.connection([node(1)])
        with patch.object(module, "connect_controller", new_callable=AsyncMock,
                          return_value=(client, listener)):
            result = await flow.async_step_init({"use_secondary_controller": True})
        self.assertEqual(result["data"], {"controller_url": module.DEFAULT_CONTROLLER_URL})
        self.assertTrue(client.disconnected)

    async def test_guided_docker_selection_and_explicit_confirmation(self):
        self.hass.async_create_task = asyncio.create_task
        with patch.object(module, "async_validate_controller", AsyncMock(return_value="cannot_connect")):
            self.assertEqual((await self.flow.async_step_user({"guided_setup": True}))["step_id"], "guided")
        self.assertEqual((await self.flow.async_step_guided({"platform": "docker"}))["step_id"], "docker")
        self.assertEqual((await self.flow.async_step_docker({}))["step_id"], "select_device")
        self.assertEqual((await self.flow.async_step_select_device({"node": "32"}))["step_id"], "confirm_pair")
        with patch.object(module, "async_commission", AsyncMock(return_value="success")) as commission:
            result = await self.flow.async_step_confirm_pair({})
            self.assertEqual(result["type"], "progress")
            await self.flow._commission_task
            self.assertEqual((await self.flow.async_step_pair_progress())["next_step_id"], "pair_result")
            self.assertEqual((await self.flow.async_step_pair_result())["step_id"], "pair_result")
            self.assertEqual((await self.flow.async_step_pair_result({}))["data"], {"controller_url": module.DEFAULT_CONTROLLER_URL})
            commission.assert_awaited_once()

    async def test_guided_reuses_existing_without_install_or_pair(self):
        client, listener = await self.connection([node(1)])
        with patch.object(module, "connect_controller", AsyncMock(return_value=(client, listener))), \
             patch.object(module, "async_commission", AsyncMock()) as commission, \
             patch.object(module, "async_install_app", AsyncMock()) as install:
            result = await self.flow.async_step_user({"guided_setup": True})
        self.assertEqual(result["step_id"], "pair_result")
        commission.assert_not_awaited()
        install.assert_not_awaited()

    async def test_reuse_rejects_extra_controller_nodes(self):
        for nodes in ([node(1), node(2, vendor=123)], [node(1), node(2, serial="other")]):
            client, listener = await self.connection(nodes)
            with patch.object(module, "connect_controller", AsyncMock(return_value=(client, listener))):
                self.assertEqual(await module.async_validate_controller(self.hass, module.DEFAULT_CONTROLLER_URL), "controller_not_empty")

    async def test_pending_guided_flow_never_probes_or_installs(self):
        self.hass.storage = {"aqara_fp400_commission": {"uncertain": True, "target": "hash"}}
        with patch.object(module, "connect_controller", AsyncMock()) as connect, \
             patch.object(module, "async_install_app", AsyncMock()) as install:
            result = await self.flow.async_step_user({"guided_setup": True})
        self.assertEqual(result["step_id"], "recover")
        connect.assert_not_awaited()
        install.assert_not_awaited()

    async def test_haos_install_requires_confirmation(self):
        self.hass.async_create_task = asyncio.create_task
        with patch.object(module, "async_install_app", AsyncMock(return_value="success")) as install:
            self.assertEqual((await self.flow.async_step_guided({"platform": "haos"}))["step_id"], "haos")
            install.assert_not_called()
            self.assertEqual((await self.flow.async_step_haos({}))["type"], "progress")
            await self.flow._install_task
            self.assertEqual((await self.flow.async_step_install_progress())["next_step_id"], "install_result")
            self.assertEqual((await self.flow.async_step_install_result())["step_id"], "select_device")

    async def test_options_status_is_read_only(self):
        flow = module.FP400OptionsFlow()
        flow.hass = self.hass
        flow.config_entry = types.SimpleNamespace(data={}, options={})
        with patch.object(module, "async_status", AsyncMock(return_value={"compatibility": "unknown"})):
            result = await flow.async_step_init({"show_status": True})
        self.assertEqual(result["step_id"], "status")
        self.assertEqual(result["description_placeholders"]["compatibility"], "unknown")

    async def test_link_placeholders_are_supplied_on_every_form_path(self):
        flow = module.FP400OptionsFlow()
        flow.hass = self.hass
        flow.config_entry = types.SimpleNamespace(data={}, options={})
        status = {"availability": "unknown", "fabric": "unknown", "schema": "unknown",
                  "sdk": "unknown", "compatibility": "unknown"}
        self.flow._install_result = "app_install_failed"
        with patch.object(module, "async_status", AsyncMock(return_value=status)):
            forms = [await self.flow.async_step_docker(), await self.flow.async_step_haos(),
                     await self.flow.async_step_install_result(), await flow.async_step_status()]
        for filename in ("strings.json", "translations/en.json", "translations/de.json"):
            strings = json.loads((Path(module.__file__).parent / filename).read_text())
            for form in forms:
                step = form["step_id"]
                section = "options" if step == "status" else "config"
                description = strings[section]["step"][step]["description"]
                fields = {field for _, field, _, _ in Formatter().parse(description) if field}
                self.assertTrue(fields <= form["description_placeholders"].keys(), (filename, step))


if __name__ == "__main__":
    unittest.main()
