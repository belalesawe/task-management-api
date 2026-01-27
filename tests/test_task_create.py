"""
Integration tests for task creation endpoint (POST /task).

This module tests task creation functionality including:
- Successful task creation with authentication
- Default status handling (TO_DO when not provided)
- Authentication enforcement (401 for missing/invalid tokens)
- Input validation for all fields (title, description, status, expirationDate)

Tests verify behavioral parity with the source TypeScript/NestJS implementation.
"""

import pytest
import json
from datetime import datetime, timedelta, timezone


class TestTaskCreationAuthenticated:
    """Tests for authenticated task creation success scenarios."""

    def test_create_task_with_valid_data_returns_201(self, authenticated_client, db):
        """
        Test successful task creation with all required fields returns 201.

        Verifies that:
        - POST /task with valid JWT token and complete data returns 201 Created
        - Response contains id field (UUID format)
        - Response contains all task fields (title, description, status, expirationDate)
        - Task is persisted in database with correct values
        """
        task_data = {
            'title': 'Test Task',
            'description': 'This is a test task description',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        # Assert 201 Created response
        assert response.status_code == 201, f"Expected 201, got {response.status_code}"

        # Verify response structure
        response_json = response.get_json()
        assert 'id' in response_json, "Response must contain id field"
        assert 'title' in response_json, "Response must contain title field"
        assert 'description' in response_json, "Response must contain description field"
        assert 'status' in response_json, "Response must contain status field"
        assert 'expirationDate' in response_json, "Response must contain expirationDate field"

        # Verify field values
        assert response_json['title'] == task_data['title']
        assert response_json['description'] == task_data['description']
        assert response_json['status'] == 'TO_DO'  # Always TO_DO per source behavior

        # Verify id is a valid UUID string
        import uuid
        try:
            uuid.UUID(response_json['id'])
        except ValueError:
            pytest.fail(f"Invalid UUID format: {response_json['id']}")

        # Verify task was persisted in database
        from src.task.task_model import Task
        task = Task.query.filter_by(id=response_json['id']).first()
        assert task is not None, "Task should be persisted in database"
        assert task.title == task_data['title']
        assert task.description == task_data['description']
        assert task.status == 'TO_DO'

    def test_create_task_with_all_status_values(self, authenticated_client, db):
        """
        Test that task creation accepts all valid status enum values.

        Even though the service always sets status to TO_DO, the API should
        accept all valid enum values without validation errors.
        """
        valid_statuses = ['TO_DO', 'IN_PROGRESS', 'DONE']

        for status in valid_statuses:
            task_data = {
                'title': f'Task with {status}',
                'description': 'Testing status validation',
                'status': status,
                'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            }

            response = authenticated_client.auth_post(
                '/task/',
                data=json.dumps(task_data),
                content_type='application/json'
            )

            assert response.status_code == 201, \
                f"Should accept {status} as valid status"

            # Verify status is always TO_DO (per source behavior)
            response_json = response.get_json()
            assert response_json['status'] == 'TO_DO', \
                "Status should always be TO_DO regardless of input"

    def test_create_task_with_minimum_valid_lengths(self, authenticated_client, db):
        """
        Test task creation with minimum valid field lengths.

        Verifies that:
        - Title with exactly 3 characters is accepted
        - Description with exactly 5 characters is accepted
        """
        task_data = {
            'title': 'ABC',  # Minimum 3 characters
            'description': '12345',  # Minimum 5 characters
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 201
        response_json = response.get_json()
        assert response_json['title'] == 'ABC'
        assert response_json['description'] == '12345'

    def test_create_task_with_maximum_valid_lengths(self, authenticated_client, db):
        """
        Test task creation with maximum valid field lengths.

        Verifies that:
        - Title with exactly 256 characters is accepted
        - Description with exactly 512 characters is accepted
        """
        task_data = {
            'title': 'A' * 256,  # Maximum 256 characters
            'description': 'B' * 512,  # Maximum 512 characters
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 201
        response_json = response.get_json()
        assert len(response_json['title']) == 256
        assert len(response_json['description']) == 512


class TestTaskCreationDefaultStatus:
    """Tests for default status handling (TO_DO)."""

    def test_create_task_without_status_defaults_to_todo(self, authenticated_client, db):
        """
        Test that tasks created without status field default to TO_DO.

        Verifies that:
        - POST /task without status field returns 201
        - Response contains status: "TO_DO"
        - Database record has status = "TO_DO"
        """
        task_data = {
            'title': 'Task without status',
            'description': 'Testing default status behavior',
            # status field intentionally omitted
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        # Assert 201 Created
        assert response.status_code == 201

        # Verify response has TO_DO status
        response_json = response.get_json()
        assert response_json['status'] == 'TO_DO', \
            "Status should default to TO_DO when not provided"

        # Verify database record has TO_DO status
        from src.task.task_model import Task
        task = Task.query.filter_by(id=response_json['id']).first()
        assert task.status == 'TO_DO', \
            "Database record should have TO_DO status"

    def test_create_task_with_explicit_status_still_gets_todo(self, authenticated_client, db):
        """
        Test that even with explicit status, task gets TO_DO status.

        This verifies the source behavior where task.service.ts:20 always
        sets status to TO_DO regardless of input.
        """
        task_data = {
            'title': 'Task with explicit status',
            'description': 'Testing status override behavior',
            'status': 'IN_PROGRESS',  # Will be overridden to TO_DO
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 201

        # Verify status is TO_DO, not IN_PROGRESS
        response_json = response.get_json()
        assert response_json['status'] == 'TO_DO', \
            "Status should be TO_DO even when IN_PROGRESS is provided"


class TestTaskCreationAuthenticationRequired:
    """Tests for authentication enforcement on task creation."""

    def test_create_task_without_auth_header_returns_401(self, client, db):
        """
        Test that POST /task without Authorization header returns 401.

        Verifies unauthenticated requests are rejected.
        """
        task_data = {
            'title': 'Unauthenticated task',
            'description': 'This should fail without auth',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        # Assert 401 Unauthorized
        assert response.status_code == 401, \
            f"Expected 401 for unauthenticated request, got {response.status_code}"

        # Verify error response structure
        response_json = response.get_json()
        assert 'msg' in response_json or 'message' in response_json, \
            "Error response should contain message field"

    def test_create_task_with_malformed_token_returns_401(self, client, db):
        """
        Test that POST /task with malformed token returns 401.

        Verifies invalid tokens are rejected.
        """
        task_data = {
            'title': 'Task with bad token',
            'description': 'This should fail with malformed token',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        # Use malformed token
        headers = {
            'Authorization': 'Bearer invalid.malformed.token'
        }

        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json',
            headers=headers
        )

        # Assert 401 Unauthorized or 422 Unprocessable Entity (JWT library specific)
        assert response.status_code in [401, 422], \
            f"Expected 401 or 422 for malformed token, got {response.status_code}"

    def test_create_task_with_expired_token_returns_401(self, client, token_factory, test_user, db):
        """
        Test that POST /task with expired token returns 401.

        Verifies expired tokens are rejected.
        """
        # Create expired token
        expired_token = token_factory(
            user_id=str(test_user.id),
            username=test_user.username,
            expired=True
        )

        task_data = {
            'title': 'Task with expired token',
            'description': 'This should fail with expired token',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        headers = {
            'Authorization': f'Bearer {expired_token}'
        }

        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json',
            headers=headers
        )

        # Assert 401 Unauthorized or 422 (JWT library specific)
        assert response.status_code in [401, 422], \
            f"Expected 401 or 422 for expired token, got {response.status_code}"

        # Verify error response indicates token expiration
        response_json = response.get_json()
        assert 'msg' in response_json or 'message' in response_json

    def test_create_task_with_missing_bearer_prefix_returns_401(self, client, token_factory, test_user, db):
        """
        Test that POST /task with token but missing 'Bearer' prefix returns 401.

        Verifies proper Authorization header format is required.
        """
        # Create valid token
        valid_token = token_factory(
            user_id=str(test_user.id),
            username=test_user.username
        )

        task_data = {
            'title': 'Task without bearer prefix',
            'description': 'This should fail without Bearer prefix',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        # Send token without 'Bearer' prefix
        headers = {
            'Authorization': valid_token  # Missing 'Bearer ' prefix
        }

        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json',
            headers=headers
        )

        # Assert 401 Unauthorized or 422
        assert response.status_code in [401, 422], \
            f"Expected 401 or 422 for missing Bearer prefix, got {response.status_code}"


class TestTaskCreationValidation:
    """Tests for task creation input validation."""

    def test_create_task_missing_title_returns_400(self, authenticated_client, db):
        """Test that missing title field returns 400 Bad Request."""
        task_data = {
            # title intentionally omitted
            'description': 'Description without title',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        error_json = response.get_json()
        assert 'message' in error_json, "Error response must contain message field"

    def test_create_task_title_too_short_returns_400(self, authenticated_client, db):
        """Test that title shorter than 3 characters returns 400."""
        task_data = {
            'title': 'AB',  # Only 2 characters (minimum is 3)
            'description': 'Valid description',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_title_too_long_returns_400(self, authenticated_client, db):
        """Test that title longer than 256 characters returns 400."""
        task_data = {
            'title': 'A' * 257,  # 257 characters (maximum is 256)
            'description': 'Valid description',
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_missing_description_returns_400(self, authenticated_client, db):
        """Test that missing description field returns 400 Bad Request."""
        task_data = {
            'title': 'Valid title',
            # description intentionally omitted
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_description_too_short_returns_400(self, authenticated_client, db):
        """Test that description shorter than 5 characters returns 400."""
        task_data = {
            'title': 'Valid title',
            'description': '1234',  # Only 4 characters (minimum is 5)
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_description_too_long_returns_400(self, authenticated_client, db):
        """Test that description longer than 512 characters returns 400."""
        task_data = {
            'title': 'Valid title',
            'description': 'A' * 513,  # 513 characters (maximum is 512)
            'status': 'TO_DO',
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_invalid_status_enum_returns_400(self, authenticated_client, db):
        """Test that invalid status enum value returns 400."""
        task_data = {
            'title': 'Valid title',
            'description': 'Valid description',
            'status': 'INVALID_STATUS',  # Not a valid enum value
            'expirationDate': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_missing_expiration_date_returns_400(self, authenticated_client, db):
        """Test that missing expirationDate field returns 400 Bad Request."""
        task_data = {
            'title': 'Valid title',
            'description': 'Valid description',
            'status': 'TO_DO'
            # expirationDate intentionally omitted
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_invalid_date_format_returns_400(self, authenticated_client, db):
        """Test that invalid date format returns 400."""
        invalid_dates = [
            'not-a-date',
            '2024-13-01',  # Invalid month
            '2024-01-32',  # Invalid day
            '01/01/2024',  # Wrong format
            '2024-01-01',  # Missing time component for ISO 8601
        ]

        for invalid_date in invalid_dates:
            task_data = {
                'title': 'Valid title',
                'description': 'Valid description',
                'status': 'TO_DO',
                'expirationDate': invalid_date
            }

            response = authenticated_client.auth_post(
                '/task/',
                data=json.dumps(task_data),
                content_type='application/json'
            )

            assert response.status_code == 400, \
                f"Expected 400 for invalid date '{invalid_date}', got {response.status_code}"

    def test_create_task_with_empty_json_body_returns_400(self, authenticated_client, db):
        """Test that empty JSON body returns 400."""
        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps({}),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

    def test_create_task_with_null_values_returns_400(self, authenticated_client, db):
        """Test that null values for required fields return 400."""
        task_data = {
            'title': None,
            'description': None,
            'status': 'TO_DO',
            'expirationDate': None
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"


class TestTaskCreationDateHandling:
    """Tests for date handling and timezone support."""

    def test_create_task_with_utc_timezone_date(self, authenticated_client, db):
        """
        Test task creation with UTC timezone date.

        Verifies ISO 8601 dates with UTC timezone are accepted.
        """
        utc_date = datetime.now(timezone.utc) + timedelta(days=7)
        task_data = {
            'title': 'Task with UTC date',
            'description': 'Testing UTC timezone handling',
            'status': 'TO_DO',
            'expirationDate': utc_date.isoformat()
        }

        response = authenticated_client.auth_post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 201
        response_json = response.get_json()
        assert 'expirationDate' in response_json

    def test_create_task_with_various_iso_formats(self, authenticated_client, db):
        """
        Test task creation accepts various valid ISO 8601 date formats.

        Tests common ISO 8601 formats that should be accepted.
        """
        base_date = datetime.now(timezone.utc) + timedelta(days=1)

        valid_formats = [
            base_date.isoformat(),  # Full ISO 8601 with timezone
            base_date.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),  # With milliseconds and Z
            base_date.strftime('%Y-%m-%dT%H:%M:%SZ'),  # Without milliseconds
        ]

        for date_format in valid_formats:
            task_data = {
                'title': 'Date format test',
                'description': 'Testing date format acceptance',
                'status': 'TO_DO',
                'expirationDate': date_format
            }

            response = authenticated_client.auth_post(
                '/task/',
                data=json.dumps(task_data),
                content_type='application/json'
            )

            assert response.status_code == 201, \
                f"Should accept date format: {date_format}"
