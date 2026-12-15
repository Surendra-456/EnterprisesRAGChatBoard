from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Principal(BaseModel):
    subject: str
    tenant_id: str
    roles: set[str]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=256)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str
    roles: list[str]


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=120, pattern=r"^[a-zA-Z0-9._@-]+$")
    password: str = Field(min_length=12, max_length=256)
    roles: set[str] = Field(min_length=1, max_length=10)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    conversation_id: str | None = None


class Dataset(BaseModel):
    label: str = Field(max_length=100)
    data: list[float | int | str]


class ChartSpec(BaseModel):
    type: Literal["bar", "line", "pie", "table"]
    title: str = Field(max_length=160)
    labels: list[str] = Field(max_length=100)
    datasets: list[Dataset] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def validate_dataset_shape(self):
        if any(len(dataset.data) != len(self.labels) for dataset in self.datasets):
            raise ValueError("Each dataset must contain one value per label")
        if self.type != "table" and any(
            not isinstance(value, (int, float)) or isinstance(value, bool)
            for dataset in self.datasets
            for value in dataset.data
        ):
            raise ValueError("Chart datasets must contain numeric values")
        return self


class ConversationSummary(BaseModel):
    id: str
    title: str
    updated_at: str


class MessageResponse(BaseModel):
    role: str
    content: str
    created_at: str


class ConversationResponse(BaseModel):
    id: str
    title: str
    messages: list[MessageResponse]
