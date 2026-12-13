from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


def tokens_for_user(user: User) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    refresh["token_version"] = user.token_version
    access = refresh.access_token
    access["token_version"] = user.token_version
    return {"access": str(access), "refresh": str(refresh)}
