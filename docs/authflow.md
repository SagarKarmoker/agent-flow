```
flowchart TD
    A[Client Request] --> B[Authorization: Bearer JWT]
    B --> C[FastAPI get_current_user]
    C --> D[Verify JWT Signature]
    D --> E{Token Valid?}
    E -->|No| F[401 Unauthorized]
    E -->|Yes| G[Extract user_id from sub]
    G --> H[Load User from PostgreSQL]
    H --> I{User Exists and Active?}
    I -->|No| F
    I -->|Yes| J[Protected API Endpoint]
    J --> K[Service Layer]
    K --> L[Repository Layer]

```