"""
Users controller.

This module defines the Flask-RESTX namespace and route handlers for the Users API.
Routes are registered with the namespace and provide Swagger documentation.
"""

from flask import request
from flask_restx import Namespace, Resource, fields
from marshmallow import ValidationError
from werkzeug.exceptions import BadRequest

from src.users.users_service import UsersService
from src.users.users_dto import UserCreateSchema, UserResponseSchema

# Create namespace for users
ns = Namespace('users', description='User management operations')

# Define Flask-RESTX models for Swagger documentation
user_create_model = ns.model('UserCreate', {
    'username': fields.String(required=True, description='Username for the new user', min_length=1, max_length=256),
    'password': fields.String(required=True, description='Password for the new user', min_length=1, max_length=256)
})

user_response_model = ns.model('UserResponse', {
    'id': fields.String(required=True, description='User UUID', attribute='id'),
    'username': fields.String(required=True, description='Username')
})

# Initialize schemas
user_create_schema = UserCreateSchema()
user_response_schema = UserResponseSchema()


@ns.route('/')
class UserCreate(Resource):
    """
    User creation endpoint.

    Handles POST requests to create new users with username and password.
    """

    @ns.expect(user_create_model, validate=False)  # We use Marshmallow for validation
    @ns.response(201, 'User created successfully', user_response_model)
    @ns.response(400, 'Validation error')
    @ns.response(409, 'User already exists')
    def post(self):
        """
        Create a new user.

        Accepts username and password, validates input, hashes password with bcrypt,
        and stores the user in the database. Returns the created user's id and username.
        """
        # Get request JSON
        data = request.get_json()

        if not data:
            raise BadRequest('Request body must be JSON')

        # Validate input using Marshmallow
        try:
            validated_data = user_create_schema.load(data)
        except ValidationError as err:
            # Return validation errors in a structured format
            raise BadRequest(description=str(err.messages))

        # Call service to create user
        user = UsersService.create_user(validated_data)

        # Serialize response
        response = user_response_schema.dump(user)

        return response, 201
