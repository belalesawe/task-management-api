"""
Flask extension instances.

This module creates instances of Flask extensions that are initialized
in the application factory. This pattern allows extensions to be used
across modules while avoiding circular imports.
"""

from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_restx import Api
from flask_marshmallow import Marshmallow

# Database ORM
db = SQLAlchemy()

# Database migrations
migrate = Migrate()

# JWT authentication
jwt = JWTManager()

# REST API with Swagger documentation
api = Api(
    title='Task Management API',
    version='1.0',
    description='A Flask-based REST API for task management with JWT authentication',
    doc='/docs'  # Swagger UI endpoint
)

# Serialization and validation
ma = Marshmallow()
