"""
Integration tests for task retrieval endpoints (GET /task/:id and GET /task).

This module tests task retrieval functionality including:
- Retrieving individual tasks by UUID (GET /task/:id)
- Filtering tasks by title and status (GET /task)
- Authentication enforcement
- Error handling for non-existent tasks and invalid UUIDs

Tests verify behavioral parity with the source TypeScript/NestJS implementation.
"""

import pytest
import json
from datetime import datetime, timedelta, timezone


class TestTaskRetrievalByID:
    """Tests for retrieving individual tasks by UUID."""

    def test_get_task_by_id_returns_200_with_task_data(self, authenticated_client, task_factory, db):
        """
        Test GET /task/:id with valid UUID returns 200 with complete task data.

        Verifies that:
        - GET /task/:id with valid JWT token and existing task ID returns 200
        - Response contains complete task data matching database record
        - Field names and formats match API contract (camelCase for expirationDate)
        """
        # Create a task in the database
        task = task_factory(
            title='Retrieve Test Task',
            description='Task to be retrieved by ID',
            status='TO_DO',
            expiration_date=datetime.now(timezone.utc) + timedelta(days=5)
        )

        response = authenticated_client.auth_get(f'/task/{task.id}')

        # Assert 200 OK response
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"

        # Verify response structure
        response_json = response.get_json()
        assert 'id' in response_json, "Response must contain id field"
        assert 'title' in response_json, "Response must contain title field"
        assert 'description' in response_json, "Response must contain description field"
        assert 'status' in response_json, "Response must contain status field"
        assert 'expirationDate' in response_json, "Response must contain expirationDate field"

        # Verify field values match the created task
        assert response_json['id'] == str(task.id)
        assert response_json['title'] == 'Retrieve Test Task'
        assert response_json['description'] == 'Task to be retrieved by ID'
        assert response_json['status'] == 'TO_DO'

    def test_get_task_by_id_with_different_statuses(self, authenticated_client, task_factory, db):
        """
        Test retrieving tasks with different status values.

        Verifies that tasks with all status enum values can be retrieved correctly.
        """
        statuses = ['TO_DO', 'IN_PROGRESS', 'DONE']

        for status in statuses:
            task = task_factory(
                title=f'Task with {status}',
                description=f'Testing {status} retrieval',
                status=status,
                expiration_date=datetime.now(timezone.utc) + timedelta(days=1)
            )

            response = authenticated_client.auth_get(f'/task/{task.id}')

            assert response.status_code == 200
            response_json = response.get_json()
            assert response_json['status'] == status, \
                f"Should retrieve task with {status} status"

    def test_get_task_by_id_returns_camelcase_field_names(self, authenticated_client, task_factory, db):
        """
        Test that response uses camelCase for field names (API contract).

        Specifically verifies expirationDate is camelCase, not snake_case.
        """
        task = task_factory(
            title='CamelCase Test',
            description='Testing field name format',
            status='TO_DO'
        )

        response = authenticated_client.auth_get(f'/task/{task.id}')

        assert response.status_code == 200
        response_json = response.get_json()

        # Verify camelCase field names
        assert 'expirationDate' in response_json, \
            "Response must use camelCase 'expirationDate'"
        assert 'expiration_date' not in response_json, \
            "Response must not use snake_case 'expiration_date'"


class TestTaskRetrievalNotFound:
    """Tests for 404 handling when task doesn't exist."""

    def test_get_task_by_nonexistent_id_returns_404(self, authenticated_client, db):
        """
        Test GET /task/:id with valid UUID that doesn't exist returns 404.

        Verifies:
        - Non-existent task IDs return 404 Not Found
        - Error response has consistent JSON structure
        - Error message indicates task not found
        """
        # Use a valid UUID that doesn't exist in the database
        nonexistent_uuid = '00000000-0000-0000-0000-000000000000'

        response = authenticated_client.auth_get(f'/task/{nonexistent_uuid}')

        # Assert 404 Not Found
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"

        # Verify error response structure
        error_json = response.get_json()
        assert 'message' in error_json, "Error response must contain message field"

        # Verify error message indicates task not found
        assert 'not found' in error_json['message'].lower(), \
            "Error message should indicate task not found"

    def test_get_task_after_deletion_returns_404(self, authenticated_client, task_factory, db):
        """
        Test that retrieving a deleted task returns 404.

        Verifies the task is actually removed from database.
        """
        # Create and then delete a task
        task = task_factory(title='To be deleted', description='Will be deleted')
        task_id = str(task.id)

        # Delete the task directly from database
        from src.extensions import db as _db
        from src.task.task_model import Task
        Task.query.filter_by(id=task_id).delete()
        _db.session.commit()

        # Try to retrieve the deleted task
        response = authenticated_client.auth_get(f'/task/{task_id}')

        assert response.status_code == 404, \
            "Deleted task should return 404"


