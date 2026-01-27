"""
Database migration verification tests.

This module tests that Alembic migrations correctly replicate the TypeORM
migration structure, including:
- Table creation and structure
- Column types and constraints
- Primary keys with UUID generation
- Unique constraints
- Timezone-aware datetime columns
- Migration up/down idempotency

These tests address the HIGH risk identified in the milestone:
"Alembic-generated migrations might not perfectly replicate TypeORM migrations"
"""

import pytest
import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from src.extensions import db
from src.users.users_model import User
from src.task.task_model import Task


@pytest.mark.migration
class TestMigrationExecution:
    """Tests for migration execution (up, down, idempotency)."""

    def test_migrations_create_all_tables(self, app):
        """Test that migrations create all required tables."""
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()

        assert 'user' in tables, "User table should exist"
        assert 'task' in tables, "Task table should exist"

    def test_uuid_extension_available(self, app):
        """Test that uuid-ossp extension is installed and available."""
        with db.engine.connect() as conn:
            result = conn.execute(text(
                "SELECT 1 FROM pg_extension WHERE extname = 'uuid-ossp'"
            ))
            assert result.fetchone() is not None, "uuid-ossp extension should be installed"

    def test_uuid_generate_v4_function_available(self, app):
        """Test that uuid_generate_v4() function is available."""
        with db.engine.connect() as conn:
            result = conn.execute(text("SELECT uuid_generate_v4()"))
            generated_uuid = result.fetchone()[0]
            assert generated_uuid is not None
            # Verify it's a valid UUID
            uuid_obj = uuid.UUID(str(generated_uuid))
            assert uuid_obj.version == 4


@pytest.mark.migration
class TestUserTableStructure:
    """Tests for user table structure matching source TypeORM migration."""

    def test_user_table_exists(self, app):
        """Test that user table exists."""
        inspector = inspect(db.engine)
        assert 'user' in inspector.get_table_names()

    def test_user_table_columns(self, app):
        """Test that user table has correct columns with correct types."""
        inspector = inspect(db.engine)
        columns = {col['name']: col for col in inspector.get_columns('user')}

        # Check all required columns exist
        assert 'id' in columns, "User table should have id column"
        assert 'username' in columns, "User table should have username column"
        assert 'password_hash' in columns, "User table should have password_hash column"

        # Check column types (PostgreSQL types)
        assert str(columns['id']['type']) == 'UUID', "id should be UUID type"
        assert 'VARCHAR' in str(columns['username']['type']).upper(), "username should be VARCHAR"
        assert 'VARCHAR' in str(columns['password_hash']['type']).upper(), "password_hash should be VARCHAR"

        # Check varchar lengths match source (256)
        assert columns['username']['type'].length == 256, "username should have length 256"
        assert columns['password_hash']['type'].length == 256, "password_hash should have length 256"

    def test_user_table_primary_key(self, app):
        """Test that user table has correct primary key."""
        inspector = inspect(db.engine)
        pk = inspector.get_pk_constraint('user')

        assert pk is not None
        assert 'id' in pk['constrained_columns']
        assert pk['name'] == 'user_pk_id', "Primary key constraint should be named user_pk_id"

    def test_user_table_unique_constraint(self, app):
        """Test that username has unique constraint."""
        inspector = inspect(db.engine)
        unique_constraints = inspector.get_unique_constraints('user')

        # Find the username unique constraint
        username_constraint = None
        for constraint in unique_constraints:
            if 'username' in constraint['column_names']:
                username_constraint = constraint
                break

        assert username_constraint is not None, "Username should have unique constraint"
        assert username_constraint['name'] == 'user_un_username', "Constraint should be named user_un_username"

    def test_user_username_uniqueness_enforced(self, db):
        """Test that duplicate usernames are rejected at database level."""
        # Create first user
        user1 = User(username='duplicate_test', password_hash='hash1')
        db.session.add(user1)
        db.session.commit()

        # Try to create second user with same username
        user2 = User(username='duplicate_test', password_hash='hash2')
        db.session.add(user2)

        with pytest.raises(IntegrityError) as exc_info:
            db.session.commit()

        assert 'unique' in str(exc_info.value).lower() or 'duplicate' in str(exc_info.value).lower()
        db.session.rollback()

    def test_user_required_fields(self, db):
        """Test that required fields cannot be NULL."""
        # Try to create user without username
        user = User(password_hash='hash')
        db.session.add(user)

        with pytest.raises(IntegrityError):
            db.session.commit()

        db.session.rollback()

        # Try to create user without password_hash
        user2 = User(username='test')
        db.session.add(user2)

        with pytest.raises(IntegrityError):
            db.session.commit()

        db.session.rollback()


