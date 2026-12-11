# Sequence diagrams (Phase 1)

## Opening the application: health check

```mermaid
sequenceDiagram
    actor User
    participant B as Browser
    participant R as React app
    participant X as Axios client
    participant F as Flask /api/v1
    participant C as health_controller
    participant S as HealthService
    participant M as DatabaseManager
    participant D as SQLite

    User->>B: Open application
    B->>R: Load frontend
    R->>X: api.health()
    X->>F: GET /api/v1/health
    F->>C: health()
    C->>S: check_application()
    S->>M: is_connected()
    M->>D: SELECT 1
    alt database reachable
        D-->>M: row
        M-->>S: true
        S-->>C: status healthy, database connected
        C-->>X: 200 JSON
        X-->>R: health data
        R-->>User: "API healthy · database connected"
    else database error
        D--xM: error
        M-->>S: false
        S-->>C: status unhealthy, database disconnected
        C-->>X: 503 JSON
        X-->>R: health data (503 accepted)
        R-->>User: "API unhealthy · database disconnected"
    else backend not running
        X--xR: network or proxy error
        R-->>User: Error notice with Retry
    end
```

## Recording a research question

```mermaid
sequenceDiagram
    actor User
    participant R as Search page
    participant X as Axios client
    participant C as query_controller
    participant V as validation
    participant S as QueryService
    participant Q as QueryRepository
    participant D as SQLite

    User->>R: Submit question
    R->>X: api.createQuery(text)
    X->>C: POST /api/v1/queries
    C->>V: required_text(body, "text", 1000)
    alt invalid input
        V--xC: ValidationError
        C-->>X: 400 error JSON
        X-->>R: Error(message)
        R-->>User: Error notice
    else valid
        V-->>C: cleaned text
        C->>S: record(text)
        S->>Q: create(text)
        Q->>D: INSERT (transaction)
        D-->>Q: row
        Q-->>S: ResearchQuery
        S-->>C: ResearchQuery
        C-->>X: 201 JSON
        X-->>R: query
        R-->>User: Updated history
    end
```