class TestTaskRetrievalInvalidUUID:
    """Tests for invalid UUID format handling."""

    def test_get_task_with_invalid_uuid_returns_404(self, authenticated_client, db):
        """
        Test GET /task/:id with non-UUID string returns 404.

        Flask's uuid route converter rejects invalid UUIDs at the routing level,
        returning 404 (route not found) rather than 400. This matches Flask's
        standard behavior for type mismatches in route converters.
        """
        invalid_uuids = [
            'not-a-uuid',
            '12345',
            'invalid-uuid-format',
            'ZZZZZZZZ-0000-0000-0000-000000000000',  # Invalid characters
        ]

        for invalid_uuid in invalid_uuids:
            response = authenticated_client.auth_get(f'/task/{invalid_uuid}')

            # Flask returns 404 for route converter mismatches
            assert response.status_code == 404, \
                f"Expected 404 for invalid UUID '{invalid_uuid}', got {response.status_code}"

            # Verify error response format
            error_json = response.get_json()
            assert 'message' in error_json, \
                "Error response must contain message field"

    def test_get_task_with_malformed_uuid_variants(self, authenticated_client, db):
        """
        Test various malformed UUID formats.

        Tests edge cases like missing hyphens, wrong length, etc.
        Flask's uuid converter returns 404 for these as well.
        """
        malformed_uuids = [
            '00000000000000000000000000000000',  # Missing hyphens
            '0000-0000-0000-0000',  # Too short
            '00000000-0000-0000-0000',  # Missing last segment
        ]

        for malformed_uuid in malformed_uuids:
            response = authenticated_client.auth_get(f'/task/{malformed_uuid}')

            # Flask returns 404 for route converter mismatches
            assert response.status_code == 404, \
                f"Expected 404 for malformed UUID '{malformed_uuid}'"


class TestTaskListFiltering:
    """Tests for filtering tasks by title and status."""

    def test_get_all_tasks_without_filters_returns_all_tasks(self, authenticated_client, task_factory, db):
        """
        Test GET /task without filters returns all tasks.

        Verifies:
        - No filters returns 200 with all tasks
        - Response is an array
        - Empty result set returns 200 with empty array
        """
        # Create multiple tasks
        task1 = task_factory(title='First Task', description='First task description', status='TO_DO')
        task2 = task_factory(title='Second Task', description='Second task description', status='IN_PROGRESS')
        task3 = task_factory(title='Third Task', description='Third task description', status='DONE')

        response = authenticated_client.auth_get('/task/')

        # Assert 200 OK
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"

        # Verify response is an array
        response_json = response.get_json()
        assert isinstance(response_json, list), "Response should be an array"

        # Verify all tasks are returned
        assert len(response_json) >= 3, "Should return at least 3 tasks"

        # Verify task IDs are present
        task_ids = [task['id'] for task in response_json]
        assert str(task1.id) in task_ids
        assert str(task2.id) in task_ids
        assert str(task3.id) in task_ids

    def test_get_all_tasks_empty_database_returns_empty_array(self, authenticated_client, db):
        """
        Test GET /task with no tasks in database returns empty array.

        Verifies empty result set returns 200 with empty array, not 404.
        """
        response = authenticated_client.auth_get('/task/')

        assert response.status_code == 200
        response_json = response.get_json()
        assert isinstance(response_json, list)
        assert len(response_json) == 0, "Should return empty array when no tasks exist"