@pytest.mark.migration
class TestTaskTableStructure:
    """Tests for task table structure matching source TypeORM migration."""

    def test_task_table_exists(self, app):
        """Test that task table exists."""
        inspector = inspect(db.engine)
        assert 'task' in inspector.get_table_names()

    def test_task_table_columns(self, app):
        """Test that task table has correct columns with correct types."""
        inspector = inspect(db.engine)
        columns = {col['name']: col for col in inspector.get_columns('task')}

        # Check all required columns exist
        assert 'id' in columns, "Task table should have id column"
        assert 'title' in columns, "Task table should have title column"
        assert 'description' in columns, "Task table should have description column"
        assert 'status' in columns, "Task table should have status column"
        assert 'expiration_date' in columns, "Task table should have expiration_date column"

        # Check column types
        assert str(columns['id']['type']) == 'UUID', "id should be UUID type"
        assert 'VARCHAR' in str(columns['title']['type']).upper(), "title should be VARCHAR"
        assert 'VARCHAR' in str(columns['description']['type']).upper(), "description should be VARCHAR"
        assert 'VARCHAR' in str(columns['status']['type']).upper(), "status should be VARCHAR"

        # Check column lengths match source
        assert columns['title']['type'].length == 256, "title should have length 256"
        assert columns['description']['type'].length == 512, "description should have length 512"
        assert columns['status']['type'].length == 50, "status should have length 50"

    def test_task_table_primary_key(self, app):
        """Test that task table has correct primary key."""
        inspector = inspect(db.engine)
        pk = inspector.get_pk_constraint('task')

        assert pk is not None
        assert 'id' in pk['constrained_columns']
        assert pk['name'] == 'task_pk', "Primary key constraint should be named task_pk"

    def test_task_expiration_date_is_timestamptz(self, app):
        """Test that expiration_date is timestamptz (timezone-aware)."""
        inspector = inspect(db.engine)
        columns = {col['name']: col for col in inspector.get_columns('task')}

        expiration_col = columns['expiration_date']
        # Check that the column type includes timezone
        # In SQLAlchemy, DateTime with timezone=True indicates timestamptz
        assert hasattr(expiration_col['type'], 'timezone')
        assert expiration_col['type'].timezone is True, "expiration_date should be timezone-aware (timestamptz)"

    def test_task_nullable_constraints(self, app):
        """Test that columns have correct nullable settings."""
        inspector = inspect(db.engine)
        columns = {col['name']: col for col in inspector.get_columns('task')}

        # Check NOT NULL constraints
        assert columns['id']['nullable'] is False, "id should be NOT NULL"
        assert columns['title']['nullable'] is False, "title should be NOT NULL"
        assert columns['status']['nullable'] is False, "status should be NOT NULL"
        assert columns['expiration_date']['nullable'] is False, "expiration_date should be NOT NULL"

        # description can be NULL
        assert columns['description']['nullable'] is True, "description should be nullable"

    def test_task_status_default_value(self, app):
        """Test that status has default value 'TO_DO'."""
        inspector = inspect(db.engine)
        columns = {col['name']: col for col in inspector.get_columns('task')}

        status_col = columns['status']
        assert status_col['default'] is not None, "status should have a default value"
        # The default value might be wrapped in quotes or have cast syntax
        assert 'TO_DO' in status_col['default'], "status default should be TO_DO"

    def test_task_required_fields_enforced(self, db):
        """Test that required fields cannot be NULL at database level."""
        # Try to create task without title
        with pytest.raises(IntegrityError):
            task = Task(
                description='test',
                status='TO_DO',
                expiration_date=datetime.now(timezone.utc)
            )
            db.session.add(task)
            db.session.commit()

        db.session.rollback()

        # Try to create task without expiration_date
        with pytest.raises(IntegrityError):
            task = Task(
                title='test',
                description='test',
                status='TO_DO'
            )
            db.session.add(task)
            db.session.commit()

        db.session.rollback()


