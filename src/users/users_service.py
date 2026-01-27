"""
Users service layer.

This module implements the business logic for user management, including
user creation with bcrypt password hashing and user lookup by username.

Design Decision: Services inject db.session directly rather than using a
repository pattern, keeping the architecture straightforward while maintaining
separation of concerns between controllers and data access.
"""

import bcrypt
from werkzeug.exceptions import Conflict
from src.extensions import db
from src.users.users_model import User


class UsersService:
    """
    Service class for user-related business logic.

    Provides methods for creating users with password hashing and looking up
    users by username. The bcrypt salt rounds are configured via Config.BCRYPT_ROUNDS
    (default: 10).
    """

    @staticmethod
    def create_user(data: dict) -> dict:
        """
        Create a new user with hashed password.

        Args:
            data: Dictionary containing 'username' and 'password' fields

        Returns:
            Dictionary with 'id' and 'username' of the created user

        Raises:
            Conflict: If username already exists in the database
        """
        username = data['username']
        password = data['password']

        # Check for existing user
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            raise Conflict(f"User '{username}' already registered")

        # Hash password with bcrypt using configured rounds
        # bcrypt.hashpw expects bytes, so encode the password
        password_bytes = password.encode('utf-8')
        from flask import current_app
        salt = bcrypt.gensalt(rounds=current_app.config['BCRYPT_ROUNDS'])
        password_hash = bcrypt.hashpw(password_bytes, salt)

        # Create new user
        new_user = User(
            username=username,
            password_hash=password_hash.decode('utf-8')  # Store as string in DB
        )

        db.session.add(new_user)
        db.session.commit()

        # Return only id and username (exclude password_hash)
        return {
            'id': new_user.id,
            'username': new_user.username
        }

    @staticmethod
    def find_by_username(username: str) -> dict | None:
        """
        Find a user by username.

        This method returns the user with password_hash included, as required
        for authentication in Milestone 2. The returned dict structure matches
        the source implementation's return type.

        Args:
            username: Username to search for

        Returns:
            Dictionary with 'id', 'username', and 'password' (hash) if found,
            None if user doesn't exist
        """
        user = User.query.filter_by(username=username).first()

        if not user:
            return None

        return {
            'id': user.id,
            'username': user.username,
            'password': user.password_hash  # Return hash for authentication
        }
