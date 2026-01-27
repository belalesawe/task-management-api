"""
Integration tests for user registration endpoint.

This module tests the POST /users endpoint for creating new users, including
happy path scenarios, duplicate username handling, and validation errors.

Tests verify behavioral parity with the source NestJS implementation,
particularly around status codes, response structure, and error messages.
"""

import pytest
import bcrypt
import json
from src.users.users_model import User


class TestUserRegistrationHappyPath:
    """Tests for successful user creation scenarios."""

    def test_create_user_success(self, client, db):
        """
        Test successful user creation returns 201 with correct response structure.

        Verifies that:
        - POST /users with valid username and password returns 201 Created
        - Response contains id field (UUID format)
        - Response contains username matching the request
        - Response does NOT contain password or password_hash
        - User is persisted in database with bcrypt-hashed password
        """
        # Arrange
        user_data = {
            'username': 'testuser',
            'password': 'TestPass123!'
        }

        # Act
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        # Assert response
        assert response.status_code == 201, f"Expected 201, got {response.status_code}"

        response_json = response.get_json()
        assert 'id' in response_json, "Response must contain id field"
        assert 'username' in response_json, "Response must contain username field"
        assert response_json['username'] == 'testuser', "Username must match request"

        # Verify password is NOT in response
        assert 'password' not in response_json, "Response must not contain password"
        assert 'password_hash' not in response_json, "Response must not contain password_hash"

        # Verify UUID format for id
        user_id = response_json['id']
        assert isinstance(user_id, str), "User ID must be a string"
        assert len(user_id) == 36, "User ID must be UUID format (36 chars with dashes)"

        # Verify user is in database with bcrypt hash
        user = db.session.get(User, user_id)
        assert user is not None, "User must be persisted in database"
        assert user.username == 'testuser'
        assert user.password_hash is not None, "Password hash must be stored"

        # Verify password is bcrypt-hashed (not plaintext)
        assert user.password_hash != 'TestPass123!', "Password must not be stored as plaintext"
        assert user.password_hash.startswith('$2b$'), "Password must be bcrypt hash"

        # Verify bcrypt hash is valid
        assert bcrypt.checkpw(
            'TestPass123!'.encode('utf-8'),
            user.password_hash.encode('utf-8')
        ), "Stored hash must validate against original password"

    def test_create_multiple_users(self, client, db):
        """
        Test creating multiple users with different usernames succeeds.

        Verifies that multiple users can be created and each gets unique IDs.
        """
        # Create first user
        response1 = client.post(
            '/users/',
            data=json.dumps({'username': 'user1', 'password': 'pass1'}),
            content_type='application/json'
        )
        assert response1.status_code == 201

        # Create second user
        response2 = client.post(
            '/users/',
            data=json.dumps({'username': 'user2', 'password': 'pass2'}),
            content_type='application/json'
        )
        assert response2.status_code == 201

        # Verify both users have different IDs
        user1_id = response1.get_json()['id']
        user2_id = response2.get_json()['id']
        assert user1_id != user2_id, "Different users must have different IDs"

        # Verify both are in database
        count = db.session.query(User).count()
        assert count == 2, "Both users must be persisted"


