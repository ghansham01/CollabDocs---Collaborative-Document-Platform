from rest_framework.permissions import BasePermission

from .models import WorkspaceMember


class IsWorkspaceMember(BasePermission):
    message = "You must be a member of this workspace."

    def has_object_permission(self, request, view, obj):
        return WorkspaceMember.objects.filter(
            workspace=obj,
            user=request.user,
        ).exists()


class IsWorkspaceAdmin(IsWorkspaceMember):
    message = "Only workspace admins can perform this action."

    def has_object_permission(self, request, view, obj):
        return WorkspaceMember.objects.filter(
            workspace=obj,
            user=request.user,
            role=WorkspaceMember.Role.ADMIN,
        ).exists()
