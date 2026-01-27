"""
Pytest configuration and shared fixtures.

This module provides fixtures for:
- Flask application with test configuration
- Flask test client for HTTP requests
- Database setup and cleanup with transaction rollback
- Test user creation
- JWT token generation
- Authenticated request helpers
"""

import pytest
import bcrypt
import sqlalchemy
from datetime import datetime, timedelta
from flask import Flask
from flask.testing import FlaskClient
from flask_jwt_extended import create_access_token
from src.app import create_app
from src.config import TestingConfig
from src.extensions import db as _db
from src.users.users_model import User
from src.task.task_model import Task


@pytest.fixture(scope='session')
def app() -> Flask:
    """
    Create Flask application with test configuration.

    This fixture is session-scoped, meaning the application is created once
    per test session and reused across all tests for performance.

    Returns:
        Flask application configured for testing
    """
    app = create_app(TestingConfig)

    # Establish an application context for the test session
    ctx = app.app_context()
    ctx.push()

    yield app

    ctx.pop()


@pytest.fixture(scope='session')
def _db_setup(app: Flask):
    """
    Set up the test database schema.

    This fixture creates all tables at the start of the test session
    and drops them at the end. It's session-scoped for performance.

    Args:
        app: Flask application fixture
    """
    # Create all tables
    _db.create_all()

    yield _db

    # Drop all tables after test session
    _db.drop_all()


@pytest.fixture(scope='function')
def db(app: Flask, _db_setup):
    """
    Provide a clean database for each test function.

    This fixture ensures database isolation between tests by truncating
    all tables after each test.

    Args:
        app: Flask application fixture
        _db_setup: Database setup fixture

    Returns:
        SQLAlchemy database instance
    """
    yield _db

    # Clean up database after test by deleting all rows from all tables
    # This ensures test isolation without complex transaction handling
    _db.session.remove()

    # Delete all data from tables in correct order (respecting foreign keys)
    # Tasks don't have foreign keys, users don't have foreign keys
    # So we can delete in any order, but it's good practice to do it explicitly
    with _db.engine.connect() as connection:
        with connection.begin():
            # Disable foreign key checks temporarily for faster deletion
            connection.execute(sqlalchemy.text("SET session_replication_role = 'replica';"))
            connection.execute(sqlalchemy.text('TRUNCATE TABLE task RESTART IDENTITY CASCADE;'))
            connection.execute(sqlalchemy.text('TRUNCATE TABLE "user" RESTART IDENTITY CASCADE;'))
            connection.execute(sqlalchemy.text("SET session_replication_role = 'origin';"))


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    """
    Provide Flask test client for making HTTP requests.

    The test client allows making requests to the application
    without running a real HTTP server.

    Args:
        app: Flask application fixture

    Returns:
        Flask test client
    """
    return app.test_client()


@pytest.fixture
def user_factory(db):
    """
    Factory fixture for creating test users.

    This fixture returns a function that creates users with hashed passwords.
    Multiple users can be created in a single test by calling this function
    multiple times.

    Args:
        db: Database fixture

    Returns:
        Function that creates and returns a User instance

    Example:
        user1 = user_factory(username='alice', password='password123')
        user2 = user_factory(username='bob', password='securepass')
    """
    def _create_user(username: str = 'testuser', password: str = 'TestPass123!') -> User:
        """
        Create a test user with hashed password.

        Args:
            username: Username for the user (must be unique)
            password: Plain text password to be hashed

        Returns:
            Created User instance
        """
        # Hash the password using bcrypt
        password_hash = bcrypt.hashpw(
            password.encode('utf-8'),
            bcrypt.gensalt(rounds=4)  # Use fewer rounds for test speed
        ).decode('utf-8')

        user = User(
            username=username,
            password_hash=password_hash
        )
        db.session.add(user)
        db.session.commit()

        # Store plain password on user object for test convenience
        # This is ONLY for testing - never do this in production!
        user._test_password = password

        return user

    return _create_user


@pytest.fixture
def test_user(user_factory) -> User:
    """
    Create a default test user.

    Convenience fixture that creates a single test user with default credentials.

    Args:
        user_factory: User factory fixture

    Returns:
        User instance with username='testuser' and password='TestPass123!'
    """
    return user_factory(username='testuser', password='TestPass123!')


