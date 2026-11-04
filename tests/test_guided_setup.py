"""Exercise the real guided commissioning logic with stubbed transports."""
import asyncio
import types
import unittest
import sys
from unittest.mock import AsyncMock, patch

from test_config_flow import module, node

setup = __import__("aqara_fp400.guided_setup", fromlist=["async_commission"])


class GuidedTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original = node(32)
        self.main = types.SimpleNamespace(get_nodes=lambda: [self.original],
            open_commissioning_window=AsyncMock(return_value=types.SimpleNamespace(setup_manual_code="secret")))
        self.hass = types.SimpleNamespace(data={}, matter=types.SimpleNamespace(matter_client=self.main))
        self.client = types.SimpleNamespace(send_command=AsyncMock(), disconnect=AsyncMock(),
            server_info=types.SimpleNamespace(fabric_id=400, schema_version=14,
                                              min_supported_schema_version=11, sdk_version="1.5.2"))

    async def connect(self, nodes, parsed=None, found=None, commission_error=None):
        listener = asyncio.create_task(asyncio.Event().wait())
        async def command(name, **kwargs):
            if name == "get_nodes":
                return nodes.pop(0) if len(nodes) > 1 else nodes[0]
            if name == "parse_onboarding_payload":
                return parsed or {"type": "manual", "setup_pin_code": 123, "short_discriminator": 1}
            if name == "discover":
                return found if found is not None else [{"long_discriminator": 256, "vendor_id": module.VENDOR_ID, "product_id": module.PRODUCT_ID_FP400}]
            if name == "commission_on_network" and commission_error:
                raise commission_error
        self.client.send_command.side_effect = command
        return self.client, listener

    async def test_existing_correct_device_never_opens_window(self):
        existing = {"attributes": self.original.node_data.attributes, "available": True}
        connection = await self.connect([[existing]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_commission(self.hass, self.original), "success")
        self.main.open_commissioning_window.assert_not_awaited()
        self.client.send_command.assert_awaited_once_with("get_nodes")

    async def test_pending_latch_clears_only_for_original_target(self):
        import hashlib
        self.hass.storage = {"aqara_fp400_commission": {"uncertain": True,
            "target": hashlib.sha256(b"FP400-SERIAL").hexdigest()}}
        existing = {"attributes": self.original.node_data.attributes, "available": True}
        connection = await self.connect([[existing]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_commission(self.hass, self.original), "success")
        self.assertFalse(self.hass.storage["aqara_fp400_commission"]["uncertain"])
        self.main.open_commissioning_window.assert_not_awaited()

    async def test_success_verifies_serial_and_closes_connection(self):
        existing = {"attributes": self.original.node_data.attributes, "available": True}
        connection = await self.connect([[], [existing]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_commission(self.hass, self.original), "success")
        self.main.open_commissioning_window.assert_awaited_once_with(32, timeout=300)
        self.assertFalse(self.hass.storage["aqara_fp400_commission"]["uncertain"])
        self.client.disconnect.assert_awaited_once()

    async def test_ambiguous_discovery_never_commissions(self):
        found = [{"long_discriminator": 256, "vendor_id": module.VENDOR_ID, "product_id": module.PRODUCT_ID_FP400},
                 {"long_discriminator": 257, "vendor_id": 1, "product_id": 1}]
        connection = await self.connect([[]], found=found)
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_commission(self.hass, self.original), "ambiguous_device")
        self.assertNotIn("commission_on_network", [c.args[0] for c in self.client.send_command.await_args_list])

    async def test_timeout_and_wrong_serial_latch_uncertain(self):
        for error, nodes in ((TimeoutError(), [[], []]), (None, [[], [{"attributes": node(1, serial="other").node_data.attributes, "available": True}]])):
            self.hass.data.clear()
            self.hass.storage = {}
            connection = await self.connect(nodes, commission_error=error)
            with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
                self.assertEqual(await setup.async_commission(self.hass, self.original), "pairing_uncertain")
            self.assertTrue(self.hass.storage["aqara_fp400_commission"]["uncertain"])

    async def test_wrong_original_and_unreachable_controller(self):
        self.original.node_data.attributes["0/40/15"] = ""
        self.assertEqual(await setup.async_commission(self.hass, self.original), "fp400_mismatch")
        self.original.node_data.attributes["0/40/15"] = "FP400-SERIAL"
        with patch.object(setup, "connect_controller", AsyncMock(side_effect=OSError())):
            self.assertEqual(await setup.async_commission(self.hass, self.original), "cannot_connect")

    async def test_unsupported_parse_does_not_commission(self):
        connection = await self.connect([[]], parsed={"unexpected": True})
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_commission(self.hass, self.original), "unsupported_controller")
        self.assertNotIn("commission_on_network", [c.args[0] for c in self.client.send_command.await_args_list])

    async def test_cancelled_commission_cannot_retry_automatically(self):
        started = asyncio.Event()
        connection = await self.connect([[]])
        dispatch = self.client.send_command.side_effect
        async def command(name, **kwargs):
            if name == "commission_on_network":
                started.set()
                await asyncio.Event().wait()
            return await dispatch(name, **kwargs)
        self.client.send_command.side_effect = command
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            task = asyncio.create_task(setup.async_commission(self.hass, self.original))
            await started.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(self.hass.storage["aqara_fp400_commission"]["uncertain"])
        self.hass.data = {}  # Simulate an HA restart; persistent storage survives.
        connection = await self.connect([[]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_commission(self.hass, self.original), "pairing_uncertain")
        self.main.open_commissioning_window.assert_awaited_once()

    async def test_supervisor_installs_only_discovered_repository_app(self):
        supervisor = types.ModuleType("homeassistant.components.hassio")
        info = {"repositories": [{"slug": "abc", "source": setup.REPOSITORY}],
                "addons": [{"slug": "abc_fp400_setup", "repository": "abc", "installed": False}]}
        store = types.SimpleNamespace(info=AsyncMock(return_value=types.SimpleNamespace(to_dict=lambda: info)), install_addon=AsyncMock())
        addons = types.SimpleNamespace(addon_info=AsyncMock(return_value=types.SimpleNamespace(state=types.SimpleNamespace(value="stopped"))), start_addon=AsyncMock())
        api = types.SimpleNamespace(store=store, addons=addons)
        supervisor.get_supervisor_client = lambda _: api
        with patch.dict(sys.modules, {"homeassistant.components.hassio": supervisor}):
            self.assertEqual(await setup.async_install_app(self.hass), "success")
        store.install_addon.assert_awaited_once_with("abc_fp400_setup")
        addons.start_addon.assert_awaited_once_with("abc_fp400_setup")

    async def test_supervisor_missing_repo_does_not_install(self):
        supervisor = types.ModuleType("homeassistant.components.hassio")
        store = types.SimpleNamespace(info=AsyncMock(return_value=types.SimpleNamespace(to_dict=lambda: {"repositories": [], "addons": []})), install_addon=AsyncMock())
        api = types.SimpleNamespace(store=store)
        supervisor.get_supervisor_client = lambda _: api
        with patch.dict(sys.modules, {"homeassistant.components.hassio": supervisor}):
            self.assertEqual(await setup.async_install_app(self.hass), "app_not_found")
        store.install_addon.assert_not_awaited()

    async def test_supervisor_running_app_is_not_restarted(self):
        supervisor = types.ModuleType("homeassistant.components.hassio")
        info = {"repositories": [{"slug": "abc", "source": setup.REPOSITORY}],
                "addons": [{"slug": "abc_fp400_setup", "repository": "abc", "installed": True}]}
        store = types.SimpleNamespace(info=AsyncMock(return_value=types.SimpleNamespace(to_dict=lambda: info)), install_addon=AsyncMock())
        addons = types.SimpleNamespace(addon_info=AsyncMock(return_value=types.SimpleNamespace(state=types.SimpleNamespace(value="started"))), start_addon=AsyncMock())
        supervisor.get_supervisor_client = lambda _: types.SimpleNamespace(store=store, addons=addons)
        with patch.dict(sys.modules, {"homeassistant.components.hassio": supervisor}):
            self.assertEqual(await setup.async_install_app(self.hass), "success")
        store.install_addon.assert_not_awaited()
        addons.start_addon.assert_not_awaited()

    async def test_status_requires_known_schema_and_fabric(self):
        connection = await self.connect([[]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            status = await setup.async_status(self.hass)
        self.assertEqual(status["compatibility"], "compatible")
        self.client.server_info.schema_version = 15
        connection = await self.connect([[]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            status = await setup.async_status(self.hass)
        self.assertEqual(status["compatibility"], "unknown")

    async def test_recovery_requires_observed_closed_port_then_empty_compatible_controller(self):
        self.hass.storage = {"aqara_fp400_commission": {"uncertain": True, "target": "hash"}}
        writer = types.SimpleNamespace(close=lambda: None, wait_closed=AsyncMock())
        with patch.object(setup.asyncio, "open_connection", AsyncMock(return_value=(None, writer))):
            self.assertEqual(await setup.async_recovery_check(self.hass, stopped=True), "controller_still_running")
        connection = await self.connect([[]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_recovery_check(self.hass, stopped=False), "pairing_uncertain")
        with patch.object(setup.asyncio, "open_connection", AsyncMock(side_effect=ConnectionRefusedError())):
            self.assertEqual(await setup.async_recovery_check(self.hass, stopped=True), "success")
        connection = await self.connect([[{"attributes": self.original.node_data.attributes, "available": True}]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_recovery_check(self.hass, stopped=False), "controller_not_empty")
        self.assertTrue(self.hass.storage["aqara_fp400_commission"]["uncertain"])
        connection = await self.connect([[]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_recovery_check(self.hass, stopped=False), "success")
        self.assertFalse(self.hass.storage["aqara_fp400_commission"]["uncertain"])
        self.main.open_commissioning_window.assert_not_awaited()

    async def test_recovery_does_not_clear_unknown_schema_or_port_timeout(self):
        self.hass.storage = {"aqara_fp400_commission": {"uncertain": True, "target": "hash"}}
        with patch.object(setup.asyncio, "open_connection", AsyncMock(side_effect=TimeoutError())):
            self.assertEqual(await setup.async_recovery_check(self.hass, stopped=True), "pairing_uncertain")
        self.assertNotIn("offline_observed", self.hass.storage["aqara_fp400_commission"])
        self.hass.storage["aqara_fp400_commission"]["offline_observed"] = True
        self.client.server_info.schema_version = 15
        connection = await self.connect([[]])
        with patch.object(setup, "connect_controller", AsyncMock(return_value=connection)):
            self.assertEqual(await setup.async_recovery_check(self.hass, stopped=False), "unsupported_controller")
        self.assertTrue(self.hass.storage["aqara_fp400_commission"]["uncertain"])


if __name__ == "__main__":
    unittest.main()
