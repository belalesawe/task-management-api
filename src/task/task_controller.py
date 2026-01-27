"""
Task controller.

This module defines the Flask-RESTX namespace and route handlers for the Task API.
All endpoints are protected with JWT authentication via @jwt_required() decorator.
Routes provide Swagger documentation and handle HTTP request/response concerns,
delegating business logic to the TaskService layer.
"""

from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required
from marshmallow import ValidationError
from werkzeug.exceptions import BadRequest

from src.task.task_service import TaskService
from src.task.task_dto import (
    TaskCreateSchema,
    TaskUpdateSchema,
    TaskResponseSchema,
    TaskQuerySchema,
    TaskRouteParameters,
    TaskStatusEnum
)

# Create namespace for tasks
ns = Namespace('task', description='Task management operations')

# Define Flask-RESTX models for Swagger documentation
task_create_model = ns.model('TaskCreate', {
    'title': fields.String(required=True, description='Task title', min_length=3, max_length=256),
    'description': fields.String(required=True, description='Task description', min_length=5, max_length=512),
    'status': fields.String(required=False, description='Task status (TO_DO, IN_PROGRESS, DONE)', enum=['TO_DO', 'IN_PROGRESS', 'DONE']),
    'expirationDate': fields.DateTime(required=True, description='Task expiration date (ISO 8601 format)')
})

task_update_model = ns.model('TaskUpdate', {
    'title': fields.String(required=False, description='Task title', min_length=3, max_length=256),
    'description': fields.String(required=False, description='Task description', min_length=5, max_length=512),
    'status': fields.String(required=False, description='Task status (TO_DO, IN_PROGRESS, DONE)', enum=['TO_DO', 'IN_PROGRESS', 'DONE']),
    'expirationDate': fields.DateTime(required=False, description='Task expiration date (ISO 8601 format)')
})

task_response_model = ns.model('TaskResponse', {
    'id': fields.String(required=True, description='Task UUID'),
    'title': fields.String(required=True, description='Task title'),
    'description': fields.String(required=True, description='Task description'),
    'status': fields.String(required=True, description='Task status'),
    'expirationDate': fields.DateTime(required=True, description='Task expiration date')
})

# Initialize schemas
task_create_schema = TaskCreateSchema()
task_update_schema = TaskUpdateSchema()
task_response_schema = TaskResponseSchema()
task_query_schema = TaskQuerySchema()
task_route_parameters_schema = TaskRouteParameters()


@ns.route('/')
class TaskCollection(Resource):
    """
    Task collection endpoints.

    Handles POST requests to create new tasks and GET requests to list all tasks
    with optional filtering by title and status.
    """

    @jwt_required()
    @ns.expect(task_create_model, validate=False)  # We use Marshmallow for validation
    @ns.response(201, 'Task created successfully', task_response_model)
    @ns.response(400, 'Validation error')
    @ns.response(401, 'Unauthorized')
    def post(self):
        """
        Create a new task.

        Accepts title, description, optional status, and expirationDate. Validates input
        using Marshmallow schemas and delegates to TaskService. The service always sets
        status to TO_DO regardless of input, matching source behavior.

        Requires JWT authentication via Bearer token in Authorization header.
        """
        # Get request JSON
        data = request.get_json()

        if not data:
            raise BadRequest('Request body must be JSON')

        # Validate input using Marshmallow
        try:
            validated_data = task_create_schema.load(data)
        except ValidationError as err:
            # Return validation errors in a structured format
            raise BadRequest(description=str(err.messages))

        # Call service to create task
        task = TaskService.create(validated_data)

        # Serialize response
        response = task_response_schema.dump(task)

        return response, 201

    @jwt_required()
    @ns.response(200, 'Success', [task_response_model])
    @ns.response(400, 'Validation error')
    @ns.response(401, 'Unauthorized')
    @ns.param('title', 'Filter by title (LIKE-based search)', required=False, type='string')
    @ns.param('status', 'Filter by status (exact match)', required=False, type='string', enum=['TO_DO', 'IN_PROGRESS', 'DONE'])
    def get(self):
        """
        List all tasks with optional filtering.

        Supports optional query parameters:
        - title: LIKE-based case-sensitive search
        - status: Exact match filtering (TO_DO, IN_PROGRESS, or DONE)

        Requires JWT authentication via Bearer token in Authorization header.
        """
        # Get query parameters
        query_params = request.args.to_dict()

        # Validate query parameters using Marshmallow
        try:
            validated_filters = task_query_schema.load(query_params)
        except ValidationError as err:
            raise BadRequest(description=str(err.messages))

        # Call service to find all tasks with filters
        tasks = TaskService.find_all(validated_filters)

        # Serialize response (many=True for list)
        response = task_response_schema.dump(tasks, many=True)

        return response, 200


