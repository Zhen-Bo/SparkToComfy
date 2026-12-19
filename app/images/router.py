from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import PurePath
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import FileResponse, Response, StreamingResponse

from app import errors
from app.deps import RuntimeDep

router = APIRouter()
CHUNK = 64 * 1024
MONTH_SECONDS = 30 * 24 * 60 * 60
# A promptId, index and size always name the same JPEG bytes, so browsers and Cloudflare keep them.
JPG_CACHE = f"public, max-age={MONTH_SECONDS}, immutable"
# Browsers download the PNG only to save it; Cloudflare alone keeps a copy.
PNG_HEADERS = {
    "Cache-Control": "no-store",
    "Cloudflare-CDN-Cache-Control": f"max-age={MONTH_SECONDS}",
}

Size = Literal["small", "medium", "large", "orig"]


@contextmanager
def _upstream_errors() -> Iterator[None]:
    try:
        yield
    except httpx.HTTPStatusError as err:
        if err.response.status_code == 404:
            raise HTTPException(status_code=404, detail="not_found") from err
        raise HTTPException(status_code=502, detail="comfyui_unreachable") from err
    except httpx.RequestError as err:
        raise HTTPException(status_code=502, detail="comfyui_unreachable") from err


PromptId = Annotated[str, Path(alias="promptId")]
Index = Annotated[int, Query(ge=0)]


@router.get(
    "/images/{promptId}",
    response_class=StreamingResponse,
    tags=["images"],
    summary="Get an output image as a JPEG, or the original PNG",
    description=(
        "index selects which output of the job to return, default 0. size=large, the default, is "
        "a full-size JPEG at quality 92, made from the PNG on first request and kept on this "
        "service's disk. size=small and size=medium are JPEGs at most 384 and 768 px on their "
        "longest edge. size=orig is the original PNG with its metadata, streamed from ComfyUI."
    ),
    responses={
        200: {"content": {"image/*": {}}, "description": "Image bytes"},
        **errors.responses(404, 422, 502),
    },
)
async def get_image(
    prompt_id: PromptId,
    rt: RuntimeDep,
    index: Index = 0,
    size: Annotated[Size, Query()] = "large",
):
    ref = await _ref(rt, prompt_id, index)
    if size == "orig":
        return await _png(ref, rt)

    with _upstream_errors():
        if size == "large":
            path = await rt.jpgs.full(ref, rt.comfy)
            return FileResponse(
                path,
                media_type="image/jpeg",
                filename=PurePath(ref["filename"]).with_suffix(".jpg").name,
                content_disposition_type="inline",
                headers={"Cache-Control": JPG_CACHE},
            )
        data = await rt.jpgs.thumb(ref, size, rt.comfy)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": JPG_CACHE})


@router.head(
    "/images/{promptId}",
    tags=["images"],
    summary="Check whether an output image can be served",
    description=(
        "Answers 200 when the image of this size can be served, 404 when its files are gone and "
        "502 when ComfyUI is unreachable; sends no body. A JPEG already on this service's disk "
        "answers 200 without asking ComfyUI; size=orig always asks ComfyUI for the PNG."
    ),
    responses=errors.responses(404, 422, 502),
)
async def probe_image(
    prompt_id: PromptId,
    rt: RuntimeDep,
    index: Index = 0,
    size: Annotated[Size, Query()] = "large",
) -> Response:
    ref = await _ref(rt, prompt_id, index)
    if size == "orig" or not rt.jpgs.has(ref):
        with _upstream_errors():
            await rt.comfy.check_view(ref)
    return Response(headers={"Cache-Control": "no-store"})


async def _ref(rt, prompt_id: str, index: int) -> dict:
    ref = await rt.db.get_image_ref(prompt_id, index)
    if ref is None:
        raise HTTPException(status_code=404, detail="not_found")
    return ref


async def _png(ref: dict, rt) -> StreamingResponse:
    with _upstream_errors():
        upstream = await rt.comfy.stream_view(ref)

    async def stream():
        try:
            async for chunk in upstream.aiter_bytes(CHUNK):
                yield chunk
        finally:
            await upstream.aclose()

    headers = {
        "Content-Disposition": f'inline; filename="{ref["filename"]}"',
        **PNG_HEADERS,
    }
    # aiter_bytes decodes any Content-Encoding, so the upstream length only fits unencoded bodies.
    if (
        "Content-Length" in upstream.headers
        and "Content-Encoding" not in upstream.headers
    ):
        headers["Content-Length"] = upstream.headers["Content-Length"]
    return StreamingResponse(
        stream(),
        media_type=upstream.headers.get("Content-Type", "application/octet-stream"),
        headers=headers,
    )
