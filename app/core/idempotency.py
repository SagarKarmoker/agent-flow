import hashlib
import json
from typing import Any


def generate_request_hash(payload: dict[str, Any]) -> str:
    canonical_paylaod = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    
    return hashlib.sha256(canonical_paylaod.encode("utf-8")).hexdigest()