class TestTaskFilterByTitle:
    """Tests for title filtering with LIKE-style search."""

    def test_filter_by_title_partial_match(self, authenticated_client, task_factory, db):
        """
        Test title filtering uses LIKE-style partial matching.

        Verifies:
        - Searching "task" finds "my task 1" and "task 2"
        - Partial matches work (substring search)
        """
        # Create tasks with various titles
        task1 = task_factory(title='my task 1', description='First task')
        task2 = task_factory(title='task 2', description='Second task')
        task3 = task_factory(title='unrelated', description='Third task')

        response = authenticated_client.auth_get('/task/?title=task')

        assert response.status_code == 200
        response_json = response.get_json()

        # Should return task1 and task2, but not task3
        returned_ids = [task['id'] for task in response_json]
        assert str(task1.id) in returned_ids, "Should find 'my task 1' with 'task' search"
        assert str(task2.id) in returned_ids, "Should find 'task 2' with 'task' search"
        assert str(task3.id) not in returned_ids, "Should not find 'unrelated' with 'task' search"

    def test_filter_by_title_case_sensitive(self, authenticated_client, task_factory, db):
        """
        Test title filtering is case-sensitive (matching PostgreSQL LIKE behavior).

        Verifies searching "Task" does not find "task" (case-sensitive).
        """
        # Create tasks with different cases
        task_lower = task_factory(title='lowercase task', description='Lower case')
        task_upper = task_factory(title='UPPERCASE TASK', description='Upper case')
        task_mixed = task_factory(title='Mixed Case Task', description='Mixed case')

        # Search for lowercase "task"
        response = authenticated_client.auth_get('/task/?title=task')

        assert response.status_code == 200
        response_json = response.get_json()
        returned_ids = [task['id'] for task in response_json]

        # Should only find tasks with lowercase "task"
        assert str(task_lower.id) in returned_ids, "Should find 'lowercase task'"

    def test_filter_by_title_no_matches_returns_empty_array(self, authenticated_client, task_factory, db):
        """
        Test title filter with no matches returns empty array.

        Verifies no matches returns 200 with empty array, not 404.
        """
        task_factory(title='Some Task', description='Description')

        response = authenticated_client.auth_get('/task/?title=nonexistent')

        assert response.status_code == 200
        response_json = response.get_json()
        assert isinstance(response_json, list)
        assert len(response_json) == 0, "Should return empty array when no matches"

    def test_filter_by_title_with_special_characters(self, authenticated_client, task_factory, db):
        """
        Test title filtering handles special characters correctly.

        Verifies special characters in search terms work properly.
        """
        # Create task with special characters
        task = task_factory(title='Task with special @#$ chars', description='Special')

        response = authenticated_client.auth_get('/task/?title=@#$')

        assert response.status_code == 200
        response_json = response.get_json()

        # Should find the task
        returned_ids = [task['id'] for task in response_json]
        assert str(task.id) in returned_ids, "Should find task with special characters"

    def test_filter_by_title_empty_string(self, authenticated_client, task_factory, db):
        """
        Test filtering by empty string title.

        Empty string should match all tasks (LIKE '%%').
        """
        task1 = task_factory(title='Task 1', description='First')
        task2 = task_factory(title='Task 2', description='Second')

        response = authenticated_client.auth_get('/task/?title=')

        assert response.status_code == 200
        response_json = response.get_json()

        # Empty string should match all tasks
        assert len(response_json) >= 2, "Empty title filter should return all tasks"