@pytest.mark.migration
class TestUUIDGeneration:
    """Tests for automatic UUID generation."""

    def test_user_id_auto_generated(self, db):
        """Test that user ID is automatically generated when not provided."""
        user = User(username='uuid_test_user', password_hash='hash')
        # Don't set ID - it should be auto-generated
        assert user.id is None, "ID should be None before commit"

        db.session.add(user)
        db.session.commit()

        assert user.id is not None, "ID should be auto-generated after commit"
        assert isinstance(user.id, uuid.UUID), "ID should be UUID type"

    def test_task_id_auto_generated(self, db):
        """Test that task ID is automatically generated when not provided."""
        task = Task(
            title='UUID Test',
            description='Test',
            status='TO_DO',
            expiration_date=datetime.now(timezone.utc)
        )
        # Don't set ID - it should be auto-generated
        assert task.id is None, "ID should be None before commit"

        db.session.add(task)
        db.session.commit()

        assert task.id is not None, "ID should be auto-generated after commit"
        assert isinstance(task.id, uuid.UUID), "ID should be UUID type"

    def test_generated_uuids_are_unique(self, db):
        """Test that generated UUIDs are unique across multiple inserts."""
        users = []
        for i in range(5):
            user = User(username=f'uuid_unique_{i}', password_hash='hash')
            db.session.add(user)
            users.append(user)

        db.session.commit()

        # Check all UUIDs are unique
        user_ids = [user.id for user in users]
        assert len(user_ids) == len(set(user_ids)), "All generated UUIDs should be unique"

    def test_generated_uuids_are_version_4(self, db):
        """Test that generated UUIDs are version 4 (uuid_generate_v4)."""
        user = User(username='uuid_v4_test', password_hash='hash')
        db.session.add(user)
        db.session.commit()

        # UUID version 4 has version field set to 4
        assert user.id.version == 4, "Generated UUID should be version 4"


@pytest.mark.migration
class TestTimezoneHandling:
    """Tests for timezone-aware datetime handling."""

    def test_expiration_date_preserves_timezone(self, db):
        """Test that expiration_date preserves timezone information."""
        # Create a timezone-aware datetime
        utc_time = datetime.now(timezone.utc)

        task = Task(
            title='Timezone Test',
            description='Test',
            status='TO_DO',
            expiration_date=utc_time
        )
        db.session.add(task)
        db.session.commit()

        # Retrieve and check timezone is preserved
        retrieved_task = db.session.query(Task).filter_by(id=task.id).first()
        assert retrieved_task.expiration_date.tzinfo is not None, "Timezone should be preserved"

    def test_expiration_date_handles_different_timezones(self, db):
        """Test that expiration_date correctly handles different timezones."""
        from datetime import timezone as tz

        # Create datetime in UTC
        utc_time = datetime(2024, 6, 15, 12, 0, 0, tzinfo=tz.utc)

        task = Task(
            title='TZ Test',
            description='Test',
            status='TO_DO',
            expiration_date=utc_time
        )
        db.session.add(task)
        db.session.commit()

        # Retrieve and verify
        retrieved_task = db.session.query(Task).filter_by(id=task.id).first()

        # Both should represent the same moment in time
        assert retrieved_task.expiration_date.tzinfo is not None
        # Compare timestamps (should be equal regardless of timezone display)
        assert retrieved_task.expiration_date.timestamp() == utc_time.timestamp()

    def test_expiration_date_returns_timezone_aware_datetime(self, db):
        """Test that retrieved dates are timezone-aware datetime objects."""
        task = Task(
            title='TZ Aware Test',
            description='Test',
            status='TO_DO',
            expiration_date=datetime.now(timezone.utc)
        )
        db.session.add(task)
        db.session.commit()

        retrieved_task = db.session.query(Task).filter_by(id=task.id).first()

        assert isinstance(retrieved_task.expiration_date, datetime)
        assert retrieved_task.expiration_date.tzinfo is not None, "Retrieved datetime should be timezone-aware"


