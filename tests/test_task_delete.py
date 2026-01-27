"""
Integration tests for task deletion endpoint (DELETE /task/:id).

This module tests task deletion functionality including:
- Successful task deletion with authentication
- Task not found returns 400 (matching source NestJS behavior)
- Verification that deleted tasks are removed from database
- Delete idempotency (deleting same task twice)
- Authentication enforcement
- Invalid UUID handling

Tests verify behavioral parity with the source TypeScript/NestJS implementation,
specifically matching the BAD_REQUEST (400) status code for non-existent tasks
as per task.service.ts lines 72-82.
"""

import pytest
import json


class TestTaskDeleteSuccess:
    """Tests for successful task deletion scenarios."""

    def test_delete_task_returns_204(self, authenticated_client, db, task_factory):
        """
        Test deleting existing task returns 204 No Content.

        Verifies that:
        - DELETE /task/:id with valid token returns 204
        - Response body is empty
        - Task is removed from database
        """
        # Create a task to delete
        task = task_factory(
            title='Task to Delete',
            description='This task will be deleted'
        )
        task_id = str(task.id)

        # Verify task exists before deletion
        from src.task.task_model import Task
        assert Task.query.filter_by(id=task_id).first() is not None

        response = authenticated_client.auth_delete(f'/task/{task_id}')

        # Assert 204 No Content response
        assert response.status_code == 204, f"Expected 204, got {response.status_code}"

        # Response body should be empty
        assert response.data == b'', "Response body should be empty for 204"

        # Verify task was removed from database
        db.session.expire_all()
        deleted_task = Task.query.filter_by(id=task_id).first()
        assert deleted_task is None, "Task should be removed from database"

    def test_delete_task_subsequent_get_returns_404(self, authenticated_client, db, task_factory):
        """
        Test that getting a deleted task returns 404.

        Verifies that:
        - After successful deletion, subsequent GET returns 404
        - This confirms task is truly removed
        """
        task = task_factory(
            title='Task to Delete and Verify',
            description='Testing deletion confirmation'
        )
        task_id = str(task.id)

        # Delete the task
        response = authenticated_client.auth_delete(f'/task/{task_id}')
        assert response.status_code == 204

        # Try to get the deleted task - should return 404
        # Note: GET returns 404 for not found, while DELETE returns 400
        get_response = authenticated_client.auth_get(f'/task/{task_id}')
        assert get_response.status_code == 404, \
            "Getting deleted task should return 404"

    def test_delete_task_with_different_statuses(self, authenticated_client, db, task_factory):
        """
        Test deleting tasks with different status values.

        Verifies that tasks can be deleted regardless of their status.
        """
        statuses = ['TO_DO', 'IN_PROGRESS', 'DONE']

        for status in statuses:
            task = task_factory(
                title=f'Task with status {status}',
                description='Testing deletion of different statuses',
                status=status
            )
            task_id = str(task.id)

            response = authenticated_client.auth_delete(f'/task/{task_id}')
            assert response.status_code == 204, \
                f"Should successfully delete task with status {status}"

            # Verify deletion
            from src.task.task_model import Task
            db.session.expire_all()
            assert Task.query.filter_by(id=task_id).first() is None


class TestTaskDeleteNotFound:
    """Tests for task not found error scenarios (returns 400, not 404)."""

    def test_delete_nonexistent_task_returns_400(self, authenticated_client, db):
        """
        Test deleting non-existent task returns 400 Bad Request.

        Verifies that:
        - DELETE /task/:id with valid UUID that doesn't exist returns 400 (NOT 404)
        - Error response contains message about task not found
        - Matches source behavior at task.service.ts lines 72-82 where
          HttpException(BAD_REQUEST) is thrown when result.affected is falsy
        """
        nonexistent_uuid = '00000000-0000-0000-0000-000000000001'

        response = authenticated_client.auth_delete(f'/task/{nonexistent_uuid}')

        # Assert 400 Bad Request (matching source behavior, NOT 404)
        assert response.status_code == 400, \
            f"Expected 400 for non-existent task, got {response.status_code}"

        # Verify error message indicates task not found
        response_json = response.get_json()
        assert 'message' in response_json
        error_message = response_json['message'].lower()
        assert 'not found' in error_message, \
            f"Error message should indicate task not found: {response_json['message']}"


class TestTaskDeleteIdempotency:
    """Tests for delete idempotency behavior."""

    def test_delete_same_task_twice_returns_400_second_time(self, authenticated_client, db, task_factory):
        """
        Test deleting already-deleted task returns 400.

        Verifies that:
        - First deletion returns 204
        - Second deletion of same task returns 400 (matching source BAD_REQUEST behavior)
        - This matches source behavior where delete throws BAD_REQUEST when
          result.affected is falsy (task.service.ts:76-81)
        """
        task = task_factory(
            title='Task to Delete Twice',
            description='Testing idempotency'
        )
        task_id = str(task.id)

        # First deletion - should succeed
        response1 = authenticated_client.auth_delete(f'/task/{task_id}')
        assert response1.status_code == 204, "First deletion should succeed"

        # Second deletion - should return 400
        response2 = authenticated_client.auth_delete(f'/task/{task_id}')
        assert response2.status_code == 400, \
            "Second deletion should return 400 (task already deleted)"

        # Verify error message
        response_json = response2.get_json()
        assert 'message' in response_json
        error_message = response_json['message'].lower()
        assert 'not found' in error_message


