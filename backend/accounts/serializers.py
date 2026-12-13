from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from .models import User


class StrictObject:
    def reject_unknown_fields(self, data: object, fields: set[str]) -> None:
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected a JSON object.")
        if unknown := set(data) - fields:
            raise serializers.ValidationError({key: ["Unknown field."] for key in sorted(unknown)})


class UserSerializer(serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ["id", "username", "role", "email"]


class LoginSerializer(StrictObject, serializers.Serializer[dict[str, object]]):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=4096)

    def to_internal_value(self, data):  # type: ignore[no-untyped-def]
        self.reject_unknown_fields(data, {"username", "password"})
        return super().to_internal_value(data)

    def validate(self, attrs):  # type: ignore[no-untyped-def]
        user = authenticate(request=self.context["request"], **attrs)
        if user is None or not user.is_active:
            raise AuthenticationFailed("Invalid username or password.")
        attrs["user"] = user
        return attrs


class UserCreateSerializer(StrictObject, serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ["id", "username", "email", "role"]
        read_only_fields = ["id"]

    def to_internal_value(self, data):  # type: ignore[no-untyped-def]
        self.reject_unknown_fields(data, {"username", "email", "role"})
        return super().to_internal_value(data)

    def create(self, validated_data):  # type: ignore[no-untyped-def]
        user = User(**validated_data)
        user.set_unusable_password()
        user.save()
        return user


class UserPatchSerializer(StrictObject, serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ["email", "role", "is_active"]
        extra_kwargs = {field: {"required": False} for field in fields}

    def to_internal_value(self, data):  # type: ignore[no-untyped-def]
        self.reject_unknown_fields(data, {"email", "role", "is_active"})
        if not data:
            raise serializers.ValidationError("Provide at least one field to update.")
        return super().to_internal_value(data)

    def update(self, instance: User, validated_data: dict[str, object]) -> User:
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save(update_fields=validated_data.keys())
        return instance
