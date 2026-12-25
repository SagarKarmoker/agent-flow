```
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