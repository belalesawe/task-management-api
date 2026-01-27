# Task Management API

A Flask-based REST API for task management with JWT authentication. This project is a modernized Python implementation of a task management system, using Flask 3, PostgreSQL, and a layered architecture.

## Features

- **User Management**: User registration with password hashing (bcrypt)
- **Authentication**: JWT-based authentication for secure API access
- **Task CRUD Operations**: Create, read, update, and delete tasks
- **Task Filtering**: Search tasks by title and status
- **API Documentation**: Auto-generated Swagger UI documentation
- **Database Migrations**: Flask-Migrate for database schema management
- **Comprehensive Testing**: pytest-based test suite with fixtures and helpers

## Tech Stack

- **Web Framework**: Flask 3.0.x with Flask-RESTX
- **Database**: PostgreSQL with SQLAlchemy 2.0.x
- **Authentication**: Flask-JWT-Extended with bcrypt password hashing
- **Validation**: Marshmallow 3.21.x
- **Testing**: pytest 8.3.x with pytest-flask
- **Migrations**: Flask-Migrate (Alembic)

## Project Structure

```
task-management-api/
├── src/
│   ├── app.py              # Application factory
│   ├── config.py           # Configuration classes
│   ├── extensions.py       # Flask extension instances
│   ├── errors.py           # Error handlers
│   ├── auth/               # Authentication module
│   ├── users/              # User management module
│   ├── task/               # Task management module
│   └── db/                 # Database utilities
├── tests/
│   ├── conftest.py         # Pytest fixtures and configuration
│   └── test_*.py           # Test modules
├── migrations/             # Database migration scripts
├── requirements.txt        # Python dependencies
├── pytest.ini             # Pytest configuration
└── .env.example           # Environment variables template
```

## Setup Instructions

### Prerequisites

- Python 3.10.x or higher
- PostgreSQL 14+
- pip (Python package manager)

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd task-management-api
```

2. Create and activate a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your database credentials and JWT secret
```

Required environment variables:
- `DB_HOST`: PostgreSQL host (default: localhost)
- `DB_PORT`: PostgreSQL port (default: 5432)
- `DB_USERNAME`: Database username
- `DB_PASSWORD`: Database password
- `DB_NAME`: Database name (default: tasks)
- `JWT_SECRET`: Secret key for JWT token signing
- `JWT_EXPIRATION_TIME`: Token expiration in seconds (default: 3600)
- `BCRYPT_ROUNDS`: Bcrypt hash rounds (default: 10)

5. Set up the database:
```bash
# Create the database (if not exists)
createdb tasks

# Run migrations
flask db upgrade
```

### Running the Application

Development mode:
```bash
flask --app src.app:create_app run --debug
```

Or with custom port:
```bash
python -m src.app  # Runs on port 3000
```

The API will be available at `http://localhost:5000` (or configured port).

Access the Swagger UI documentation at `http://localhost:5000/docs`.

## Testing

### Test Infrastructure

The project includes comprehensive pytest-based test infrastructure with:

- **Application Fixtures**: Flask app and test client for making HTTP requests
- **Database Fixtures**: Automatic database setup/teardown with transaction rollback for isolation
- **User Fixtures**: Factory functions for creating test users with hashed passwords
- **JWT Fixtures**: Token generation helpers for authentication testing
- **Task Fixtures**: Factory functions for creating test tasks
- **Authenticated Client**: Helper fixture for making authenticated requests

### Test Database Setup

Before running tests, you need to create the test database:

```bash
# Create the test database (one-time setup)
createdb tasks_test

# Optional: Run migrations for the test database if needed
export FLASK_APP=src.app:create_app
flask db upgrade
```

The test infrastructure uses a separate database (`tasks_test`) to ensure tests don't interfere with development data. The database will be automatically populated with the required schema when tests run.

You can customize the test database name using environment variables:
```bash
export TEST_DB_NAME=my_custom_test_db
```

### Running Tests

Run all tests:
```bash
pytest
```

Run tests with coverage:
```bash
pytest --cov=src --cov-report=html
```

Run specific test categories:
```bash
pytest -m unit           # Run only unit tests
pytest -m integration    # Run only integration tests
pytest -m database       # Run only database tests
pytest -m auth           # Run only auth tests
```

Run tests in verbose mode:
```bash
pytest -v
```

Run a specific test file:
```bash
pytest tests/test_infrastructure.py
```

Run a specific test:
```bash
pytest tests/test_infrastructure.py::test_app_fixture
```

### Test Configuration

Tests use a separate test database configuration (`TestingConfig`) that:
- Uses a dedicated test database (default: `tasks_test`)
- Reduces bcrypt rounds to 4 for faster test execution
- Sets shorter JWT expiration times for testing token expiry
- Can be overridden via `TEST_DATABASE_URI` environment variable

### Writing Tests

Example test using fixtures:

```python
import pytest

@pytest.mark.integration
def test_create_task(authenticated_client, db):
    """Test creating a new task via API."""
    task_data = {
        'title': 'Test Task',
        'description': 'This is a test task',
        'status': 'TO_DO',
        'expiration_date': '2026-12-31T23:59:59Z'
    }

    response = authenticated_client.auth_post('/task', json=task_data)

    assert response.status_code == 201
    assert response.json['title'] == 'Test Task'
```

### Available Test Fixtures

- `app`: Flask application with test configuration
- `client`: Flask test client for HTTP requests
- `db`: Database session with automatic rollback
- `user_factory(username, password)`: Create test users
- `test_user`: Default test user (username='testuser')
- `token_factory(user_id, username, expired)`: Generate JWT tokens
- `auth_headers`: Authorization headers for test user
- `task_factory(title, description, status, expiration_date)`: Create test tasks
- `authenticated_client`: Test client with auth helper methods

## API Endpoints

### User Management

- `POST /users` - Create a new user
  - Body: `{ "username": "string", "password": "string" }`
  - Returns: `{ "id": "uuid", "username": "string" }`

### Authentication

- `POST /auth/login` - Login and get JWT token
  - Body: `{ "username": "string", "password": "string" }`
  - Returns: `{ "token": "jwt-string", "expiresIn": number }`

### Task Management (Authenticated)

All task endpoints require `Authorization: Bearer <token>` header.

- `POST /task` - Create a new task
- `GET /task/<id>` - Get task by ID
- `GET /task?title=<query>&status=<status>` - Search tasks
- `PUT /task/<id>` - Update task
- `DELETE /task/<id>` - Delete task

## Development

### Database Migrations

Create a new migration:
```bash
flask db migrate -m "Description of changes"
```

Apply migrations:
```bash
flask db upgrade
```

Rollback migration:
```bash
flask db downgrade
```

### Code Style

The project follows:
- PEP 8 style guide for Python code
- Snake_case for Python identifiers
- Comprehensive docstrings for modules, classes, and functions
- Type hints where appropriate

## Architecture

The application follows a layered architecture:

1. **Controller Layer**: Flask-RESTX namespaces handling HTTP requests/responses
2. **Service Layer**: Business logic and orchestration
3. **Data Access Layer**: SQLAlchemy models and database queries
4. **DTO/Validation Layer**: Marshmallow schemas for request/response validation
5. **Auth Layer**: JWT token handling and password hashing
6. **Infrastructure Layer**: App initialization, configuration, error handling

## License

MIT License

## Source

Modernized from: https://github.com/belalesawe/task-management-api.git