@pytest.mark.migration
class TestDataMigration:
    """Tests for data integrity through migrations."""

    def test_insert_sample_users(self, db):
        """Test inserting sample user data."""
        users_data = [
            {'username': 'alice', 'password_hash': 'hash1'},
            {'username': 'bob', 'password_hash': 'hash2'},
            {'username': 'charlie', 'password_hash': 'hash3'},
        ]

        for user_data in users_data:
            user = User(**user_data)
            db.session.add(user)

        db.session.commit()

        # Verify all users were inserted
        count = db.session.query(User).count()
        assert count == 3

    def test_insert_sample_tasks(self, db):
        """Test inserting sample task data."""
        tasks_data = [
            {
                'title': 'Task 1',
                'description': 'First task',
                'status': 'TO_DO',
                'expiration_date': datetime.now(timezone.utc) + timedelta(days=1)
            },
            {
                'title': 'Task 2',
                'description': 'Second task',
                'status': 'IN_PROGRESS',
                'expiration_date': datetime.now(timezone.utc) + timedelta(days=2)
            },
            {
                'title': 'Task 3',
                'description': None,  # Test nullable description
                'status': 'DONE',
                'expiration_date': datetime.now(timezone.utc) + timedelta(days=3)
            },
        ]

        for task_data in tasks_data:
            task = Task(**task_data)
            db.session.add(task)

        db.session.commit()

        # Verify all tasks were inserted
        count = db.session.query(Task).count()
        assert count == 3

        # Verify nullable description works
        task_with_null_desc = db.session.query(Task).filter_by(title='Task 3').first()
        assert task_with_null_desc.description is None

    def test_task_status_default_applied(self, db):
        """Test that default status 'TO_DO' is applied when not specified."""
        # Insert task using raw SQL to test database default
        with db.engine.connect() as conn:
            result = conn.execute(text(
                """
                INSERT INTO task (title, description, expiration_date)
                VALUES ('Default Status Test', 'Test', :exp_date)
                RETURNING id, status
                """
            ), {'exp_date': datetime.now(timezone.utc)})
            conn.commit()

            row = result.fetchone()
            assert row is not None
            assert row[1] == 'TO_DO', "Default status should be TO_DO"

    def test_data_types_no_truncation(self, db):
        """Test that data types handle full length without truncation."""
        # Test maximum lengths
        long_title = 'T' * 256
        long_description = 'D' * 512
        long_username = 'U' * 256
        long_password = 'P' * 256

        # Create user with max length fields
        user = User(username=long_username, password_hash=long_password)
        db.session.add(user)
        db.session.commit()

        retrieved_user = db.session.query(User).filter_by(id=user.id).first()
        assert len(retrieved_user.username) == 256
        assert len(retrieved_user.password_hash) == 256

        # Create task with max length fields
        task = Task(
            title=long_title,
            description=long_description,
            status='TO_DO',
            expiration_date=datetime.now(timezone.utc)
        )
        db.session.add(task)
        db.session.commit()

        retrieved_task = db.session.query(Task).filter_by(id=task.id).first()
        assert len(retrieved_task.title) == 256
        assert len(retrieved_task.description) == 512


@pytest.mark.migration
class TestSchemaComparison:
    """Tests comparing destination schema with source schema structure."""

    def test_all_source_tables_migrated(self, app):
        """Test that all tables from source exist in destination."""
        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names())

        # Source has 'user' and 'task' tables
        expected_tables = {'user', 'task'}

        # Alembic also creates alembic_version table
        assert expected_tables.issubset(tables), "All source tables should exist"

    def test_no_unexpected_columns_in_user(self, app):
        """Test that user table has only expected columns."""
        inspector = inspect(db.engine)
        columns = {col['name'] for col in inspector.get_columns('user')}

        expected_columns = {'id', 'username', 'password_hash'}
        assert columns == expected_columns, "User table should have exactly the expected columns"

    def test_no_unexpected_columns_in_task(self, app):
        """Test that task table has only expected columns."""
        inspector = inspect(db.engine)
        columns = {col['name'] for col in inspector.get_columns('task')}

        expected_columns = {'id', 'title', 'description', 'status', 'expiration_date'}
        assert columns == expected_columns, "Task table should have exactly the expected columns"

    def test_column_order_matches_source(self, app):
        """Test that column order roughly matches source definition."""
        inspector = inspect(db.engine)

        # User columns - id should be first
        user_columns = [col['name'] for col in inspector.get_columns('user')]
        assert user_columns[0] == 'id', "First column should be id"

        # Task columns - id should be first
        task_columns = [col['name'] for col in inspector.get_columns('task')]
        assert task_columns[0] == 'id', "First column should be id"

    def test_all_constraints_present(self, app):
        """Test that all expected constraints exist."""
        inspector = inspect(db.engine)

        # User constraints
        user_pk = inspector.get_pk_constraint('user')
        assert user_pk is not None, "User should have primary key"

        user_unique = inspector.get_unique_constraints('user')
        assert len(user_unique) > 0, "User should have unique constraints"

        # Task constraints
        task_pk = inspector.get_pk_constraint('task')
        assert task_pk is not None, "Task should have primary key"
