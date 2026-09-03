"""Pydantic request and response schemas for authentication endpoints."""


from dbgpt._private.pydantic import BaseModel


class LoginRequest(BaseModel):
    email: str
    password: str


class InitialPasswordChangeRequest(BaseModel):
    new_password: str


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


class InviteUserRequest(BaseModel):
    email: str
    display_name: str
    role: str = "user"


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    status: str
    password_change_required: bool = False


class LoginResponse(BaseModel):
    user: UserResponse
    password_change_required: bool


class TemporaryPasswordResponse(UserResponse):
    temporary_password: str


class ErrorResponse(BaseModel):
    code: str
    message: str
