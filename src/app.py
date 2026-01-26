"""
Flask application factory.

This module implements the application factory pattern, which allows
creating multiple Flask application instances with different configurations.
This is essential for testing and supporting multiple environments.

Design Decision: Register all namespaces centrally in create_app() with explicit
imports for discoverability. While this requires modifying the factory when adding
modules, it provides clear visibility of all registered modules and routes.
"""

from typing import Type
from flask import Flask
from .config import Config
from .extensions import db, migrate, jwt, api, ma
from .errors import register_error_handlers

# Import models so Flask-Migrate can detect them
from .users.users_model import User  # noqa: F401
from .task.task_model import Task  # noqa: F401


def create_app(config_class: Type[Config] = Config) -> Flask:
    """
    Application factory function.

    Creates and configures a Flask application instance with all extensions
    and error handlers initialized.

    Args:
        config_class: Configuration class to use (defaults to base Config)

    Returns:
        Configured Flask application instance
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    ma.init_app(app)

    # Initialize Flask-RESTX API
    api.init_app(app)

    # Register namespaces (to be populated in future tasks)
    # Namespace registration pattern:
    # from .auth.auth_controller import ns as auth_ns
    # from .task.task_controller import ns as task_ns
    # from .users.users_controller import ns as users_ns
    #
    # api.add_namespace(auth_ns, path="/auth")
    # api.add_namespace(task_ns, path="/task")
    # api.add_namespace(users_ns, path="/users")

    # Register error handlers
    register_error_handlers(app)

    return app


# For development server convenience
if __name__ == "__main__":
    app = create_app()
    app.run(debug=True, port=3000)
