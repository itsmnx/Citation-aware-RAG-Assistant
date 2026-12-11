# Class diagram (Phase 1)

```mermaid
classDiagram
    direction LR

    class create_app {
        <<factory>>
        +create_app(config, db) Flask
    }
    class Config {
        +APP_NAME
        +APP_VERSION
        +API_PREFIX
        +SECRET_KEY
        +DATABASE_URL
        +LOG_LEVEL
        +validate()
        +database_path
        +credential_status() dict
    }
    class TestingConfig
    class Container {
        +db
        +health
        +queries
        +dashboard
    }
    class DatabaseManager {
        +initialize() list
        +get_session()
        +is_connected() bool
        +applied_migrations() list
        +close()
    }
    class BaseRepository~T~ {
        <<abstract>>
        +table
        +get_by_id(id) T
        +delete(id) bool
        +count() int
        #_to_model(row) T*
    }
    class QueryRepository {
        +create(text) ResearchQuery
        +recent(limit) list
    }
    class ResearchQuery {
        +id
        +text
        +created_at
        +to_dict() dict
    }
    class HealthService {
        +check_application() dict
        +check_database() bool
    }
    class QueryService {
        +record(text) ResearchQuery
        +recent(limit) list
        +remove(id)
        +total() int
    }
    class DashboardService {
        +summary() dict
        +status() dict
    }
    class health_controller {
        <<controller>>
        +health()
    }
    class query_controller {
        <<controller>>
        +list_queries()
        +create_query()
        +delete_query(id)
    }
    class dashboard_controller {
        <<controller>>
        +dashboard()
        +status()
    }
    class v1_routes {
        <<routes>>
        +build_v1_blueprint() Blueprint
    }
    class ErrorHandlers {
        <<utils.errors>>
        +handle_api_error()
        +handle_http_error()
        +handle_server_error()
    }
    class ApiError
    class ValidationError
    class NotFoundError

    Config <|-- TestingConfig
    BaseRepository <|-- QueryRepository
    ApiError <|-- ValidationError
    ApiError <|-- NotFoundError

    create_app ..> Config : validates
    create_app ..> DatabaseManager : initialises
    create_app ..> Container : builds
    create_app ..> v1_routes : registers
    create_app ..> ErrorHandlers : registers
    Container o-- HealthService
    Container o-- QueryService
    Container o-- DashboardService
    v1_routes ..> health_controller
    v1_routes ..> query_controller
    v1_routes ..> dashboard_controller
    health_controller ..> HealthService
    query_controller ..> QueryService
    dashboard_controller ..> DashboardService
    HealthService --> DatabaseManager
    DashboardService --> QueryService
    QueryService --> QueryRepository
    QueryRepository ..> ResearchQuery : returns
    BaseRepository --> DatabaseManager
    QueryService ..> NotFoundError : raises
    query_controller ..> ValidationError : raises
```

Frontend counterpart:

```mermaid
classDiagram
    direction LR
    class api {
        <<services/api.js>>
        +health()
        +status()
        +dashboard()
        +listQueries(limit)
        +createQuery(text)
        +deleteQuery(id)
        +toMessage(error) string
    }
    class useApi {
        <<hook>>
        +data
        +error
        +loading
        +reload()
    }
    class HealthProvider {
        <<context>>
    }
    class ThemeProvider {
        <<context>>
    }
    class AppLayout
    class Dashboard
    class Search
    class Settings
    class Placeholder
    class HealthIndicator

    useApi ..> api
    HealthProvider ..> useApi
    AppLayout *-- HealthProvider
    AppLayout ..> HealthIndicator
    Dashboard ..> HealthProvider : useHealth
    Dashboard ..> useApi
    Search ..> useApi
    Settings ..> useApi
    Settings ..> ThemeProvider : useTheme
```

This is the foundation model, not the final domain model. Paper, Document, Chunk, Citation
and the classes that work on them are added in their phases.
