"""
Marshmallow schemas for Users module.

This module defines schemas for user input validation and output serialization.
Following Design Decision #3, we use separate schemas for different purposes:
- UserCreateSchema: Input validation for POST /users
- UserResponseSchema: Output serialization excluding password_hash
"""

from marshmallow import Schema, fields, validate


class UserCreateSchema(Schema):
    """
    Schema for validating user creation requests.

    Validates username and password fields. While the source UserDto doesn't
    have explicit validation decorators, we add reasonable constraints for
    username (non-empty, max length) and password (non-empty, reasonable length).
    """
    username = fields.Str(
        required=True,
        validate=validate.Length(min=1, max=256),
        error_messages={
            'required': 'Username is required',
            'invalid': 'Username must be a string'
        }
    )
    password = fields.Str(
        required=True,
        validate=validate.Length(min=1, max=256),
        error_messages={
            'required': 'Password is required',
            'invalid': 'Password must be a string'
        }
    )


class UserResponseSchema(Schema):
    """
    Schema for serializing user responses.

    Returns only id and username, explicitly excluding password_hash field
    for security purposes.
    """
    id = fields.UUID(required=True, dump_only=True)
    username = fields.Str(required=True)
