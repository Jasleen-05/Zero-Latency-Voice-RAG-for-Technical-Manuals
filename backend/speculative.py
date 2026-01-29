import asyncio
from rag import run_rag

class SpeculativeRAG:

    def __init__(self):
        self.current_task: asyncio.Task | None = None
        self.lock = asyncio.Lock()

    async def start(self, query: str):

        async with self.lock:

            # cancel old speculative search
            if self.current_task and not self.current_task.done():
                self.current_task.cancel()

            self.current_task = asyncio.create_task(run_rag(query))

    async def finalize(self, query: str):

        async with self.lock:

            if self.current_task and not self.current_task.done():
                try:
                    return await self.current_task
                except asyncio.CancelledError:
                    pass

            return await run_rag(query)