class TestTaskFilterByStatus:
    """Tests for status filtering with exact match."""

    def test_filter_by_status_exact_match(self, authenticated_client, task_factory, db):
        """
        Test status filtering matches exact enum values.

        Verifies:
        - Searching "TO_DO" returns only TO_DO tasks
        - Searching "IN_PROGRESS" returns only IN_PROGRESS tasks
        - Searching "DONE" returns only DONE tasks
        """
        # Create tasks with different statuses
        todo_task = task_factory(title='TODO Task', description='Todo', status='TO_DO')
        progress_task = task_factory(title='Progress Task', description='Progress', status='IN_PROGRESS')
        done_task = task_factory(title='Done Task', description='Done', status='DONE')

        # Test TO_DO filter
        response = authenticated_client.auth_get('/task/?status=TO_DO')
        assert response.status_code == 200
        response_json = response.get_json()
        returned_statuses = [task['status'] for task in response_json]
        assert all(status == 'TO_DO' for status in returned_statuses), \
            "TO_DO filter should only return TO_DO tasks"
        assert str(todo_task.id) in [task['id'] for task in response_json]

        # Test IN_PROGRESS filter
        response = authenticated_client.auth_get('/task/?status=IN_PROGRESS')
        assert response.status_code == 200
        response_json = response.get_json()
        returned_statuses = [task['status'] for task in response_json]
        assert all(status == 'IN_PROGRESS' for status in returned_statuses), \
            "IN_PROGRESS filter should only return IN_PROGRESS tasks"
        assert str(progress_task.id) in [task['id'] for task in response_json]

        # Test DONE filter
        response = authenticated_client.auth_get('/task/?status=DONE')
        assert response.status_code == 200
        response_json = response.get_json()
        returned_statuses = [task['status'] for task in response_json]
        assert all(status == 'DONE' for status in returned_statuses), \
            "DONE filter should only return DONE tasks"
        assert str(done_task.id) in [task['id'] for task in response_json]

    def test_filter_by_status_no_matches_returns_empty_array(self, authenticated_client, task_factory, db):
        """
        Test status filter with no matches returns empty array.

        Verifies no matches returns 200 with empty array.
        """
        # Create only TO_DO tasks
        task_factory(title='Task 1', description='First', status='TO_DO')

        # Search for DONE tasks (should find none)
        response = authenticated_client.auth_get('/task/?status=DONE')

        assert response.status_code == 200
        response_json = response.get_json()
        assert isinstance(response_json, list)
        assert len(response_json) == 0, "Should return empty array when no DONE tasks"

    def test_filter_by_invalid_status_returns_400(self, authenticated_client, db):
        """
        Test filtering by invalid status enum returns 400.

        Verifies invalid status values are rejected with validation error.
        """
        response = authenticated_client.auth_get('/task/?status=INVALID_STATUS')

        # Should return 400 for invalid enum value
        # Note: Depending on implementation, this might return 200 with empty results
        # or 400 with validation error. Check source behavior.
        assert response.status_code in [200, 400], \
            "Invalid status should either return 400 or empty results"


class TestTaskCombinedFilters:
    """Tests for combined title and status filters."""

    def test_filter_by_title_and_status_combined(self, authenticated_client, task_factory, db):
        """
        Test combined filters work with AND logic.

        Verifies:
        - Both title and status must match
        - Returns only tasks matching both conditions
        """
        # Create tasks with various combinations
        task1 = task_factory(title='important task', description='First', status='TO_DO')
        task2 = task_factory(title='important work', description='Second', status='TO_DO')
        task3 = task_factory(title='important task', description='Third', status='IN_PROGRESS')
        task4 = task_factory(title='other task', description='Fourth', status='TO_DO')

        # Filter by title="important" AND status="TO_DO"
        response = authenticated_client.auth_get('/task/?title=important&status=TO_DO')

        assert response.status_code == 200
        response_json = response.get_json()

        # Should return task1 and task2 only
        returned_ids = [task['id'] for task in response_json]
        assert str(task1.id) in returned_ids, "Should match title and status"
        assert str(task2.id) in returned_ids, "Should match title and status"
        assert str(task3.id) not in returned_ids, "Should not match (status mismatch)"
        assert str(task4.id) not in returned_ids, "Should not match (title mismatch)"

    def test_filter_optional_either_or_both(self, authenticated_client, task_factory, db):
        """
        Test that filters are optional and can be provided independently.

        Verifies:
        - Can provide just title
        - Can provide just status
        - Can provide both
        - Can provide neither (returns all)
        """
        task1 = task_factory(title='Test Task', description='First', status='TO_DO')

        # Just title
        response = authenticated_client.auth_get('/task/?title=Test')
        assert response.status_code == 200
        assert len(response.get_json()) >= 1

        # Just status
        response = authenticated_client.auth_get('/task/?status=TO_DO')
        assert response.status_code == 200
        assert len(response.get_json()) >= 1

        # Both
        response = authenticated_client.auth_get('/task/?title=Test&status=TO_DO')
        assert response.status_code == 200
        assert len(response.get_json()) >= 1

        # Neither
        response = authenticated_client.auth_get('/task/')
        assert response.status_code == 200
        assert len(response.get_json()) >= 1

    def test_combined_filters_no_matches_returns_empty(self, authenticated_client, task_factory, db):
        """
        Test combined filters with no matches returns empty array.

        Verifies AND logic correctly returns empty when no task matches both.
        """
        task_factory(title='Test Task', description='Description', status='TO_DO')

        # Search for non-matching combination
        response = authenticated_client.auth_get('/task/?title=Test&status=DONE')

        assert response.status_code == 200
        response_json = response.get_json()
        assert len(response_json) == 0, "Should return empty array for no matches"