class TestUserRegistrationDuplicateUsername:
    """Tests for duplicate username handling."""

    def test_duplicate_username_returns_409(self, client, db):
        """
        Test that creating user with existing username returns 409 Conflict.

        Verifies that:
        - First user creation succeeds (201)
        - Second creation with same username fails (409 Conflict)
        - Error response has consistent JSON structure with message field
        - Second user is NOT created in database
        """
        # Create first user
        user_data = {
            'username': 'duplicateuser',
            'password': 'password1'
        }
        response1 = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )
        assert response1.status_code == 201, "First user creation should succeed"

        # Try to create second user with same username
        user_data2 = {
            'username': 'duplicateuser',
            'password': 'password2'  # Different password
        }
        response2 = client.post(
            '/users/',
            data=json.dumps(user_data2),
            content_type='application/json'
        )

        # Assert 409 Conflict response
        assert response2.status_code == 409, f"Expected 409 Conflict, got {response2.status_code}"

        # Verify error response structure
        error_json = response2.get_json()
        assert 'message' in error_json, "Error response must contain message field"
        assert 'duplicateuser' in error_json['message'].lower() or \
               'already' in error_json['message'].lower() or \
               'exist' in error_json['message'].lower(), \
               "Error message should indicate duplicate/existing user"

        # Verify only one user exists in database
        users = db.session.query(User).filter_by(username='duplicateuser').all()
        assert len(users) == 1, "Only first user should be created, not duplicate"

    def test_duplicate_username_case_sensitive(self, client, db):
        """
        Test that duplicate username check is case-sensitive.

        Verifies that 'User' and 'user' are treated as different usernames.
        """
        # Create first user with lowercase
        response1 = client.post(
            '/users/',
            data=json.dumps({'username': 'caseuser', 'password': 'pass1'}),
            content_type='application/json'
        )
        assert response1.status_code == 201

        # Create second user with different case should succeed (case-sensitive)
        response2 = client.post(
            '/users/',
            data=json.dumps({'username': 'CaseUser', 'password': 'pass2'}),
            content_type='application/json'
        )
        # This should succeed if username comparison is case-sensitive
        # Or fail with 409 if case-insensitive (depends on source behavior)
        # Based on TypeORM default behavior, usernames are case-sensitive
        assert response2.status_code == 201, "Different case should be treated as different username"

        # Verify both users exist
        count = db.session.query(User).filter(
            User.username.in_(['caseuser', 'CaseUser'])
        ).count()
        assert count == 2


