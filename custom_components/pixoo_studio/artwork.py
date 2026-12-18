"""Restrict artwork requests to local Home Assistant image endpoints."""

import re

PROXY = re.compile(
    r"/api/(?:media_player_proxy|image_proxy)/[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+(?:\?[^#\s\\]*)?"
)


def source(attrs, attribute):
    candidates = (
        (attribute,) if attribute else ("entity_picture_local", "entity_picture")
    )
    for field in candidates:
        url = attrs.get(field)
        if isinstance(url, str) and PROXY.fullmatch(url):
            return (
                url,
                str(attrs.get("media_content_id")),
                str(attrs.get("media_title")),
            )
    return None
