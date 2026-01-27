"""
Integration tests for authentication/login endpoint.

This module tests the POST /auth/login endpoint for user authentication,
including successful login scenarios, invalid credentials handling, and
validation errors.

Tests verify JWT token generation, expiration times, token claims structure,
and behavioral parity with the source NestJS implementation.
"""

import pytest
import json
import jwt
from datetime import datetime, timezone


class TestAuthenticationSuccessfulLogin:
    """Tests for successful login scenarios."""

    def test_login_success_returns_token(self, client, user_factory, app):
        """
        Test successful login with valid credentials returns 200 with JWT token.

        Verifies that:
        - POST /auth/login with correct username and password returns 200 OK
        - Response contains token field (non-empty string)
        - Response contains expiresIn field (number matching JWT_EXPIRATION_TIME config)
        - Token can be decoded and contains sub (user id) and username claims
        - Token expiration claim matches the expiresIn value
        """
        # Create test user
        user = user_factory(username='loginuser', password='LoginPass123!')

        # Attempt login
        login_data = {
            'username': 'loginuser',
            'password': 'LoginPass123!'
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 200 OK response
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"

        # Verify response structure
        response_json = response.get_json()
        assert 'token' in response_json, "Response must contain token field"
        assert 'expiresIn' in response_json, "Response must contain expiresIn field"

        # Verify token is non-empty string
        token = response_json['token']
        assert isinstance(token, str), "Token must be a string"
        assert len(token) > 0, "Token must not be empty"

        # Verify expiresIn is a number
        expires_in = response_json['expiresIn']
        assert isinstance(expires_in, int), "expiresIn must be an integer"

        # Verify expiresIn matches configuration
        expected_expiration = app.config['JWT_ACCESS_TOKEN_EXPIRES']
        assert expires_in == expected_expiration, \
            f"expiresIn should be {expected_expiration}, got {expires_in}"

        # Decode and verify JWT token
        decoded_token = jwt.decode(
            token,
            app.config['JWT_SECRET_KEY'],
            algorithms=['HS256']
        )

        # Verify token claims
        assert 'sub' in decoded_token, "Token must contain sub (subject) claim"
        assert 'username' in decoded_token, "Token must contain username claim"

        # Verify sub contains user ID
        assert decoded_token['sub'] == str(user.id), \
            "Token sub claim must match user ID"

        # Verify username claim
        assert decoded_token['username'] == 'loginuser', \
            "Token username claim must match username"

        # Verify expiration claim exists
        assert 'exp' in decoded_token, "Token must contain exp (expiration) claim"

        # Verify expiration is in the future
        exp_timestamp = decoded_token['exp']
        current_timestamp = datetime.now(timezone.utc).timestamp()
        assert exp_timestamp > current_timestamp, "Token must not be expired"

        # Verify expiration is approximately correct (within 10 seconds tolerance)
        expected_exp = current_timestamp + expires_in
        assert abs(exp_timestamp - expected_exp) < 10, \
            "Token expiration must approximately match expiresIn"

    def test_login_with_different_users(self, client, user_factory):
        """
        Test that different users can login and receive different tokens.

        Verifies that each user gets a unique token with their own user ID.
        """
        # Create two users
        user1 = user_factory(username='user1', password='pass1')
        user2 = user_factory(username='user2', password='pass2')

        # Login as user1
        response1 = client.post(
            '/auth/login',
            data=json.dumps({'username': 'user1', 'password': 'pass1'}),
            content_type='application/json'
        )
        assert response1.status_code == 200
        token1 = response1.get_json()['token']

        # Login as user2
        response2 = client.post(
            '/auth/login',
            data=json.dumps({'username': 'user2', 'password': 'pass2'}),
            content_type='application/json'
        )
        assert response2.status_code == 200
        token2 = response2.get_json()['token']

        # Verify tokens are different
        assert token1 != token2, "Different users must receive different tokens"

    def test_login_multiple_times_generates_new_tokens(self, client, user_factory):
        """
        Test that logging in multiple times generates new tokens each time.

        Verifies token generation is not idempotent (each login creates new token).
        """
        # Create test user
        user_factory(username='multiuser', password='multipass')

        login_data = {
            'username': 'multiuser',
            'password': 'multipass'
        }

        # Login first time
        response1 = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )
        assert response1.status_code == 200
        token1 = response1.get_json()['token']

        # Login second time (immediately after)
        response2 = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )
        assert response2.status_code == 200
        token2 = response2.get_json()['token']

        # Tokens should be different (different iat claim at minimum)
        assert token1 != token2, "Multiple logins should generate new tokens"