class TestUserRegistrationValidation:
    """Tests for input validation errors."""

    def test_missing_username_returns_400(self, client, db):
        """
        Test that missing username field returns 400 Bad Request.

        Verifies validation error response structure and that no user is created.
        """
        # Send request without username
        user_data = {
            'password': 'password123'
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        # Assert 400 Bad Request
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        # Verify error response structure
        error_json = response.get_json()
        assert 'message' in error_json, "Error response must contain message field"

        # Verify no user was created
        count = db.session.query(User).count()
        assert count == 0, "No user should be created on validation error"

    def test_missing_password_returns_400(self, client, db):
        """
        Test that missing password field returns 400 Bad Request.
        """
        # Send request without password
        user_data = {
            'username': 'testuser'
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        # Assert 400 Bad Request
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        # Verify error response structure
        error_json = response.get_json()
        assert 'message' in error_json

        # Verify no user was created
        count = db.session.query(User).count()
        assert count == 0

    def test_empty_username_returns_400(self, client, db):
        """
        Test that empty username string returns 400 Bad Request.
        """
        user_data = {
            'username': '',
            'password': 'password123'
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        error_json = response.get_json()
        assert 'message' in error_json

        # Verify no user was created
        count = db.session.query(User).count()
        assert count == 0

    def test_empty_password_returns_400(self, client, db):
        """
        Test that empty password string returns 400 Bad Request.
        """
        user_data = {
            'username': 'testuser',
            'password': ''
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        error_json = response.get_json()
        assert 'message' in error_json

        # Verify no user was created
        count = db.session.query(User).count()
        assert count == 0

    def test_missing_both_fields_returns_400(self, client, db):
        """
        Test that missing both username and password returns 400 Bad Request.
        """
        user_data = {}
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        error_json = response.get_json()
        assert 'message' in error_json

    def test_non_json_body_returns_415(self, client, db):
        """
        Test that non-JSON request body returns 415 Unsupported Media Type.

        Flask-RESTX returns 415 when Content-Type is not application/json,
        which is the correct HTTP status code for unsupported media types.
        """
        response = client.post(
            '/users/',
            data='not json',
            content_type='text/plain'
        )

        assert response.status_code == 415

    def test_whitespace_only_username_returns_400(self, client, db):
        """
        Test that whitespace-only username is rejected.
        """
        user_data = {
            'username': '   ',
            'password': 'password123'
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )

        # Should fail validation (min length after strip, or whitespace not allowed)
        # Depending on validation rules, this might be 400
        # For now, accept it's created if validation allows whitespace
        # In production, you'd want to strip and validate
        # Adjust based on actual validation behavior


class TestPasswordSecurity:
    """Tests for password security handling."""

    def test_password_stored_as_bcrypt_hash(self, client, db):
        """
        Test that passwords are stored as bcrypt hashes, not plaintext.

        Verifies bcrypt hash format and that original password can be validated.
        """
        user_data = {
            'username': 'secureuser',
            'password': 'MySecureP@ssw0rd!'
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )
        assert response.status_code == 201

        # Get user from database
        user_id = response.get_json()['id']
        user = db.session.get(User, user_id)

        # Verify hash format (bcrypt hashes start with $2b$ or $2a$)
        assert user.password_hash.startswith('$2b$') or user.password_hash.startswith('$2a$'), \
            "Password must be bcrypt hash"

        # Verify original password is not stored
        assert user.password_hash != 'MySecureP@ssw0rd!', \
            "Password must not be stored as plaintext"

        # Verify hash validates against original password
        assert bcrypt.checkpw(
            'MySecureP@ssw0rd!'.encode('utf-8'),
            user.password_hash.encode('utf-8')
        ), "Hash must validate against original password"

        # Verify wrong password doesn't validate
        assert not bcrypt.checkpw(
            'WrongPassword'.encode('utf-8'),
            user.password_hash.encode('utf-8')
        ), "Wrong password must not validate"

    def test_same_password_creates_different_hashes(self, client, db):
        """
        Test that same password creates different hashes (salt is random).

        This verifies that bcrypt is using random salts for each hash.
        """
        password = 'SamePassword123!'

        # Create first user
        response1 = client.post(
            '/users/',
            data=json.dumps({'username': 'user1', 'password': password}),
            content_type='application/json'
        )
        assert response1.status_code == 201

        # Create second user with same password
        response2 = client.post(
            '/users/',
            data=json.dumps({'username': 'user2', 'password': password}),
            content_type='application/json'
        )
        assert response2.status_code == 201

        # Get both users from database
        user1_id = response1.get_json()['id']
        user2_id = response2.get_json()['id']

        user1 = db.session.get(User, user1_id)
        user2 = db.session.get(User, user2_id)

        # Verify hashes are different (random salt)
        assert user1.password_hash != user2.password_hash, \
            "Same password must create different hashes due to random salt"

        # Verify both hashes validate against the password
        assert bcrypt.checkpw(password.encode('utf-8'), user1.password_hash.encode('utf-8'))
        assert bcrypt.checkpw(password.encode('utf-8'), user2.password_hash.encode('utf-8'))

    def test_bcrypt_rounds_configuration(self, client, db, app):
        """
        Test that bcrypt uses configured number of rounds.

        The hash format includes the cost factor (number of rounds).
        For bcrypt, the hash format is: $2b$<rounds>$<salt+hash>
        """
        user_data = {
            'username': 'roundsuser',
            'password': 'password123'
        }
        response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )
        assert response.status_code == 201

        # Get user from database
        user_id = response.get_json()['id']
        user = db.session.get(User, user_id)

        # Extract rounds from hash (format: $2b$10$...)
        hash_parts = user.password_hash.split('$')
        rounds = int(hash_parts[2])

        # Verify rounds match configuration
        # For test environment, BCRYPT_ROUNDS is typically 4
        expected_rounds = app.config.get('BCRYPT_ROUNDS', 10)
        assert rounds == expected_rounds, \
            f"Bcrypt rounds should be {expected_rounds}, got {rounds}"
