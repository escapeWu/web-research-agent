# Technical Constraints

## Database Constraints

### SQLite Configuration
- **WAL Mode**: MUST enable `PRAGMA journal_mode=WAL` for concurrent read/write
- **Connection Args**: MUST set `check_same_thread=False` for FastAPI compatibility
- **Async Driver**: MUST use `sqlite+aiosqlite://` connection string
- **File Location**: Database file at `data/research_agent.db`

### SQLAlchemy Configuration
```python
# Required settings
connect_args = {"check_same_thread": False}
engine = create_async_engine(
    "sqlite+aiosqlite:///data/research_agent.db",
    connect_args=connect_args,
    echo=False  # Set True for debugging
)
```

### Alembic Migration
- **Batch Mode**: MUST use `render_as_batch=True` for SQLite ALTER TABLE support
- **Migration Location**: `backend/db/migrations/`

---

## API Constraints

### Endpoint Prefix
- All config endpoints under `/api/config/`

### Response Codes
| Operation | Success | Error |
|-----------|---------|-------|
| GET list  | 200     | 500   |
| GET one   | 200     | 404, 500 |
| POST      | 201     | 400, 409, 500 |
| PUT       | 200     | 400, 404, 500 |
| DELETE    | 204     | 404, 500 |

### Validation
- Agent name: alphanumeric + hyphen, 3-50 chars
- Tools: must be from allowed list
- Model: must be haiku | sonnet | opus

---

## AgentManager Constraints

### Loading Priority
1. Database configurations (primary)
2. Hardcoded defaults (fallback)

### Refresh Behavior
- `reload_configs()` is NOT atomic - brief inconsistency possible
- Existing running agents continue with old config
- New agent spawns use updated config

### Caching
- Config cached in memory after load
- Cache TTL: until explicit refresh or restart

---

## Frontend Constraints

### State Management
- Config store separate from agent runtime store
- Optimistic updates for better UX
- Error rollback on API failure

### Form Validation
- Client-side validation matches server rules
- Prevent submission of invalid data

### UI/UX
- Modal dialogs for create/edit
- Confirmation for delete
- Toast notifications for success/error
