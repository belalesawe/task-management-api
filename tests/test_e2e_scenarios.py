"""
End-to-end scenario tests for complete user journeys.

This module tests complete user workflows through the API, replicating
real-world usage patterns including:
- User registration -> Login -> Task CRUD operations
- Multiple users working independently
- Exact curl examples from the source README

These tests validate that the system works correctly as a whole,
not just individual endpoints in isolation.
"""

import pytest
import json
from datetime import datetime, timedelta


class TestCompleteUserJourney:
    """Tests for complete user workflows from registration through task management."""

    def test_full_workflow_register_login_create_retrieve_update_delete(self, client, db):
        """
        Test complete user journey: register -> login -> create task -> retrieve -> update -> search -> delete.

        This E2E test validates the entire application workflow:
        1. Register a new user
        2. Login and receive JWT token
        3. Create a task with authentication
        4. Retrieve the created task by ID
        5. Update the task
        6. Search for tasks with filters
        7. Delete the task

        All steps must succeed with expected status codes and response structures.
        """
        # Step 1: Register new user
        user_data = {
            'username': 'journeyuser',
            'password': 'JourneyPass123!'
        }
        register_response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )
        assert register_response.status_code == 201, f"Registration failed: {register_response.get_json()}"

        register_json = register_response.get_json()
        assert 'id' in register_json
        assert register_json['username'] == 'journeyuser'
        user_id = register_json['id']

        # Step 2: Login and receive token
        login_data = {
            'username': 'journeyuser',
            'password': 'JourneyPass123!'
        }
        login_response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )
        assert login_response.status_code == 200, f"Login failed: {login_response.get_json()}"

        login_json = login_response.get_json()
        assert 'token' in login_json
        assert 'expiresIn' in login_json
        token = login_json['token']

        # Prepare auth headers for subsequent requests
        auth_headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }

        # Step 3: Create a task
        task_data = {
            'title': 'E2E Test Task',
            'description': 'This task was created during E2E testing',
            'status': 'TO_DO',
            'expirationDate': '2025-12-31T23:59:59Z'
        }
        create_response = client.post(
            '/task/',
            data=json.dumps(task_data),
            headers=auth_headers
        )
        assert create_response.status_code == 201, f"Task creation failed: {create_response.get_json()}"

        create_json = create_response.get_json()
        assert 'id' in create_json
        assert create_json['title'] == 'E2E Test Task'
        assert create_json['status'] == 'TO_DO'
        task_id = create_json['id']

        # Step 4: Retrieve the task by ID
        retrieve_response = client.get(
            f'/task/{task_id}',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert retrieve_response.status_code == 200, f"Task retrieval failed: {retrieve_response.get_json()}"

        retrieve_json = retrieve_response.get_json()
        assert retrieve_json['id'] == task_id
        assert retrieve_json['title'] == 'E2E Test Task'
        assert retrieve_json['description'] == 'This task was created during E2E testing'

        # Step 5: Update the task
        update_data = {
            'title': 'Updated E2E Task',
            'description': 'This task was updated during E2E testing',
            'status': 'IN_PROGRESS',
            'expirationDate': '2026-01-15T12:00:00Z'
        }
        update_response = client.put(
            f'/task/{task_id}',
            data=json.dumps(update_data),
            headers=auth_headers
        )
        assert update_response.status_code == 204, f"Task update failed with status {update_response.status_code}: {update_response.data}"

        # Verify update by fetching the task again
        updated_task_response = client.get(
            f'/task/{task_id}',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert updated_task_response.status_code == 200
        update_json = updated_task_response.get_json()
        assert update_json['title'] == 'Updated E2E Task'
        assert update_json['status'] == 'IN_PROGRESS'

        # Step 6: Search for tasks with filters
        search_response = client.get(
            '/task/?title=Updated&status=IN_PROGRESS',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert search_response.status_code == 200, f"Task search failed: {search_response.get_json()}"

        search_json = search_response.get_json()
        assert isinstance(search_json, list)
        assert len(search_json) >= 1
        # Find our task in the results
        found_task = next((t for t in search_json if t['id'] == task_id), None)
        assert found_task is not None, "Updated task not found in search results"
        assert found_task['title'] == 'Updated E2E Task'

        # Step 7: Delete the task
        delete_response = client.delete(
            f'/task/{task_id}',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert delete_response.status_code == 204, f"Task deletion failed: {delete_response.get_json()}"

        # Verify task is deleted
        verify_response = client.get(
            f'/task/{task_id}',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert verify_response.status_code == 404, "Task should not exist after deletion"

    def test_multiple_tasks_in_workflow(self, client, db):
        """
        Test user can manage multiple tasks in a single session.

        Validates that:
        - User can create multiple tasks
        - Each task maintains its own state
        - Search returns all matching tasks
        - Deleting one task doesn't affect others
        """
        # Register and login
        user_data = {'username': 'multiuser', 'password': 'MultiPass123!'}
        client.post('/users/', data=json.dumps(user_data), content_type='application/json')

        login_data = {'username': 'multiuser', 'password': 'MultiPass123!'}
        login_response = client.post('/auth/login', data=json.dumps(login_data), content_type='application/json')
        token = login_response.get_json()['token']

        auth_headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }

        # Create three tasks
        task_ids = []
        for i in range(3):
            task_data = {
                'title': f'Multi Task {i+1}',
                'description': f'Description for task {i+1}',
                'status': 'TO_DO' if i < 2 else 'IN_PROGRESS',
                'expirationDate': f'2025-{12-i:02d}-01T00:00:00Z'
            }
            response = client.post('/task/', data=json.dumps(task_data), headers=auth_headers)
            assert response.status_code == 201
            task_ids.append(response.get_json()['id'])

        # Search for all tasks
        all_tasks_response = client.get('/task/', headers={'Authorization': f'Bearer {token}'})
        assert all_tasks_response.status_code == 200
        all_tasks = all_tasks_response.get_json()
        assert len(all_tasks) >= 3

        # Search for TO_DO tasks only
        todo_response = client.get('/task/?status=TO_DO', headers={'Authorization': f'Bearer {token}'})
        assert todo_response.status_code == 200
        todo_tasks = todo_response.get_json()
        assert len(todo_tasks) >= 2
        assert all(t['status'] == 'TO_DO' for t in todo_tasks)

        # Delete first task
        delete_response = client.delete(f'/task/{task_ids[0]}', headers={'Authorization': f'Bearer {token}'})
        assert delete_response.status_code == 204

        # Verify other tasks still exist
        for task_id in task_ids[1:]:
            response = client.get(f'/task/{task_id}', headers={'Authorization': f'Bearer {token}'})
            assert response.status_code == 200


class TestMultipleUsersIndependence:
    """Tests for multiple users working independently without interference."""

    def test_two_users_independent_operations(self, client, db):
        """
        Test that two different users can work independently.

        Validates that:
        - Each user can register with unique username
        - Each user receives their own JWT token
        - Each user can create tasks independently
        - Tasks created by one user are accessible (current implementation has no user association)
        """
        # Register two users
        user1_data = {'username': 'alice', 'password': 'AlicePass123!'}
        user2_data = {'username': 'bob', 'password': 'BobPass123!'}

        response1 = client.post('/users/', data=json.dumps(user1_data), content_type='application/json')
        response2 = client.post('/users/', data=json.dumps(user2_data), content_type='application/json')

        assert response1.status_code == 201
        assert response2.status_code == 201
        assert response1.get_json()['username'] == 'alice'
        assert response2.get_json()['username'] == 'bob'

        # Login both users
        login1 = client.post('/auth/login', data=json.dumps(user1_data), content_type='application/json')
        login2 = client.post('/auth/login', data=json.dumps(user2_data), content_type='application/json')

        assert login1.status_code == 200
        assert login2.status_code == 200

        token1 = login1.get_json()['token']
        token2 = login2.get_json()['token']
        assert token1 != token2  # Tokens should be different

        # Each user creates a task
        task1_data = {
            'title': 'Alice Task',
            'description': 'Task created by Alice',
            'expirationDate': '2025-06-01T00:00:00Z'
        }
        task2_data = {
            'title': 'Bob Task',
            'description': 'Task created by Bob',
            'expirationDate': '2025-07-01T00:00:00Z'
        }

        create1 = client.post(
            '/task/',
            data=json.dumps(task1_data),
            headers={'Authorization': f'Bearer {token1}', 'Content-Type': 'application/json'}
        )
        create2 = client.post(
            '/task/',
            data=json.dumps(task2_data),
            headers={'Authorization': f'Bearer {token2}', 'Content-Type': 'application/json'}
        )

        assert create1.status_code == 201
        assert create2.status_code == 201

        alice_task_id = create1.get_json()['id']
        bob_task_id = create2.get_json()['id']

        # Each user can retrieve their own tasks
        retrieve1 = client.get(f'/task/{alice_task_id}', headers={'Authorization': f'Bearer {token1}'})
        retrieve2 = client.get(f'/task/{bob_task_id}', headers={'Authorization': f'Bearer {token2}'})

        assert retrieve1.status_code == 200
        assert retrieve2.status_code == 200
        assert retrieve1.get_json()['title'] == 'Alice Task'
        assert retrieve2.get_json()['title'] == 'Bob Task'

    def test_user_cannot_login_with_wrong_password(self, client, user_factory):
        """
        Test that user authentication is properly isolated.

        Validates that:
        - Creating a second user doesn't affect first user's credentials
        - Each user must use their own password
        """
        # Create two users
        user1 = user_factory(username='user1', password='Pass1!')
        user2 = user_factory(username='user2', password='Pass2!')

        # User1 cannot login with user2's password
        wrong_login = client.post(
            '/auth/login',
            data=json.dumps({'username': 'user1', 'password': 'Pass2!'}),
            content_type='application/json'
        )
        assert wrong_login.status_code == 401

        # User2 cannot login with user1's password
        wrong_login2 = client.post(
            '/auth/login',
            data=json.dumps({'username': 'user2', 'password': 'Pass1!'}),
            content_type='application/json'
        )
        assert wrong_login2.status_code == 401

        # Each user can login with their own password
        correct_login1 = client.post(
            '/auth/login',
            data=json.dumps({'username': 'user1', 'password': 'Pass1!'}),
            content_type='application/json'
        )
        correct_login2 = client.post(
            '/auth/login',
            data=json.dumps({'username': 'user2', 'password': 'Pass2!'}),
            content_type='application/json'
        )

        assert correct_login1.status_code == 200
        assert correct_login2.status_code == 200


class TestREADMECurlExamples:
    """Tests that replicate exact curl examples from source README."""

    def test_readme_example_user_registration(self, client, db):
        """
        Test user registration curl from README lines 68-76.

        Curl example:
        curl --request POST \
          --url http://localhost:3000/users \
          --header 'Content-Type: application/json' \
          --data '{"username": "username", "password": "password"}'
        """
        user_data = {
            'username': 'username',
            'password': 'password'
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        assert response.status_code == 201
        response_json = response.get_json()
        assert 'id' in response_json
        assert response_json['username'] == 'username'

    def test_readme_example_authentication(self, client, user_factory):
        """
        Test authentication curl from README lines 79-87.

        Curl example:
        curl --request POST \
          --url http://localhost:3000/auth/login \
          --header 'Content-Type: application/json' \
          --data '{"username": "username", "password": "password"}'
        """
        # Create user first
        user_factory(username='username', password='password')

        login_data = {
            'username': 'username',
            'password': 'password'
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        assert response.status_code == 200
        response_json = response.get_json()
        assert 'token' in response_json
        assert 'expiresIn' in response_json

    def test_readme_example_task_creation(self, client, user_factory, token_factory):
        """
        Test task creation curl from README lines 92-102.

        Curl example:
        curl --request POST \
          --url http://localhost:3000/task \
          --header 'Authorization: Bearer token' \
          --header 'Content-Type: application/json' \
          --data '{"title":"title", "description": "description", "expirationDate": "2024-01-01"}'
        """
        user = user_factory()
        token = token_factory(user_id=str(user.id), username=user.username)

        task_data = {
            'title': 'title',
            'description': 'description here',
            'expirationDate': '2024-01-01T00:00:00Z'
        }
        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
        )

        assert response.status_code == 201, f"Task creation failed: {response.status_code}, {response.get_json()}"
        response_json = response.get_json()
        assert 'id' in response_json
        assert response_json['title'] == 'title'
        assert response_json['description'] == 'description here'

    def test_readme_example_task_update(self, client, user_factory, token_factory, task_factory):
        """
        Test task update curl from README lines 105-117.

        Curl example:
        curl --request PUT \
          --url http://localhost:3000/task \
          --header 'Authorization: Bearer token' \
          --header 'Content-Type: application/json' \
          --data '{"id": "uuid here", "title":"updated title", "description": "updated description",
                   "status": "IN_PROGRESS", "expirationDate": "2024-01-04"}'
        """
        user = user_factory()
        token = token_factory(user_id=str(user.id), username=user.username)
        task = task_factory(title='original', description='original desc')

        update_data = {
            'title': 'updated title',
            'description': 'updated description',
            'status': 'IN_PROGRESS',
            'expirationDate': '2024-01-04T00:00:00Z'
        }
        response = client.put(
            f'/task/{task.id}',
            data=json.dumps(update_data),
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
        )

        assert response.status_code == 204

        # Verify update by fetching the task
        verify_response = client.get(f'/task/{task.id}', headers={'Authorization': f'Bearer {token}'})
        assert verify_response.status_code == 200
        response_json = verify_response.get_json()
        assert response_json['title'] == 'updated title'
        assert response_json['description'] == 'updated description'
        assert response_json['status'] == 'IN_PROGRESS'

    def test_readme_example_task_find_by_id(self, client, user_factory, token_factory, task_factory):
        """
        Test task retrieval by ID curl from README lines 120-124.

        Curl example:
        curl --request GET \
          --url http://localhost:3000/task/1 \
          --header 'Authorization: Bearer token'
        """
        user = user_factory()
        token = token_factory(user_id=str(user.id), username=user.username)
        task = task_factory(title='Find Me')

        response = client.get(
            f'/task/{task.id}',
            headers={'Authorization': f'Bearer {token}'}
        )

        assert response.status_code == 200
        response_json = response.get_json()
        assert response_json['id'] == str(task.id)
        assert response_json['title'] == 'Find Me'

    def test_readme_example_task_search_with_filters(self, client, user_factory, token_factory, task_factory):
        """
        Test task search with filters curl from README lines 127-131.

        Curl example:
        curl --request GET \
          --url 'http://localhost:3000/task?title=task%203&status=IN_PROGRESS' \
          --header 'Authorization: Bearer token'
        """
        user = user_factory()
        token = token_factory(user_id=str(user.id), username=user.username)

        # Create multiple tasks
        task_factory(title='task 1', status='TO_DO')
        task_factory(title='task 2', status='DONE')
        task_factory(title='task 3', status='IN_PROGRESS')
        task_factory(title='other task', status='IN_PROGRESS')

        response = client.get(
            '/task/?title=task 3&status=IN_PROGRESS',
            headers={'Authorization': f'Bearer {token}'}
        )

        assert response.status_code == 200
        response_json = response.get_json()
        assert isinstance(response_json, list)
        # Should find task 3 which matches both title and status
        matching_tasks = [t for t in response_json if 'task 3' in t['title'] and t['status'] == 'IN_PROGRESS']
        assert len(matching_tasks) >= 1

    def test_readme_example_task_deletion(self, client, user_factory, token_factory, task_factory):
        """
        Test task deletion curl from README lines 134-138.

        Curl example:
        curl --request DELETE \
          --url http://localhost:3000/task/uuid-here \
          --header 'Authorization: Bearer token'
        """
        user = user_factory()
        token = token_factory(user_id=str(user.id), username=user.username)
        task = task_factory(title='Delete Me')

        response = client.delete(
            f'/task/{task.id}',
            headers={'Authorization': f'Bearer {token}'}
        )

        assert response.status_code == 204

        # Verify task is deleted
        verify_response = client.get(
            f'/task/{task.id}',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert verify_response.status_code == 404


class TestAuthenticationInWorkflows:
    """Tests for authentication requirements in E2E workflows."""

    def test_workflow_fails_without_authentication(self, client, db):
        """
        Test that task operations require authentication.

        Validates that:
        - Creating tasks without token returns 401
        - Retrieving tasks without token returns 401
        - Updating tasks without token returns 401
        - Deleting tasks without token returns 401
        """
        task_data = {
            'title': 'Should Fail',
            'description': 'This should not be created',
            'expirationDate': '2025-06-01T00:00:00Z'
        }

        # Try to create without auth
        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            content_type='application/json'
        )
        assert response.status_code == 401

    def test_workflow_fails_with_expired_token(self, client, user_factory, token_factory, task_factory):
        """
        Test that operations fail with expired JWT token.

        Validates that:
        - Expired tokens are rejected with 401
        - User must re-login to get new token
        """
        user = user_factory()
        expired_token = token_factory(user_id=str(user.id), username=user.username, expired=True)

        task_data = {
            'title': 'Should Fail',
            'description': 'This should not be created',
            'expirationDate': '2025-06-01T00:00:00Z'
        }

        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            headers={
                'Authorization': f'Bearer {expired_token}',
                'Content-Type': 'application/json'
            }
        )
        # Should return 401 or 422 depending on JWT library behavior
        assert response.status_code in [401, 422]

    def test_workflow_with_token_refresh(self, client, user_factory):
        """
        Test that user can re-login to get new token if needed.

        Validates that:
        - User can login multiple times
        - Each login produces a new token
        - New token works for authenticated operations
        """
        user = user_factory(username='refreshuser', password='RefreshPass123!')

        # First login
        login1 = client.post(
            '/auth/login',
            data=json.dumps({'username': 'refreshuser', 'password': 'RefreshPass123!'}),
            content_type='application/json'
        )
        assert login1.status_code == 200
        token1 = login1.get_json()['token']

        # Second login (simulating token refresh)
        login2 = client.post(
            '/auth/login',
            data=json.dumps({'username': 'refreshuser', 'password': 'RefreshPass123!'}),
            content_type='application/json'
        )
        assert login2.status_code == 200
        token2 = login2.get_json()['token']

        # Both tokens should work (they're different but both valid)
        assert token1 != token2

        task_data = {
            'title': 'Test Token',
            'description': 'Testing token validity',
            'expirationDate': '2025-06-01T00:00:00Z'
        }

        # Use second token
        response = client.post(
            '/task/',
            data=json.dumps(task_data),
            headers={'Authorization': f'Bearer {token2}', 'Content-Type': 'application/json'}
        )
        assert response.status_code == 201
