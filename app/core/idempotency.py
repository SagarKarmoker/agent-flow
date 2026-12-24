import hashlib
import json


def generate_request_hash(payload: dict) -> str:
    """
    Generate a hash for the given request payload.

    Args:
        payload (dict): The request payload.    
        """
    # Convert the payload to a JSON string and encode it to bytes
    payload_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")

    # Generate a SHA256 hash of the payload bytes
    request_hash = hashlib.sha256(payload_bytes).hexdigest()

    return request_hash 