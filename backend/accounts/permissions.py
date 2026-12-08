from rest_framework.permissions import BasePermission

from .models import User


class IsStudent(BasePermission):
    message = "Student access is required."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.is_active
            and request.user.role == User.Role.STUDENT
        )


class IsRecordsPersonnelOrAdmin(BasePermission):
    message = "Records personnel or administrator access is required."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in {
            User.Role.RECORDS,
            User.Role.ADMIN,
        } and request.user.is_active


class IsAdministrator(BasePermission):
    message = "Administrator access is required."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.is_active
            and request.user.role == User.Role.ADMIN
        )
