"""
Centralized error handling.

This module provides consistent JSON error responses across all API endpoints.
Error handlers are registered in the application factory and handle both
standard HTTP exceptions and Marshmallow validation errors.

Design Decision: Use Werkzeug HTTP exceptions in services with centralized
Flask error handlers. This approach provides clean separation between business
logic and HTTP concerns while ensuring consistent error response formatting.
"""

from flask import Flask, jsonify
from werkzeug.exceptions import (
    BadRequest,
    NotFound,
    Unauthorized,
    Conflict,
    HTTPException
)
from marshmallow import ValidationError


def register_error_handlers(app: Flask) -> None:
    """
    Register error handlers for the Flask application.

    Args:
        app: Flask application instance
    """

    @app.errorhandler(BadRequest)
    def handle_bad_request(e: BadRequest):
        """Handle 400 Bad Request errors."""
        return jsonify({"message": str(e.description) or "Bad Request"}), 400

    @app.errorhandler(NotFound)
    def handle_not_found(e: NotFound):
        """Handle 404 Not Found errors."""
        return jsonify({"message": str(e.description) or "Not Found"}), 404

    @app.errorhandler(Unauthorized)
    def handle_unauthorized(e: Unauthorized):
        """Handle 401 Unauthorized errors."""
        return jsonify({"message": str(e.description) or "Unauthorized"}), 401

    @app.errorhandler(Conflict)
    def handle_conflict(e: Conflict):
        """Handle 409 Conflict errors."""
        return jsonify({"message": str(e.description) or "Conflict"}), 409

    @app.errorhandler(ValidationError)
    def handle_validation_error(e: ValidationError):
        """
        Handle Marshmallow validation errors.

        Returns a structured response with validation error details.
        """
        return jsonify({
            "message": "Validation failed",
            "errors": e.messages
        }), 400

    @app.errorhandler(HTTPException)
    def handle_http_exception(e: HTTPException):
        """
        Handle generic HTTP exceptions.

        This is a catch-all for any HTTP exceptions not handled by specific handlers.
        """
        return jsonify({"message": str(e.description) or e.name}), e.code

    @app.errorhandler(Exception)
    def handle_generic_exception(e: Exception):
        """
        Handle unexpected exceptions.

        In production, this prevents internal error details from leaking.
        """
        app.logger.error(f"Unhandled exception: {str(e)}", exc_info=True)

        # In development, return the actual error for debugging
        if app.config.get("DEBUG"):
            return jsonify({
                "message": "Internal Server Error",
                "error": str(e)
            }), 500

        return jsonify({"message": "Internal Server Error"}), 500
