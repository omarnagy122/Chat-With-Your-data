"""Request and response bodies for the API."""
import uuid
from datetime import datetime
from typing import Annotated, Generic, Optional, TypeVar

from pydantic import AfterValidator, BaseModel, EmailStr, Field


# An address checked by pydantic's EmailStr, then lowercased so lookups match the stored value.
Email = Annotated[EmailStr, AfterValidator(str.lower)]

# One item of a list, in the page envelope below.
Item = TypeVar("Item")


class Page(BaseModel, Generic[Item]):
    """One page of a list, plus what a client needs to ask for the next one.

    `total` is the number of rows the whole list holds, not the size of this page, so a client can
    show "20 of 63" and stop asking when `has_more` is false.
    """

    items: list[Item]
    total: int
    limit: int
    offset: int
    has_more: bool


class RegisterRequest(BaseModel):
    """A new account."""

    email: Email
    password: str = Field(min_length=8, max_length=128)


class EmailRequest(BaseModel):
    """An email address on its own."""

    email: Email


class LoginRequest(EmailRequest):
    """Credentials."""

    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    """The refresh token to exchange for a new access token."""

    refresh_token: str = Field(min_length=8)


class LogoutRequest(BaseModel):
    """The refresh token to revoke."""

    refresh_token: str = Field(min_length=8)


class ResetPasswordRequest(BaseModel):
    """The token from a reset link, and the password to set."""

    token: str = Field(min_length=8, max_length=512)
    password: str = Field(min_length=8, max_length=128)


class DetailResponse(BaseModel):
    """A one-line outcome."""

    detail: str


class ForgotPasswordResponse(BaseModel):
    """The answer to a reset request.

    It is the same for an address with an account and one without. `reset_url` is filled only when
    DEBUG is on and the sender is `console`, so the flow can be tested without a mailbox; a deployment
    never sets DEBUG.
    """

    detail: str
    reset_url: Optional[str] = None


class TokenResponse(BaseModel):
    """What a successful sign-in returns."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class DocumentOut(BaseModel):
    """One stored document."""

    id: uuid.UUID
    filename: str
    mime: str
    bytes: int
    sha256: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentPatch(BaseModel):
    """A new display name for a stored file. The extension has to stay the same."""

    filename: str = Field(min_length=1, max_length=255)


class ConversationRequest(BaseModel):
    """A new conversation."""

    title: Optional[str] = Field(default=None, max_length=200)


class ConversationPatch(BaseModel):
    """A new title, or null to put the conversation back to unnamed."""

    title: Optional[str] = Field(default=None, max_length=200)


class ConversationOut(BaseModel):
    """One conversation."""

    id: uuid.UUID
    title: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationSummary(ConversationOut):
    """A conversation in a list, with the three facts the History screen shows per row.

    They come from the same request as the list, so the screen does not fetch every conversation
    again just to count its turns.
    """

    message_count: int = 0
    last_message_at: Optional[datetime] = None
    last_source: Optional[str] = None


class MessageOut(BaseModel):
    """One stored turn."""

    id: uuid.UUID
    role: str
    content: str
    route: Optional[str]
    tokens_in: Optional[int]
    tokens_out: Optional[int]
    citations: Optional[list] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(BaseModel):
    """A conversation and its turns."""

    conversation: ConversationOut
    messages: list[MessageOut]


class AskRequest(BaseModel):
    """A question for the assistant."""

    content: str = Field(min_length=1, max_length=4000)


class AnswerOut(BaseModel):
    """The assistant's reply, with the route and tokens the graph reported."""

    answer: str
    route: Optional[str]
    tokens_in: int
    tokens_out: int
    citations: list[dict]
    message_id: Optional[uuid.UUID] = None
    created_at: Optional[datetime] = None
