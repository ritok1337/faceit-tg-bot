"""Resolve FACEIT video page links to direct MP4 URLs.

FACEIT video pages (faceit.com/.../videos/<clip_id>) are JS apps served by
Allstar. The public FACEIT API returns clip metadata, and the actual MP4
lives on the Allstar CDN with a predictable path derived from the
thumbnail URL.
"""

import re

import aiohttp

FACEIT_CLIP_API = "https://www.faceit.com/api/allstar/v1/clips/{clip_id}"

# Matches faceit.com video links in any locale, e.g.
# https://www.faceit.com/en/players/JIygoBOJIk/videos/6b15a728df365086d8b61361
FACEIT_VIDEO_RE = re.compile(
    r"https?://(?:www\.)?faceit\.com/\S*?/videos/([0-9a-f]{24})", re.IGNORECASE
)

# Folder prefix of the Allstar CDN, taken from the thumbnail URL, e.g.
# https://media2.allstar.gg/646f50d9c2a840457c8c7bec/thumbs/<id>_thumb.jpg
ALLSTAR_CDN_RE = re.compile(r"(https://media\d*\.allstar\.gg/[^/]+/)")


def extract_clip_ids(text: str) -> list[str]:
    """Return unique clip IDs from a message text, preserving order."""
    seen = set()
    ids = []
    for match in FACEIT_VIDEO_RE.finditer(text or ""):
        clip_id = match.group(1)
        if clip_id not in seen:
            seen.add(clip_id)
            ids.append(clip_id)
    return ids


async def resolve_clip(
    session: aiohttp.ClientSession, clip_id: str
) -> dict | None:
    """Resolve a clip ID to its direct MP4 URL and metadata.

    Returns None when the clip is missing, not processed yet, or the
    CDN layout is not recognised.
    """
    async with session.get(FACEIT_CLIP_API.format(clip_id=clip_id)) as resp:
        if resp.status != 200:
            return None
        data = await resp.json(content_type=None)

    payload = data.get("payload") or {}
    if payload.get("status") not in (None, "CLIP_STATUS_PROCESSED"):
        return None

    cdn_match = ALLSTAR_CDN_RE.match(payload.get("thumbnail_url") or "")
    if not cdn_match:
        return None

    return {
        "url": f"{cdn_match.group(1)}clips/{clip_id}.mp4",
        "title": payload.get("title") or "FACEIT clip",
        "map": payload.get("map"),
        "round": payload.get("faceit_round"),
        "views": payload.get("views"),
    }


async def head_content_length(
    session: aiohttp.ClientSession, url: str
) -> int | None:
    """Return the remote file size in bytes, or None if unknown."""
    try:
        async with session.head(url, allow_redirects=True) as resp:
            if resp.status != 200:
                return None
            length = resp.headers.get("Content-Length")
            return int(length) if length else None
    except (aiohttp.ClientError, ValueError):
        return None