class TestTaskDeleteInvalidUUID:
    """Tests for invalid UUID format handling."""

    def test_delete_invalid_uuid_format_returns_400(self, authenticated_client, db):
        """
        Test deleting with invalid UUID format returns 400.

        Verifies that malformed UUID in path parameter is rejected.
        """
        invalid_uuids = [
            'not-a-uuid',
            '12345',
            'invalid-uuid-format',
            '00000000-0000-0000-0000',  # Incomplete UUID
        ]

        for invalid_uuid in invalid_uuids:
            response = authenticated_client.auth_delete(f'/task/{invalid_uuid}')

            # Should return 400 or 404 for invalid UUID format
            assert response.status_code in [400, 404], \
                f"Should reject invalid UUID '{invalid_uuid}'"


class TestTaskDeleteAuthentication:
    """Tests for authentication enforcement on delete endpoint."""

    def test_delete_without_token_returns_401(self, client, db, task_factory):
        """
        Test deleting without Authorization header returns 401.

        Verifies that authentication is required for delete endpoint.
        """
        task = task_factory(
            title='Task to Delete',
            description='Testing authentication'
        )
        task_id = str(task.id)

        response = client.delete(f'/task/{task_id}')

        assert response.status_code == 401
        response_json = response.get_json()
        assert 'msg' in response_json or 'message' in response_json

    def test_delete_with_invalid_token_returns_401(self, client, db, task_factory):
        """
        Test deleting with invalid JWT token returns 401 or 422.

        Verifies that malformed tokens are rejected.
        Flask-JWT-Extended may return 422 for malformed tokens.
        """
        task = task_factory(
            title='Task to Delete',
            description='Testing invalid token'
        )
        task_id = str(task.id)

        response = client.delete(
            f'/task/{task_id}',
            headers={'Authorization': 'Bearer invalid-token-here'}
        )

        # Flask-JWT-Extended returns 422 for malformed tokens, 401 for missing/expired
        assert response.status_code in [401, 422]

    def test_delete_with_expired_token_returns_401(self, client, db, task_factory, token_factory, test_user):
        """
        Test deleting with expired JWT token returns 401.

        Verifies that expired tokens are rejected.
        """
        task = task_factory(
            title='Task to Delete',
            description='Testing expired token'
        )
        task_id = str(task.id)

        # Create expired token
        expired_token = token_factory(
            user_id=str(test_user.id),
            username=test_user.username,
            expired=True
        )

        response = client.delete(
            f'/task/{task_id}',
            headers={'Authorization': f'Bearer {expired_token}'}
        )

        assert response.status_code == 401

    def test_delete_with_bearer_prefix_missing_returns_401(self, client, db, task_factory, token_factory, test_user):
        """
        Test deleting with token but missing Bearer prefix returns 401.

        Verifies that Authorization header must use Bearer scheme.
        """
        task = task_factory()
        task_id = str(task.id)

        # Create valid token but send without Bearer prefix
        token = token_factory(
            user_id=str(test_user.id),
            username=test_user.username
        )

        response = client.delete(
            f'/task/{task_id}',
            headers={'Authorization': token}  # Missing "Bearer " prefix
        )

        assert response.status_code == 401


class TestTaskDeleteEdgeCases:
    """Tests for edge cases in task deletion."""

    def test_delete_multiple_tasks_independently(self, authenticated_client, db, task_factory):
        """
        Test deleting multiple tasks independently.

        Verifies that deleting one task doesn't affect others.
        """
        # Create multiple tasks
        task1 = task_factory(title='Task 1', description='First task to delete')
        task2 = task_factory(title='Task 2', description='Second task to delete')
        task3 = task_factory(title='Task 3', description='Third task should remain')

        task1_id = str(task1.id)
        task2_id = str(task2.id)
        task3_id = str(task3.id)

        # Delete first task
        response1 = authenticated_client.auth_delete(f'/task/{task1_id}')
        assert response1.status_code == 204

        # Delete second task
        response2 = authenticated_client.auth_delete(f'/task/{task2_id}')
        assert response2.status_code == 204

        # Verify third task still exists
        from src.task.task_model import Task
        db.session.expire_all()
        task3_exists = Task.query.filter_by(id=task3_id).first()
        assert task3_exists is not None, "Third task should still exist"

        # Verify first two tasks are deleted
        assert Task.query.filter_by(id=task1_id).first() is None
        assert Task.query.filter_by(id=task2_id).first() is None

    def test_delete_task_with_special_characters_in_title(self, authenticated_client, db, task_factory):
        """
        Test deleting task with special characters in title.

        Verifies that deletion works regardless of task content.
        """
        task = task_factory(
            title='Task with "quotes" and \'apostrophes\'',
            description='Special chars: @#$%^&*()[]{}|\\/<>?'
        )
        task_id = str(task.id)

        response = authenticated_client.auth_delete(f'/task/{task_id}')
        assert response.status_code == 204

        # Verify deletion
        from src.task.task_model import Task
        db.session.expire_all()
        assert Task.query.filter_by(id=task_id).first() is None
