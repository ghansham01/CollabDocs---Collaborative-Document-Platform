from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Workspace, WorkspaceMember
from .permissions import IsWorkspaceAdmin, IsWorkspaceMember
from .serializers import (
    AddWorkspaceMemberSerializer,
    WorkspaceMemberSerializer,
    WorkspaceSerializer,
)


class WorkspaceFilter(filters.FilterSet):
    name = filters.CharFilter(field_name="name", lookup_expr="icontains")
    is_active = filters.BooleanFilter(field_name="is_active")
    created_after = filters.IsoDateTimeFilter(
        field_name="created_at",
        lookup_expr="gte",
    )
    created_before = filters.IsoDateTimeFilter(
        field_name="created_at",
        lookup_expr="lte",
    )

    class Meta:
        model = Workspace
        fields = ("name", "is_active", "created_after", "created_before")


class WorkspaceViewSet(viewsets.ModelViewSet):
    serializer_class = WorkspaceSerializer
    filterset_class = WorkspaceFilter

    def get_queryset(self):
        queryset = Workspace.objects.select_related("owner").annotate(
            member_count=Count("members", distinct=True)
        )
        if self.action == "list":
            return queryset.filter(
                Q(owner=self.request.user)
                | Q(members__user=self.request.user)
            ).distinct()
        return queryset

    def get_permissions(self):
        if self.action in (
            "update",
            "partial_update",
            "destroy",
            "add_member",
            "remove_member",
        ):
            permission_classes = (IsAuthenticated, IsWorkspaceAdmin)
        elif self.action in ("list", "create"):
            permission_classes = (IsAuthenticated,)
        else:
            permission_classes = (IsAuthenticated, IsWorkspaceMember)
        return [permission() for permission in permission_classes]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                workspace = serializer.save(owner=request.user)
                WorkspaceMember.objects.create(
                    workspace=workspace,
                    user=request.user,
                    role=WorkspaceMember.Role.ADMIN,
                )
        except IntegrityError:
            return Response(
                {"detail": "Workspace could not be created."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(
            self.get_serializer(workspace).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="members")
    def add_member(self, request, pk=None):
        workspace = self.get_object()
        serializer = AddWorkspaceMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user_id"]
        try:
            with transaction.atomic():
                member = WorkspaceMember.objects.create(
                    workspace=workspace,
                    user=user,
                    role=serializer.validated_data["role"],
                )
        except IntegrityError:
            return Response(
                {"detail": "This user is already a workspace member."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(
            WorkspaceMemberSerializer(member).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"], url_path="members/list")
    def list_members(self, request, pk=None):
        workspace = self.get_object()
        members = WorkspaceMember.objects.filter(
            workspace=workspace
        ).select_related("user", "workspace")
        return Response(WorkspaceMemberSerializer(members, many=True).data)

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"members/(?P<user_id>[0-9a-fA-F-]{36})",
    )
    def remove_member(self, request, pk=None, user_id=None):
        workspace = self.get_object()
        try:
            member_user_id = UUID(user_id)
        except (TypeError, ValueError):
            raise NotFound("Workspace member not found.")

        if member_user_id == workspace.owner_id:
            return Response(
                {"detail": "The workspace owner cannot be removed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        member = WorkspaceMember.objects.filter(
            workspace=workspace,
            user_id=member_user_id,
        ).first()
        if member is None:
            raise NotFound("Workspace member not found.")
        member.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
