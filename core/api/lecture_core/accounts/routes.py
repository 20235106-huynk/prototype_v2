from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from lecture_core.accounts import passwords, service
from lecture_core.accounts.attempts import network_of
from lecture_core.accounts.models import Role, User
from lecture_core.config import Settings
from lecture_core.db import Db
from lecture_core.errors import ApiError

router = APIRouter(tags=["accounts"])


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


Config = Annotated[Settings, Depends(get_settings)]


def _cookie_name(settings: Settings) -> str:
    # Tiền tố __Host- để tên miền con không đặt đè được cookie; trình duyệt đòi có Secure.
    return "__Host-session" if settings.secure_cookie else "session"


def _clear_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        _cookie_name(settings), httponly=True, secure=settings.secure_cookie, samesite="lax"
    )


def _session_token(request: Request, settings: Config) -> str | None:
    return request.cookies.get(_cookie_name(settings))


Token = Annotated[str | None, Depends(_session_token)]


async def current_user(db: Db, token: Token) -> User:
    user = await service.find_user(db, token) if token else None
    if user is None:
        raise ApiError(401, "login_required", "Bạn cần đăng nhập để tiếp tục.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


class LoginInput(BaseModel):
    # PostgreSQL không lưu được ký tự rỗng.
    email: str = Field(min_length=1, max_length=254, pattern=r"^[^\x00]+$")
    password: str = Field(min_length=1, max_length=passwords.MAX_LENGTH)


class PasswordInput(BaseModel):
    current: str = Field(min_length=1, max_length=passwords.MAX_LENGTH)
    new: str = Field(min_length=passwords.MIN_LENGTH, max_length=passwords.MAX_LENGTH)


class Me(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    name: str
    role: Role
    credit_balance: int


@router.post("/auth/login")
async def login(
    body: LoginInput, request: Request, response: Response, db: Db, settings: Config
) -> Me:
    network = network_of(request.client.host if request.client else None)
    user, token = await service.log_in(
        db, body.email, body.password, network, settings.session_days
    )
    response.set_cookie(
        _cookie_name(settings),
        token,
        max_age=settings.session_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="lax",
    )
    return Me.model_validate(user)


@router.post("/auth/logout", status_code=204)
async def logout(response: Response, db: Db, settings: Config, token: Token) -> None:
    if token:
        await service.log_out(db, token)
    _clear_cookie(response, settings)


@router.get("/me")
async def me(user: CurrentUser) -> Me:
    return Me.model_validate(user)


@router.put("/me/password", status_code=204)
async def change_password(
    body: PasswordInput,
    request: Request,
    response: Response,
    db: Db,
    settings: Config,
    user: CurrentUser,
) -> None:
    network = network_of(request.client.host if request.client else None)
    await service.change_password(db, user, body.current, body.new, network)
    _clear_cookie(response, settings)