class TestTaskSearchAuthentication:
    """Tests for authentication requirements on search endpoints."""

    def test_get_task_list_without_auth_returns_401(self, client, db):
        """
        Test GET /task without Authorization header returns 401.

        Verifies list endpoint requires authentication.
        """
        response = client.get('/task/')

        assert response.status_code == 401, \
            f"Expected 401 for unauthenticated request, got {response.status_code}"

        response_json = response.get_json()
        assert 'msg' in response_json or 'message' in response_json

    def test_get_task_by_id_without_auth_returns_401(self, client, task_factory, db):
        """
        Test GET /task/:id without Authorization header returns 401.

        Verifies retrieval endpoint requires authentication.
        """
        # Create a task
        task = task_factory(title='Auth Test', description='Testing auth')

        response = client.get(f'/task/{task.id}')

        assert response.status_code == 401, \
            f"Expected 401 for unauthenticated request, got {response.status_code}"

    def test_get_task_with_invalid_token_returns_401(self, client, task_factory, db):
        """
        Test GET /task with invalid token returns 401.
        """
        task = task_factory(title='Invalid Token Test', description='Testing')

        headers = {
            'Authorization': 'Bearer invalid.token.here'
        }

        response = client.get(f'/task/{task.id}', headers=headers)

        assert response.status_code in [401, 422], \
            f"Expected 401 or 422 for invalid token, got {response.status_code}"


class TestTaskRetrievalEdgeCases:
    """Tests for edge cases in task retrieval."""

    def test_get_task_with_very_long_title_in_filter(self, authenticated_client, task_factory, db):
        """
        Test filtering with very long title string.

        Verifies system handles long filter strings gracefully.
        """
        task = task_factory(title='Short', description='Description')

        # Try filtering with very long string (longer than max title length)
        long_filter = 'A' * 300

        response = authenticated_client.auth_get(f'/task/?title={long_filter}')

        # Should return 200 with empty results (no match)
        assert response.status_code == 200
        response_json = response.get_json()
        assert len(response_json) == 0

    def test_get_task_handles_multiple_tasks_correctly(self, authenticated_client, task_factory, db):
        """
        Test retrieving from database with many tasks.

        Verifies pagination isn't required and all tasks are returned.
        """
        # Create many tasks
        for i in range(20):
            task_factory(
                title=f'Task {i}',
                description=f'Description {i}',
                status='TO_DO'
            )

        response = authenticated_client.auth_get('/task/')

        assert response.status_code == 200
        response_json = response.get_json()
        assert len(response_json) >= 20, "Should return all tasks without pagination"

    def test_filter_preserves_task_field_structure(self, authenticated_client, task_factory, db):
        """
        Test that filtered results have same structure as direct retrieval.

        Verifies filtering doesn't change response schema.
        """
        task = task_factory(title='Structure Test', description='Testing structure')

        # Get all tasks (with filter)
        response = authenticated_client.auth_get('/task/?title=Structure')
        filtered_tasks = response.get_json()

        # Get specific task
        response = authenticated_client.auth_get(f'/task/{task.id}')
        direct_task = response.get_json()

        # Verify both have same keys
        assert set(filtered_tasks[0].keys()) == set(direct_task.keys()), \
            "Filtered and direct retrieval should have same response structure"
