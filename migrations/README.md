# Database Migrations

This directory contains Alembic migration scripts for the Flask application, managed by Flask-Migrate.

## Migration Order

Migrations must be applied in chronological order:

1. **20170126_task_table.py** - Creates the `task` table with UUID support
   - Creates the `uuid-ossp` PostgreSQL extension
   - Creates task table with id, title, description, status, expiration_date columns
   - Sets default status to 'TO_DO'

2. **20170131_user_table.py** - Creates the `user` table
   - Creates user table with id, username, password_hash columns
   - Adds unique constraint on username

## Running Migrations

To apply migrations:

```bash
flask db upgrade
```

To revert migrations:

```bash
flask db downgrade
```

To check current migration status:

```bash
flask db current
```

## Migration Correspondence

These Alembic migrations replicate the behavior of the original TypeORM migrations:

- `20170126_task_table.py` ← `1706392503955-task-table.ts`
- `20170131_user_table.py` ← `1706614677285-user-table.ts`

## Database Schema

### Task Table

| Column          | Type                      | Constraints                          |
|-----------------|---------------------------|--------------------------------------|
| id              | UUID                      | PRIMARY KEY, DEFAULT uuid_generate_v4() |
| title           | VARCHAR(256)              | NOT NULL                             |
| description     | VARCHAR(512)              | NULL                                 |
| status          | VARCHAR(50)               | NOT NULL, DEFAULT 'TO_DO'            |
| expiration_date | TIMESTAMP WITH TIME ZONE  | NOT NULL                             |

### User Table

| Column        | Type         | Constraints                          |
|---------------|--------------|--------------------------------------|
| id            | UUID         | PRIMARY KEY, DEFAULT uuid_generate_v4() |
| username      | VARCHAR(256) | NOT NULL, UNIQUE                     |
| password_hash | VARCHAR(256) | NOT NULL                             |

## Notes

- UUID generation uses PostgreSQL's `uuid-ossp` extension
- Status field stores string values ('TO_DO', 'IN_PROGRESS', 'DONE')
- Password hashes are stored using bcrypt with 10 rounds
- All timestamps are timezone-aware (timestamptz)
