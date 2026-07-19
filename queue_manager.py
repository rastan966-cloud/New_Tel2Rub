"""Sequential async queue to avoid race conditions on outbound sending."""
import asyncio

from utils import get_logger

log = get_logger("queue")


class QueueManager:
    def __init__(self, handler):
        # handler: async callable that processes a single item.
        self._handler = handler
        self._queue: asyncio.Queue = asyncio.Queue()
        self._worker_task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._worker_task = asyncio.create_task(self._worker())
        log.info("Queue worker started")

    async def put(self, item) -> None:
        await self._queue.put(item)

    async def _worker(self) -> None:
        while self._running:
            item = await self._queue.get()
            try:
                await self._handler(item)
            except Exception:  # noqa: BLE001
                log.exception("Handler failed for queued item")
            finally:
                self._queue.task_done()

    async def stop(self) -> None:
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        log.info("Queue worker stopped")
