"""Offline regression checks without Home Assistant or Bluetooth."""

import asyncio
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image
from test_pages import ROOT, r


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Media(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "diagnostic.gif"
            for count in (2, 10, 60):
                frames = r.diagnostic_frames(count)
                r.save_animation(frames, path)
                with Image.open(path) as gif:
                    self.assertEqual(gif.n_frames, count)
                    for index, frame in enumerate(frames):
                        gif.seek(index)
                        self.assertEqual(gif.info["duration"], 150)
                        self.assertEqual(
                            gif.convert("RGB").tobytes(),
                            b"".join(pixel.to_bytes(3, "big") for pixel in frame),
                        )

    def test_proxy(self):
        source = load("artwork").source
        attrs = {
            "entity_picture_local": "https://external.invalid/file",
            "entity_picture": "/api/media_player_proxy/media_player.bad?token=abc",
        }
        first = source(attrs, None)
        self.assertEqual(first[0], attrs["entity_picture"])
        attrs["media_title"] = "Next"
        self.assertNotEqual(first, source(attrs, None))
        for bad in (
            "//server",
            "../test",
            "%2e%2e/test",
            "media_player.test/../../secret",
        ):
            attrs["entity_picture_local"] = "/api/media_player_proxy/" + bad
            self.assertIsNone(source(attrs, "entity_picture_local"))


class Display(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.dict(
            sys.modules,
            {
                "homeassistant.exceptions": SimpleNamespace(
                    HomeAssistantError=ValueError
                ),
                "homeassistant.helpers.dispatcher": Mock(),
            },
        ):
            self.display = load("display")
        self.state = dict(
            entry="test",
            lock=asyncio.Lock(),
            config={"device": "desk"},
            display=dict(self.display.DEFAULT_DISPLAY),
            display_store=AsyncMock(),
            wake=asyncio.Event(),
        )
        self.hass = SimpleNamespace(
            data={self.display.DOMAIN: self.state}, services=AsyncMock()
        )

    async def test_power_cycle(self):
        change = self.display.change
        await change(self.hass, "turn_off")
        await change(self.hass, "set_brightness", 23)
        self.assertEqual(self.hass.services.async_call.await_count, 1)
        self.state["display_store"].async_save.assert_awaited_with(
            {"device": "desk", "power": False, "brightness": 23}
        )
        await change(self.hass, "turn_on")
        calls = self.hass.services.async_call.await_args_list
        self.assertEqual([c.args[1] for c in calls], ["off", "on", "brightness"])
        self.assertEqual(calls[-1].args[2], {"device": "desk", "brightness": 23})
        self.assertTrue(self.state["wake"].is_set())

    async def test_failure(self):
        self.hass.services.async_call.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            await self.display.change(self.hass, "turn_off")
        self.assertTrue(self.state["display"]["power"])
        self.state["display_store"].async_save.assert_not_awaited()

    async def test_invalid_brightness(self):
        for value in (0, -1, 101, True):
            with self.assertRaises(ValueError):
                await self.display.change(self.hass, "set_brightness", value)
        self.hass.services.async_call.assert_not_awaited()
