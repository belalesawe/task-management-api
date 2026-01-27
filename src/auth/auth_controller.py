"""
Auth controller.

This module defines the Flask-RESTX namespace and route handlers for the Auth API.
Routes are registered with the namespace and provide Swagger documentation.
"""

from flask import request
from flask_restx import Namespace, Resource, fields
from marshmallow import ValidationError
from werkzeug.exceptions import BadRequest

from src.auth.auth_service import AuthService
from src.auth.auth_dto import LoginSchema, TokenResponseSchema

# Create namespace for auth
ns = Namespace('auth', description='Authentication operations')

# Define Flask-RESTX models for Swagger documentation
login_model = ns.model('Login', {
    'username': fields.String(required=True, description='Username', min_length=1, max_length=256),
    'password': fields.String(required=True, description='Password', min_length=1, max_length=256)
})

token_response_model = ns.model('TokenResponse', {
    'token': fields.String(required=True, description='JWT access token'),
    'expiresIn': fields.Integer(required=True, description='Token expiration time in seconds')
})

# Initialize schemas
login_schema = LoginSchema()
token_response_schema = TokenResponseSchema()


@ns.route('/login')
class Login(Resource):
    """
    Login endpoint.

    Handles POST requests to authenticate users and return JWT tokens.
    """

    @ns.expect(login_model, validate=False)  # We use Marshmallow for validation
    @ns.response(200, 'Login successful', token_response_model)
    @ns.response(400, 'Validation error')
    @ns.response(401, 'Invalid credentials')
    def post(self):
        """
        Authenticate user and return JWT token.

        Accepts username and password, validates credentials, and returns a JWT token
        with expiration time matching the configuration.
        """
        # Get request JSON
        data = request.get_json()

        if not data:
            raise BadRequest('Request body must be JSON')

        # Validate input using Marshmallow
        try:
            validated_data = login_schema.load(data)
        except ValidationError as err:
            # Return validation errors in a structured format
            raise BadRequest(description=str(err.messages))

        # Call service to authenticate and generate token
        token_data = AuthService.login(validated_data)

        # Serialize response
        response = token_response_schema.dump(token_data)

        return response, 200
