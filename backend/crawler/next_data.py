"""Parse Next.js __NEXT_DATA__ JSON embedded in HTML."""

from __future__ import annotations

import json
import re
from typing import Any

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>',
    re.DOTALL,
)


def extract_next_data(html: str) -> dict[str, Any]:
    m = _NEXT_DATA_RE.search(html)
    if not m:
        raise ValueError("No __NEXT_DATA__ script found in HTML")
    return json.loads(m.group(1))