@ns.route('/<uuid:id>')
@ns.param('id', 'Task UUID')
class TaskItem(Resource):
    """
    Single task endpoints.

    Handles GET, PUT, and DELETE requests for individual tasks by UUID.
    """

    @jwt_required()
    @ns.response(200, 'Success', task_response_model)
    @ns.response(400, 'Invalid UUID format')
    @ns.response(401, 'Unauthorized')
    @ns.response(404, 'Task not found')
    def get(self, id):
        """
        Retrieve a single task by UUID.

        Returns the task with all fields if found, or 404 if not found.

        Requires JWT authentication via Bearer token in Authorization header.
        """
        # Validate UUID format
        try:
            validated_params = task_route_parameters_schema.load({'id': id})
        except ValidationError as err:
            raise BadRequest(description=str(err.messages))

        # Call service to find task by ID
        task = TaskService.find_by_id(str(validated_params['id']))

        # Serialize response
        response = task_response_schema.dump(task)

        return response, 200

    @jwt_required()
    @ns.expect(task_update_model, validate=False)  # We use Marshmallow for validation
    @ns.response(204, 'Task updated successfully')
    @ns.response(400, 'Validation error or task not found')
    @ns.response(401, 'Unauthorized')
    def put(self, id):
        """
        Update an existing task.

        Accepts optional fields: title, description, status, expirationDate.
        Only provided fields will be updated. Returns 204 No Content on success,
        or 400 if task doesn't exist.

        Requires JWT authentication via Bearer token in Authorization header.
        """
        # Get request JSON
        data = request.get_json()

        if not data:
            raise BadRequest('Request body must be JSON')

        # Validate UUID format
        try:
            validated_params = task_route_parameters_schema.load({'id': id})
        except ValidationError as err:
            raise BadRequest(description=str(err.messages))

        # Validate update data using Marshmallow
        try:
            validated_data = task_update_schema.load(data)
        except ValidationError as err:
            raise BadRequest(description=str(err.messages))

        # Call service to update task (returns None, raises BadRequest if not found)
        TaskService.update(str(validated_params['id']), validated_data)

        # Return 204 No Content (matching source behavior for PUT with no response body)
        return '', 204

    @jwt_required()
    @ns.response(204, 'Task deleted successfully')
    @ns.response(400, 'Invalid UUID format or task not found')
    @ns.response(401, 'Unauthorized')
    def delete(self, id):
        """
        Delete a task by UUID.

        Returns 204 No Content on success, or 400 if task doesn't exist.

        Requires JWT authentication via Bearer token in Authorization header.
        """
        # Validate UUID format
        try:
            validated_params = task_route_parameters_schema.load({'id': id})
        except ValidationError as err:
            raise BadRequest(description=str(err.messages))

        # Call service to delete task (returns None, raises BadRequest if not found)
        TaskService.delete(str(validated_params['id']))

        # Return 204 No Content (matching source behavior for DELETE with no response body)
        return '', 204
