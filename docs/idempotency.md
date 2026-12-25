```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as PostgreSQL

    A->>DB: INSERT idempotency key
    DB-->>A: Insert successful
    B->>DB: INSERT same key
    Note over B,DB: Waits for A's transaction
    A->>DB: Create conversation and message
    A->>DB: Save response
    A->>DB: COMMIT
    DB-->>B: Conflict, no insert
    B->>DB: SELECT existing record
    DB-->>B: Original response
    B-->>B: Replay response

```

## Postman verification

Import [`../postman/idempotency.postman_collection.json`](../postman/idempotency.postman_collection.json)
into Postman and run the full collection in order. It registers a fresh test
user, performs Tests A, B, and C, then verifies that only the original
conversation and message were created.

The collection defaults to `http://127.0.0.1:8000`; update its `baseUrl`
collection variable if the API is running elsewhere. Apply database
migrations and start the API before running the collection.