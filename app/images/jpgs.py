"""Display copies of output images: a full-size JPEG on this service's disk, thumbnails in memory.

The PNG stays in ComfyUI and is only fetched to make the JPEG. Concurrent requests for one image
share a single conversion, and a client that leaves does not stop it.
"""

import asyncio
import io
import re
import time
from collections import OrderedDict
from pathlib import Path

import structlog
from PIL import Image

from app.comfy.client import ComfyClient

logger = structlog.stdlib.get_logger(__name__)

QUALITY = 92
THUMB_QUALITY = 85
THUMB_EDGES = {"small": 384, "medium": 768}  # longest edge in px
# Each conversion holds a decoded image (~75 MB at 17 MP); four at once fit the NAS.
CONCURRENCY = 4
THUMB_CACHE_BYTES = 64 * 1024 * 1024
DAY_SECONDS = 24 * 60 * 60


def jpg_name(ref: dict) -> str:
    """The PNG's folders without the top one, joined by '-', then its name: one flat folder."""
    folders = [p for p in re.split(r"[\\/]", ref["subfolder"]) if p][1:]
    return "-".join([*folders, Path(ref["filename"]).stem]) + ".jpg"


def _encode(png: bytes) -> bytes:
    with Image.open(io.BytesIO(png)) as img:
        out = io.BytesIO()
        img.convert("RGB").save(
            out, format="JPEG", quality=QUALITY, subsampling="4:2:0"
        )
    return out.getvalue()


def _shrink(path: Path, edge: int) -> bytes:
    with Image.open(path) as img:
        # Decode at a reduced scale first: a fraction of the work of a full decode.
        img.draft("RGB", (edge, edge))
        img.thumbnail((edge, edge))
        out = io.BytesIO()
        img.convert("RGB").save(out, format="JPEG", quality=THUMB_QUALITY)
    return out.getvalue()


def _sweep(directory: Path, keep_days: int) -> int:
    cutoff = time.time() - keep_days * DAY_SECONDS
    removed = 0
    for path in directory.glob("*.jpg"):
        if path.stat().st_mtime < cutoff:
            path.unlink(missing_ok=True)
            removed += 1
    return removed


class JpgStore:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._slots = asyncio.Semaphore(CONCURRENCY)
        self._pending: dict[object, asyncio.Task] = {}
        self._thumbs: OrderedDict[tuple[str, str], bytes] = OrderedDict()
        self._thumb_bytes = 0

    def path(self, ref: dict) -> Path:
        return self.directory / jpg_name(ref)

    def has(self, ref: dict) -> bool:
        return self.path(ref).is_file()

    async def full(self, ref: dict, comfy: ComfyClient) -> Path:
        """The full-size JPEG, made from the PNG the first time it is asked for."""
        path = self.path(ref)
        if path.is_file():
            return path
        return await self._shared(path, lambda: self._make(path, ref, comfy))

    async def thumb(self, ref: dict, size: str, comfy: ComfyClient) -> bytes:
        key = (jpg_name(ref), size)
        data = self._thumbs.get(key)
        if data is not None:
            self._thumbs.move_to_end(key)
            return data
        return await self._shared(key, lambda: self._make_thumb(key, ref, comfy))

    def sweep(self, keep_days: int) -> int:
        """Delete JPEGs not written for keep_days; returns how many went."""
        if not self.directory.is_dir():
            return 0
        return _sweep(self.directory, keep_days)

    async def _shared(self, key, make):
        task = self._pending.get(key)
        if task is None:
            task = asyncio.create_task(make())
            self._pending[key] = task
            task.add_done_callback(lambda _: self._pending.pop(key, None))
        return await asyncio.shield(task)

    async def _make(self, path: Path, ref: dict, comfy: ComfyClient) -> Path:
        # Fetching counts against the limit too, or every queued request would hold its PNG.
        async with self._slots:
            started = time.perf_counter()
            upstream = await comfy.stream_view(ref)
            try:
                png = await upstream.aread()
            finally:
                await upstream.aclose()
            data = await asyncio.to_thread(_encode, png)
            self.directory.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(".part")
            await asyncio.to_thread(partial.write_bytes, data)
            partial.replace(path)
        logger.info(
            "jpg ready",
            name=path.name,
            png_bytes=len(png),
            jpg_bytes=len(data),
            seconds=round(time.perf_counter() - started, 2),
        )
        return path

    async def _make_thumb(
        self, key: tuple[str, str], ref: dict, comfy: ComfyClient
    ) -> bytes:
        full = await self.full(ref, comfy)
        data = await asyncio.to_thread(_shrink, full, THUMB_EDGES[key[1]])
        self._thumbs[key] = data
        self._thumb_bytes += len(data)
        while self._thumb_bytes > THUMB_CACHE_BYTES:
            _, dropped = self._thumbs.popitem(last=False)
            self._thumb_bytes -= len(dropped)
        return data