@pytest.fixture
def token_factory(app: Flask):
    """
    Factory fixture for generating JWT tokens.

    This fixture returns a function that creates JWT tokens for users.
    Supports creating both valid tokens and expired tokens for testing.

    Args:
        app: Flask application fixture

    Returns:
        Function that creates JWT tokens

    Example:
        valid_token = token_factory(user_id='123', username='alice')
        expired_token = token_factory(user_id='456', expired=True)
    """
    def _create_token(
        user_id: str,
        username: str = 'testuser',
        expired: bool = False,
        expires_delta: timedelta = None
    ) -> str:
        """
        Create a JWT token for testing.

        Args:
            user_id: User ID to include in token identity
            username: Username to include in token claims
            expired: If True, create an already-expired token
            expires_delta: Custom expiration time delta

        Returns:
            JWT token string
        """
        # Prepare additional claims
        additional_claims = {
            'username': username
        }

        # Handle expired token creation
        if expired:
            expires_delta = timedelta(seconds=-1)
        elif expires_delta is None:
            expires_delta = timedelta(seconds=app.config['JWT_ACCESS_TOKEN_EXPIRES'])

        # Create the token
        with app.app_context():
            token = create_access_token(
                identity=str(user_id),
                additional_claims=additional_claims,
                expires_delta=expires_delta
            )

        return token

    return _create_token


@pytest.fixture
def auth_headers(test_user, token_factory):
    """
    Generate authentication headers for the default test user.

    Convenience fixture that provides ready-to-use Authorization headers
    for authenticated requests.

    Args:
        test_user: Test user fixture
        token_factory: Token factory fixture

    Returns:
        Dictionary with Authorization header containing Bearer token

    Example:
        response = client.post('/task', json=data, headers=auth_headers)
    """
    token = token_factory(user_id=str(test_user.id), username=test_user.username)
    return {
        'Authorization': f'Bearer {token}'
    }


@pytest.fixture
def task_factory(db):
    """
    Factory fixture for creating test tasks.

    This fixture returns a function that creates tasks with customizable attributes.

    Args:
        db: Database fixture

    Returns:
        Function that creates and returns a Task instance

    Example:
        task1 = task_factory(title='Test Task', status='TO_DO')
        task2 = task_factory(title='Another Task', status='DONE')
    """
    def _create_task(
        title: str = 'Test Task',
        description: str = 'Test task description for testing purposes',
        status: str = 'TO_DO',
        expiration_date: datetime = None
    ) -> Task:
        """
        Create a test task.

        Args:
            title: Task title
            description: Task description
            status: Task status (TO_DO, IN_PROGRESS, DONE)
            expiration_date: Task expiration date (defaults to 7 days from now)

        Returns:
            Created Task instance
        """
        if expiration_date is None:
            expiration_date = datetime.utcnow() + timedelta(days=7)

        task = Task(
            title=title,
            description=description,
            status=status,
            expiration_date=expiration_date
        )
        db.session.add(task)
        db.session.commit()

        return task

    return _create_task


@pytest.fixture
def authenticated_client(client: FlaskClient, auth_headers):
    """
    Provide a test client with a helper method for authenticated requests.

    This fixture wraps the Flask test client and adds authentication headers
    automatically to requests made with the auth_* methods.

    Args:
        client: Flask test client
        auth_headers: Authentication headers fixture

    Returns:
        Test client with authentication capabilities

    Example:
        response = authenticated_client.auth_post('/task', json=data)
        response = authenticated_client.auth_get('/task/123')
    """
    class AuthenticatedClient:
        def __init__(self, client, headers):
            self._client = client
            self._headers = headers

        def auth_get(self, *args, **kwargs):
            """Make authenticated GET request."""
            kwargs.setdefault('headers', {}).update(self._headers)
            return self._client.get(*args, **kwargs)

        def auth_post(self, *args, **kwargs):
            """Make authenticated POST request."""
            kwargs.setdefault('headers', {}).update(self._headers)
            return self._client.post(*args, **kwargs)

        def auth_put(self, *args, **kwargs):
            """Make authenticated PUT request."""
            kwargs.setdefault('headers', {}).update(self._headers)
            return self._client.put(*args, **kwargs)

        def auth_delete(self, *args, **kwargs):
            """Make authenticated DELETE request."""
            kwargs.setdefault('headers', {}).update(self._headers)
            return self._client.delete(*args, **kwargs)

        # Pass through other methods to the underlying client
        def __getattr__(self, name):
            return getattr(self._client, name)

    return AuthenticatedClient(client, auth_headers)
