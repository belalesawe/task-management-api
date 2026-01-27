"""
Marshmallow schemas for Auth module.

This module defines schemas for authentication input validation and output serialization.
Following Design Decision #3, we use separate schemas for different purposes:
- LoginSchema: Input validation for POST /auth/login
- TokenResponseSchema: Output serialization for JWT token response
"""

from marshmallow import Schema, fields, validate


class LoginSchema(Schema):
    """
    Schema for validating login requests.

    Validates username and password fields. Both fields are required and non-empty.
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


class TokenResponseSchema(Schema):
    """
    Schema for serializing token responses.

    Returns JWT token and expiration time matching the source implementation
    response format: { "token": string, "expiresIn": number }
    """
    token = fields.Str(required=True, dump_only=True)
    expiresIn = fields.Int(required=True, dump_only=True)
