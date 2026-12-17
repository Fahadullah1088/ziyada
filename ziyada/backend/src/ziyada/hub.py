"""In-process live fan-out. The bid commits first; subscribers then receive the event."""

from __future__ import annotations

import asyncio
from collections import defaultdict


class Hub:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.channels: dict[str, set[asyncio.Queue]] = defaultdict(set)

    def publish(self, channel: str, message: dict) -> None:
        loop = self.loop
        if loop is None or not loop.is_running():
            return
        asyncio.run_coroutine_threadsafe(self._put(channel, message), loop)

    async def _put(self, channel: str, message: dict) -> None:
        for queue in list(self.channels.get(channel, ())):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            await queue.put(message)

    def subscribe(self, channel: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=50)
        self.channels[channel].add(queue)
        return queue

    def unsubscribe(self, channel: str, queue: asyncio.Queue) -> None:
        self.channels[channel].discard(queue)


hub = Hub()
