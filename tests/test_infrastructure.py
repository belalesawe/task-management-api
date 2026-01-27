"""
Infrastructure smoke tests.

These tests verify that the test infrastructure is working correctly:
- Flask application creation
- Test client functionality
- Database fixtures and isolation
- User creation fixtures
- JWT token generation
"""

import pytest
from datetime import datetime, timedelta
from src.users.users_model import User
from src.task.task_model import Task
from src.extensions import db


@pytest.mark.unit
def test_app_fixture(app):
    """Test that Flask application fixture is created correctly."""
    assert app is not None
    assert app.config['TESTING'] is True
    assert 'tasks_test' in app.config['SQLALCHEMY_DATABASE_URI']


@pytest.mark.unit
def test_client_fixture(client):
    """Test that Flask test client fixture works."""
    assert client is not None
    # The client should be able to make requests (even if routes don't exist yet)
    response = client.get('/nonexistent')
    # We expect 404 since route doesn't exist, but this proves client works
    assert response.status_code == 404


@pytest.mark.database
def test_database_fixture(db):
    """Test that database fixture provides a working database."""
    assert db is not None
    # Database should be empty at start of test
    user_count = db.session.query(User).count()
    assert user_count == 0


@pytest.mark.database
def test_database_isolation(db, user_factory):
    """Test that database changes are isolated between tests."""
    # Create a user in this test
    user = user_factory(username='isolation_test')
    assert user.id is not None

    # Verify user exists in database within this test
    found_user = db.session.query(User).filter_by(username='isolation_test').first()
    assert found_user is not None
    assert found_user.username == 'isolation_test'


@pytest.mark.database
def test_database_isolation_verification(db):
    """Verify that previous test's data was rolled back."""
    # This test runs after test_database_isolation
    # The user created in that test should NOT exist due to transaction rollback
    user_count = db.session.query(User).count()
    assert user_count == 0

    found_user = db.session.query(User).filter_by(username='isolation_test').first()
    assert found_user is None


@pytest.mark.unit
def test_user_factory(user_factory, db):
    """Test that user factory creates users correctly."""
    user = user_factory(username='factory_test', password='TestPassword123')

    assert user.id is not None
    assert user.username == 'factory_test'
    assert user.password_hash is not None
    assert user.password_hash != 'TestPassword123'  # Password should be hashed
    assert user._test_password == 'TestPassword123'  # Test helper attribute

    # Verify user is in database
    found_user = db.session.query(User).filter_by(username='factory_test').first()
    assert found_user is not None
    assert found_user.id == user.id


@pytest.mark.unit
def test_user_factory_multiple_users(user_factory, db):
    """Test that user factory can create multiple users."""
    user1 = user_factory(username='user1', password='pass1')
    user2 = user_factory(username='user2', password='pass2')

    assert user1.id != user2.id
    assert user1.username == 'user1'
    assert user2.username == 'user2'

    # Verify both users are in database
    user_count = db.session.query(User).count()
    assert user_count == 2


@pytest.mark.unit
def test_test_user_fixture(test_user):
    """Test that default test user fixture works."""
    assert test_user is not None
    assert test_user.username == 'testuser'
    assert test_user._test_password == 'TestPass123!'


@pytest.mark.unit
def test_token_factory(token_factory, test_user, app):
    """Test that token factory creates valid JWT tokens."""
    token = token_factory(user_id=str(test_user.id), username=test_user.username)

    assert token is not None
    assert isinstance(token, str)
    assert len(token) > 0

    # JWT tokens have 3 parts separated by dots
    parts = token.split('.')
    assert len(parts) == 3


@pytest.mark.unit
def test_token_factory_expired(token_factory, test_user):
    """Test that token factory can create expired tokens."""
    expired_token = token_factory(
        user_id=str(test_user.id),
        username=test_user.username,
        expired=True
    )

    assert expired_token is not None
    assert isinstance(expired_token, str)


@pytest.mark.unit
def test_auth_headers_fixture(auth_headers):
    """Test that auth_headers fixture provides correct format."""
    assert auth_headers is not None
    assert 'Authorization' in auth_headers
    assert auth_headers['Authorization'].startswith('Bearer ')


@pytest.mark.unit
def test_task_factory(task_factory, db):
    """Test that task factory creates tasks correctly."""
    task = task_factory(
        title='Test Task',
        description='Test Description',
        status='TO_DO'
    )

    assert task.id is not None
    assert task.title == 'Test Task'
    assert task.description == 'Test Description'
    assert task.status == 'TO_DO'
    assert task.expiration_date is not None

    # Verify task is in database
    found_task = db.session.query(Task).filter_by(title='Test Task').first()
    assert found_task is not None
    assert found_task.id == task.id


@pytest.mark.unit
def test_task_factory_defaults(task_factory):
    """Test that task factory uses sensible defaults."""
    task = task_factory()

    assert task.title == 'Test Task'
    assert task.description == 'Test task description for testing purposes'
    assert task.status == 'TO_DO'
    assert task.expiration_date is not None
    # Expiration should be roughly 7 days from now
    expected_date = datetime.utcnow() + timedelta(days=7)
    time_diff = abs((task.expiration_date - expected_date).total_seconds())
    assert time_diff < 60  # Within 1 minute


@pytest.mark.integration
def test_authenticated_client(authenticated_client):
    """Test that authenticated client fixture works."""
    assert authenticated_client is not None
    assert hasattr(authenticated_client, 'auth_get')
    assert hasattr(authenticated_client, 'auth_post')
    assert hasattr(authenticated_client, 'auth_put')
    assert hasattr(authenticated_client, 'auth_delete')


@pytest.mark.integration
def test_authenticated_client_has_client_methods(authenticated_client):
    """Test that authenticated client still has underlying client methods."""
    # Should pass through to underlying client
    assert hasattr(authenticated_client, 'get')
    assert hasattr(authenticated_client, 'post')
    assert hasattr(authenticated_client, 'put')
    assert hasattr(authenticated_client, 'delete')
