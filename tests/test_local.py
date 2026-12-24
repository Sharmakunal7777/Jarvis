import asyncio
import unittest
import threading
from unittest.mock import MagicMock
from core.bus import EventBus
from core.skills import route
from core.speaker_id import SpeakerID
from tools.registry import call


class Routing(unittest.TestCase):
    def test_timer(self):
        ctx = MagicMock()
        route("Set a timer for 2 minutes", ctx)
        ctx.proactive.schedule_in.assert_called_once_with(120, "Time is up.")

    def test_local(self):
        self.assertEqual(route("Open VS Code.",None),("desktop.launch_app",{"app":"VS Code"}))
        self.assertEqual(route("Git status",None),("dev.status",{}))
        self.assertIsNone(route("What does open notepad mean?",None))

    def test_voice_gate(self):
        speaker = SpeakerID({"speaker_id":{"enabled":False}})
        self.assertFalse(speaker.is_owner(True))
        ctx = {"config":{"safety":{"owner_only":["fs.read"]}}}
        self.assertTrue(call("fs.read",{"path":"README.md"},ctx).startswith("refused"))

    def test_thread_delivery(self):
        async def consume():
            bus = EventBus()
            q = bus.subscribe()
            threading.Thread(target=bus.emit,args=("reply","hello")).start()
            self.assertEqual((await asyncio.wait_for(q.get(),1))["text"],"hello")
        asyncio.run(consume())
