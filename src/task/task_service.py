"""
Task service layer.

This module implements the business logic for task management, including
CRUD operations for tasks. The service provides methods for creating tasks
with default status, finding tasks by ID, listing all tasks with optional
filtering, updating tasks, and deleting tasks.

Design Decisions:
- Design Decision #3: Maintains exact source behavior - 404 for GET (find_by_id),
  400 for PUT/DELETE (update/delete) on non-existent resources.
- Design Decision #4: Always sets status to TO_DO in create() regardless of input,
  matching source code behavior (task.service.ts:20).
- Design Decision #5: Uses explicit mapping methods (map_entity_to_dto, map_dto_to_entity)
  to maintain similarity to source structure and provide clear transformation logic.
"""

from werkzeug.exceptions import NotFound, BadRequest
from src.extensions import db
from src.task.task_model import Task
from src.task.task_dto import TaskStatusEnum


class TaskService:
    """
    Service class for task-related business logic.

    Provides methods for creating, reading, updating, and deleting tasks.
    All database operations are committed within the service layer, and
    responses are returned as dictionaries for serialization by controllers.
    """

    @staticmethod
    def create(data: dict) -> dict:
        """
        Create a new task with TO_DO as default status.

        Per Design Decision #4, this method always sets status to TO_DO
        regardless of any status value provided in the input data, matching
        the source behavior at task.service.ts:20.

        Args:
            data: Dictionary containing task fields (title, description,
                  expirationDate, and optionally status which will be ignored)

        Returns:
            Dictionary with all task fields including generated id

        Raises:
            None - validation is handled at the controller layer
        """
        # Create new task with TO_DO status (always, per source behavior)
        new_task = Task(
            title=data['title'],
            description=data['description'],
            expiration_date=data['expirationDate'],
            status=TaskStatusEnum.TO_DO.value  # Always TO_DO, ignoring input
        )

        db.session.add(new_task)
        db.session.commit()

        return TaskService.map_entity_to_dto(new_task)

    @staticmethod
    def find_by_id(task_id: str) -> dict:
        """
        Find a task by its UUID.

        Per Design Decision #3, this method raises NotFound (404) when the
        task doesn't exist, matching source behavior at task.service.ts:31-35.

        Args:
            task_id: UUID string of the task to find

        Returns:
            Dictionary with all task fields

        Raises:
            NotFound: If task with given id doesn't exist (404 status)
        """
        task = Task.query.filter_by(id=task_id).first()

        if not task:
            raise NotFound(f"Task with id {task_id} not found")

        return TaskService.map_entity_to_dto(task)

    @staticmethod
    def find_all(filters: dict) -> list[dict]:
        """
        Find all tasks with optional filtering.

        Supports LIKE-based title filtering (case-sensitive) and exact status
        filtering. Empty or missing filter parameters are ignored.

        Design Decision #2: Uses SQLAlchemy's like() for case-sensitive LIKE
        queries, matching PostgreSQL LIKE behavior and source implementation
        at task.service.ts:44-48.

        Args:
            filters: Dictionary with optional 'title' and 'status' keys

        Returns:
            List of dictionaries, each containing all task fields
        """
        query = Task.query

        # Apply title filter with LIKE pattern (case-sensitive)
        title_filter = filters.get('title')
        if title_filter:
            query = query.filter(Task.title.like(f'%{title_filter}%'))

        # Apply status filter with exact match (per specification)
        # Note: While source uses Like for status (task.service.ts:48), the
        # specification explicitly requires exact match for status filtering.
        status_filter = filters.get('status')
        if status_filter:
            query = query.filter(Task.status == status_filter)

        tasks = query.all()

        return [TaskService.map_entity_to_dto(task) for task in tasks]

    @staticmethod
    def update(task_id: str, data: dict) -> None:
        """
        Update an existing task.

        Per Design Decision #3, this method raises BadRequest (400) when the
        task doesn't exist, matching source behavior at task.service.ts:63-66.

        Note: This method returns None (void) to match the source implementation
        (task.service.ts:59), where the update method has no return value.

        Args:
            task_id: UUID string of the task to update
            data: Dictionary containing fields to update (title, description,
                  status, expirationDate - all optional)

        Returns:
            None

        Raises:
            BadRequest: If task with given id doesn't exist (400 status)
        """
        task = Task.query.filter_by(id=task_id).first()

        if not task:
            raise BadRequest(f"Task with id '{task_id}' not found")

        # Update fields present in data
        update_data = TaskService.map_dto_to_entity(data)
        for key, value in update_data.items():
            setattr(task, key, value)

        db.session.commit()

    @staticmethod
    def delete(task_id: str) -> None:
        """
        Delete a task by its UUID.

        Per Design Decision #3, this method raises BadRequest (400) when the
        task doesn't exist, matching source behavior at task.service.ts:76-81.

        Args:
            task_id: UUID string of the task to delete

        Returns:
            None

        Raises:
            BadRequest: If task with given id doesn't exist (400 status)
        """
        task = Task.query.filter_by(id=task_id).first()

        if not task:
            raise BadRequest(f"Task with id '{task_id}' not found")

        db.session.delete(task)
        db.session.commit()

    @staticmethod
    def map_entity_to_dto(task: Task) -> dict:
        """
        Convert SQLAlchemy Task entity to DTO dictionary.

        Handles field name conversion from snake_case (expiration_date)
        to camelCase (expirationDate) for API responses, matching source
        mapping logic at task.service.ts:84-91.

        Note: Returns raw Python objects (UUID, datetime) without conversion
        to strings. The Marshmallow schemas at the controller layer handle
        serialization to JSON-compatible types (UUID to string, datetime to
        ISO format string).

        Args:
            task: SQLAlchemy Task model instance

        Returns:
            Dictionary with camelCase field names and raw Python types
        """
        return {
            'id': task.id,
            'title': task.title,
            'description': task.description,
            'expirationDate': task.expiration_date,
            'status': task.status
        }

    @staticmethod
    def map_dto_to_entity(data: dict) -> dict:
        """
        Convert DTO dictionary to entity field mapping.

        Handles field name conversion from camelCase (expirationDate)
        to snake_case (expiration_date) for database operations, matching
        source mapping logic at task.service.ts:94-100.

        Only includes fields that are present in the input data to support
        partial updates.

        Args:
            data: Dictionary with camelCase field names from API request

        Returns:
            Dictionary with snake_case field names suitable for SQLAlchemy
        """
        entity_data = {}

        if 'title' in data:
            entity_data['title'] = data['title']
        if 'description' in data:
            entity_data['description'] = data['description']
        if 'expirationDate' in data:
            entity_data['expiration_date'] = data['expirationDate']
        if 'status' in data:
            entity_data['status'] = data['status']

        return entity_data
