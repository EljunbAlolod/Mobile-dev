from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .models import StudentProfile, User


class LoginSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["username"] = user.username
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["role"] = self.user.role
        return data


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    role = serializers.ChoiceField(choices=User.Role.choices)


class TokenRefreshResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()


class ActiveUserTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        token = self.token_class(attrs["refresh"])
        lookup = {api_settings.USER_ID_FIELD: token.get(api_settings.USER_ID_CLAIM)}
        try:
            user = User.objects.only("is_active").get(**lookup)
            if not api_settings.USER_AUTHENTICATION_RULE(user):
                raise AuthenticationFailed("No active account found for the given token.")
            return super().validate(attrs)
        except User.DoesNotExist as exc:
            raise AuthenticationFailed("No active account found for the given token.") from exc


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate_refresh(self, value):
        try:
            token = RefreshToken(value)
        except TokenError as exc:
            raise serializers.ValidationError("Refresh token is invalid or expired.") from exc

        if str(token["user_id"]) != str(self.context["request"].user.pk):
            raise serializers.ValidationError("Refresh token does not belong to this user.")
        return token

    def save(self, **kwargs):
        self.validated_data["refresh"].blacklist()


class StudentProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentProfile
        fields = ("student_number", "program", "year_level", "contact_number")
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    student_profile = StudentProfileSerializer(read_only=True, allow_null=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "first_name",
            "last_name",
            "email",
            "role",
            "student_profile",
        )
        read_only_fields = fields
