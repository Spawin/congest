from rest_framework import serializers

from leaves.services.queries import managed_department_ids

from ..models import User


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, style={"input_type": "password"}, trim_whitespace=False)


class CurrentUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()
    is_hr = serializers.BooleanField(read_only=True)
    is_department_head = serializers.BooleanField(read_only=True)
    managed_department_ids = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "full_name",
            "department",
            "is_hr",
            "is_department_head",
            "managed_department_ids",
        ]

    def get_full_name(self, user) -> str:
        return user.get_full_name() or user.username

    def get_department(self, user) -> dict | None:
        return {"id": user.department_id, "name": user.department.name} if user.department_id else None

    def get_managed_department_ids(self, user) -> list[int]:
        return sorted(managed_department_ids(user))
