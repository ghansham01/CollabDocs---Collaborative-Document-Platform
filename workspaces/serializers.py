from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Workspace, WorkspaceMember

User = get_user_model()


class WorkspaceSerializer(serializers.ModelSerializer):
      owner_name = serializers.CharField(source="owner.username", read_only=True)
      member_count = serializers.SerializerMethodField()

      class Meta:
            model = Workspace
            fields = (
                  "id",
                  "name",
                  "description",
                  "owner",
                  "owner_name",
                  "is_active",
                  "member_count",
                  "created_at",
                  "updated_at",
            )
            read_only_fields = (
                  "id",
                  "owner",
                  "owner_name",
                  "member_count",
                  "created_at",
                  "updated_at",
            )

      def get_member_count(self, obj):
            member_count = getattr(obj, "member_count", None)
            if member_count is None:
                  return obj.members.count()
            return member_count

      def validate_name(self, value):
            value = value.strip()
            if len(value) < 3:
                  raise serializers.ValidationError(
                  "Workspace name must contain at least 3 characters."
                  )
            return value


class WorkspaceMemberSerializer(serializers.ModelSerializer):
      username = serializers.CharField(source="user.username", read_only=True)
      email = serializers.EmailField(source="user.email", read_only=True)

      class Meta:
            model = WorkspaceMember
            fields = (
                  "id",
                  "workspace",
                  "user",
                  "username",
                  "email",
                  "role",
                  "joined_at",
            )
            read_only_fields = fields


class AddWorkspaceMemberSerializer(serializers.Serializer):
      user_id = serializers.UUIDField()
      role = serializers.ChoiceField(
            choices=(
                  (WorkspaceMember.Role.EDITOR, "Editor"),
                  (WorkspaceMember.Role.VIEWER, "Viewer"),
            ),
            default=WorkspaceMember.Role.VIEWER,
      )

      def validate_user_id(self, value):
            try:
                  return User.objects.get(pk=value)
            except User.DoesNotExist:
                  raise serializers.ValidationError("User does not exist.")