class TestAuthenticationInvalidCredentials:
    """Tests for invalid credential handling."""

    def test_login_with_nonexistent_username_returns_401(self, client, db):
        """
        Test that login with non-existent username returns 401 Unauthorized.

        Verifies that:
        - Login with username that doesn't exist returns 401
        - Error response has consistent JSON structure with message field
        - No token is returned in error cases
        """
        login_data = {
            'username': 'nonexistentuser',
            'password': 'somepassword'
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 401 Unauthorized
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"

        # Verify error response structure
        error_json = response.get_json()
        assert 'message' in error_json, "Error response must contain message field"
        assert 'token' not in error_json, "Error response must not contain token"

        # Verify error message indicates invalid credentials
        assert 'invalid' in error_json['message'].lower() or \
               'unauthorized' in error_json['message'].lower() or \
               'credential' in error_json['message'].lower(), \
               "Error message should indicate invalid credentials"

    def test_login_with_wrong_password_returns_401(self, client, user_factory):
        """
        Test that login with correct username but wrong password returns 401.

        Verifies password validation is working correctly.
        """
        # Create test user
        user_factory(username='testuser', password='CorrectPassword123!')

        # Attempt login with wrong password
        login_data = {
            'username': 'testuser',
            'password': 'WrongPassword123!'
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 401 Unauthorized
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"

        # Verify error response structure
        error_json = response.get_json()
        assert 'message' in error_json
        assert 'token' not in error_json, "No token should be returned for wrong password"

    def test_login_with_empty_password_vs_user_with_empty_hash(self, client, user_factory):
        """
        Test that empty password doesn't match any user.

        This is an edge case to ensure empty passwords are validated properly.
        """
        # Create user with normal password
        user_factory(username='normaluser', password='NormalPassword')

        # Try to login with empty password
        # This should fail validation first (400), but if it reaches auth, it's 401
        login_data = {
            'username': 'normaluser',
            'password': ''
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Should be 400 (validation) or 401 (auth failure)
        assert response.status_code in [400, 401]

        # No token should be returned
        response_json = response.get_json()
        assert 'token' not in response_json


class TestAuthenticationValidation:
    """Tests for login input validation."""

    def test_login_missing_username_returns_400(self, client):
        """
        Test that missing username field returns 400 Bad Request.

        Verifies validation error response structure.
        """
        login_data = {
            'password': 'password123'
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 400 Bad Request
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        # Verify error response structure
        error_json = response.get_json()
        assert 'message' in error_json, "Error response must contain message field"

    def test_login_missing_password_returns_400(self, client):
        """
        Test that missing password field returns 400 Bad Request.
        """
        login_data = {
            'username': 'testuser'
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 400 Bad Request
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        # Verify error response structure
        error_json = response.get_json()
        assert 'message' in error_json

    def test_login_empty_username_returns_400(self, client):
        """
        Test that empty username string returns 400 Bad Request.
        """
        login_data = {
            'username': '',
            'password': 'password123'
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 400 Bad Request
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        error_json = response.get_json()
        assert 'message' in error_json

    def test_login_empty_password_returns_400(self, client):
        """
        Test that empty password string returns 400 Bad Request.
        """
        login_data = {
            'username': 'testuser',
            'password': ''
        }
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 400 Bad Request
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        error_json = response.get_json()
        assert 'message' in error_json

    def test_login_missing_both_fields_returns_400(self, client):
        """
        Test that missing both username and password returns 400 Bad Request.
        """
        login_data = {}
        response = client.post(
            '/auth/login',
            data=json.dumps(login_data),
            content_type='application/json'
        )

        # Assert 400 Bad Request
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"

        error_json = response.get_json()
        assert 'message' in error_json

    def test_login_non_json_body_returns_415(self, client):
        """
        Test that non-JSON request body returns 415 Unsupported Media Type.

        Flask-RESTX returns 415 when Content-Type is not application/json,
        which is the correct HTTP status code for unsupported media types.
        """
        response = client.post(
            '/auth/login',
            data='not json',
            content_type='text/plain'
        )

        # Assert 415 Unsupported Media Type
        assert response.status_code == 415


class TestJWTTokenStructure:
    """Tests for JWT token structure and claims."""

    def test_token_contains_required_claims(self, client, user_factory, app):
        """
        Test that generated JWT tokens contain all required claims.

        Required claims:
        - sub: user ID
        - username: username
        - exp: expiration timestamp
        - iat: issued at timestamp
        """
        # Create test user
        user = user_factory(username='claimsuser', password='password')

        # Login
        response = client.post(
            '/auth/login',
            data=json.dumps({'username': 'claimsuser', 'password': 'password'}),
            content_type='application/json'
        )
        assert response.status_code == 200

        token = response.get_json()['token']

        # Decode token
        decoded = jwt.decode(
            token,
            app.config['JWT_SECRET_KEY'],
            algorithms=['HS256']
        )

        # Verify required claims exist
        assert 'sub' in decoded, "Token must have sub claim"
        assert 'username' in decoded, "Token must have username claim"
        assert 'exp' in decoded, "Token must have exp claim"
        assert 'iat' in decoded, "Token must have iat claim"

        # Verify claim values
        assert decoded['sub'] == str(user.id)
        assert decoded['username'] == 'claimsuser'

    def test_token_signature_validation(self, client, user_factory, app):
        """
        Test that token signature can be validated with JWT secret.

        Verifies that tokens are signed with the configured secret key.
        """
        # Create test user
        user_factory(username='siguser', password='password')

        # Login
        response = client.post(
            '/auth/login',
            data=json.dumps({'username': 'siguser', 'password': 'password'}),
            content_type='application/json'
        )
        token = response.get_json()['token']

        # This should not raise an exception (valid signature)
        decoded = jwt.decode(
            token,
            app.config['JWT_SECRET_KEY'],
            algorithms=['HS256']
        )
        assert decoded is not None

        # Try to decode with wrong secret (should fail)
        with pytest.raises(jwt.InvalidSignatureError):
            jwt.decode(
                token,
                'wrong-secret-key',
                algorithms=['HS256']
            )

    def test_token_algorithm_is_hs256(self, client, user_factory, app):
        """
        Test that tokens use HS256 algorithm (HMAC with SHA-256).
        """
        # Create test user
        user_factory(username='algouser', password='password')

        # Login
        response = client.post(
            '/auth/login',
            data=json.dumps({'username': 'algouser', 'password': 'password'}),
            content_type='application/json'
        )
        token = response.get_json()['token']

        # Decode token header to check algorithm
        unverified_header = jwt.get_unverified_header(token)
        assert unverified_header['alg'] == 'HS256', \
            "Token must use HS256 algorithm"


class TestEndToEndAuthFlow:
    """Tests for complete authentication flow scenarios."""

    def test_register_and_login_flow(self, client, db):
        """
        Test complete flow: register new user, then login with those credentials.

        This is an end-to-end scenario test that verifies the integration
        between user registration and authentication.
        """
        # Register new user
        user_data = {
            'username': 'e2euser',
            'password': 'E2EPassword123!'
        }
        register_response = client.post(
            '/users/',
            data=json.dumps(user_data),
            content_type='application/json'
        )
        assert register_response.status_code == 201, "Registration should succeed"

        # Login with same credentials
        login_response = client.post(
            '/auth/login',
            data=json.dumps(user_data),
            content_type='application/json'
        )
        assert login_response.status_code == 200, "Login should succeed with registered credentials"

        # Verify token is returned
        login_json = login_response.get_json()
        assert 'token' in login_json
        assert 'expiresIn' in login_json

        # Verify user IDs match
        register_json = register_response.get_json()
        assert 'id' in register_json

        # Decode token and verify it contains the same user ID
        import jwt
        from flask import current_app
        token = login_json['token']
        with client.application.app_context():
            decoded = jwt.decode(
                token,
                current_app.config['JWT_SECRET_KEY'],
                algorithms=['HS256']
            )
            assert decoded['sub'] == register_json['id'], \
                "Token should contain the registered user's ID"
