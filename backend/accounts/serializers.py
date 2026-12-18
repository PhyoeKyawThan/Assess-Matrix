from typing import Any

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from .models import User


def split_account_name(value: str) -> tuple[str, str]:
    normalized = " ".join(value.split())
    if len(normalized) <= 150:
        return normalized, ""
    boundaries = [
        index
        for index, char in enumerate(normalized)
        if char == " " and index <= 150 and len(normalized) - index - 1 <= 150
    ]
    if not boundaries:
        raise serializers.ValidationError(
            "Full name must fit within the account's first and last name fields."
        )
    boundary = boundaries[-1]
    return normalized[:boundary], normalized[boundary + 1 :]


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


class AdminUserSerializer(UserSerializer):
    name = serializers.CharField(source="get_full_name", read_only=True)
    has_usable_password = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = [*UserSerializer.Meta.fields, "name", "is_active", "has_usable_password"]
        read_only_fields = ["id", "is_active"]

    def get_has_usable_password(self, user: User) -> bool:
        return user.has_usable_password()


class UserDirectoryFilters(serializers.Serializer[dict[str, Any]]):
    search = serializers.CharField(required=False, allow_blank=True, max_length=301)
    role = serializers.ChoiceField(required=False, choices=User.Role.choices)
    is_active = serializers.BooleanField(required=False)


def validate_account_password(password: str, user: User) -> None:
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({"password": error.messages}) from error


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


class UserCreateSerializer(StrictObject, AdminUserSerializer):
    full_name = serializers.CharField(
        required=False, allow_blank=True, max_length=301, write_only=True
    )
    password = serializers.CharField(
        required=False, write_only=True, trim_whitespace=False, max_length=128
    )

    class Meta(AdminUserSerializer.Meta):
        fields = [*AdminUserSerializer.Meta.fields, "full_name", "password"]

    def to_internal_value(self, data):  # type: ignore[no-untyped-def]
        self.reject_unknown_fields(data, {"username", "email", "role", "full_name", "password"})
        return super().to_internal_value(data)

    def create(self, validated_data):  # type: ignore[no-untyped-def]
        password = validated_data.pop("password", None)
        full_name = validated_data.pop("full_name", "")
        user = User(**validated_data)
        user.first_name, user.last_name = split_account_name(full_name)
        if password is not None:
            validate_account_password(password, user)
        user.set_password(password)
        user.save()
        return user


class UserPatchSerializer(StrictObject, serializers.ModelSerializer[User]):
    full_name = serializers.CharField(
        required=False, allow_blank=True, max_length=301, write_only=True
    )
    password = serializers.CharField(
        required=False, write_only=True, trim_whitespace=False, max_length=128
    )

    class Meta:
        model = User
        fields = ["full_name", "email", "role", "is_active", "password"]
        extra_kwargs = {field: {"required": False} for field in fields}

    def to_internal_value(self, data):  # type: ignore[no-untyped-def]
        self.reject_unknown_fields(data, {"full_name", "email", "role", "is_active", "password"})
        if not data:
            raise serializers.ValidationError("Provide at least one field to update.")
        return super().to_internal_value(data)

    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        password = validated_data.pop("password", None)
        full_name = validated_data.pop("full_name", None)
        if full_name is not None:
            instance.first_name, instance.last_name = split_account_name(full_name)
            validated_data.update(first_name=instance.first_name, last_name=instance.last_name)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password is not None:
            validate_account_password(password, instance)
        if validated_data:
            instance.save(update_fields=validated_data.keys())
        if password is not None:
            instance.set_password(password)
            instance.token_version += 1
            instance.save(update_fields=["password", "token_version"])
        return instance
