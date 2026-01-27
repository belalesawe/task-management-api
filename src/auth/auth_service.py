"""
Auth service layer.

This module implements the business logic for authentication, including credential
validation and JWT token generation.

Design Decision: Services use Flask-JWT-Extended for token generation and bcrypt
for password verification, matching the security requirements from the specification.
"""

import bcrypt
from werkzeug.exceptions import Unauthorized
from flask import current_app
from flask_jwt_extended import create_access_token
from src.users.users_service import UsersService


class AuthService:
    """
    Service class for authentication-related business logic.

    Provides methods for validating user credentials and generating JWT tokens.
    """

    @staticmethod
    def login(data: dict) -> dict:
        """
        Authenticate user and generate JWT token.

        Args:
            data: Dictionary containing 'username' and 'password' fields

        Returns:
            Dictionary with 'token' and 'expiresIn' fields

        Raises:
            Unauthorized: If credentials are invalid (user not found or wrong password)
        """
        username = data['username']
        password = data['password']

        # Find user by username
        user = UsersService.find_by_username(username)

        if not user:
            raise Unauthorized('Invalid credentials')

        # Verify password against hash
        password_bytes = password.encode('utf-8')
        password_hash_bytes = user['password'].encode('utf-8')

        if not bcrypt.checkpw(password_bytes, password_hash_bytes):
            raise Unauthorized('Invalid credentials')

        # Generate JWT token with user ID as identity and username in additional claims
        token = create_access_token(
            identity=str(user['id']),
            additional_claims={'username': user['username']}
        )

        # Get expiration time from config (in seconds)
        expires_in = current_app.config['JWT_ACCESS_TOKEN_EXPIRES']

        return {
            'token': token,
            'expiresIn': expires_in
        }

    @staticmethod
    def validate_user(username: str, password: str) -> dict | None:
        """
        Validate user credentials without generating token.

        This is a helper method that can be used for credential verification
        without immediately generating a token.

        Args:
            username: Username to validate
            password: Password to validate

        Returns:
            User dictionary if credentials are valid, None otherwise
        """
        user = UsersService.find_by_username(username)

        if not user:
            return None

        # Verify password
        password_bytes = password.encode('utf-8')
        password_hash_bytes = user['password'].encode('utf-8')

        if not bcrypt.checkpw(password_bytes, password_hash_bytes):
            return None

        # Return user without password hash
        return {
            'id': user['id'],
            'username': user['username']
        }
