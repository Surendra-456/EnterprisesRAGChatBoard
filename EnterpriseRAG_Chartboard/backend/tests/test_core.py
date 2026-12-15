import jwt
import pytest

from app.config import Settings
from app.models import User
from app.schemas import ChartSpec
from app.security import hash_password, issue_access_token, verify_password
from app.services.text_splitter import split_text


def test_split_text_returns_empty_for_whitespace():
    assert split_text(" \n\t ") == []


def test_split_text_rejects_invalid_chunk_configuration():
    with pytest.raises(ValueError):
        split_text("text", size=10, overlap=10)


def test_split_text_preserves_content_and_overlaps():
    text = "word " * 800
    chunks = split_text(text, size=300, overlap=40)

    assert len(chunks) > 1
    assert all(len(chunk) <= 300 for chunk in chunks)
    assert all(chunk.strip() for chunk in chunks)
    assert chunks[1].startswith(chunks[0][-40:])


def test_password_hash_is_salted_and_verifies_only_correct_password():
    first = hash_password("a-long-password")
    second = hash_password("a-long-password")

    assert first != second
    assert verify_password("a-long-password", first)
    assert not verify_password("wrong-password", first)


def test_issued_jwt_contains_user_tenant_and_role_claims():
    settings = Settings(jwt_secret="x" * 40)
    user = User(id="user-id", username="analyst", tenant_id="tenant-a", roles="chat.read,chat.write")

    claims = jwt.decode(
        issue_access_token(user, settings),
        settings.jwt_secret,
        algorithms=["HS256"],
    )

    assert claims["sub"] == "user-id"
    assert claims["tid"] == "tenant-a"
    assert claims["roles"] == ["chat.read", "chat.write"]


def test_chart_spec_rejects_misaligned_or_non_numeric_chart_values():
    with pytest.raises(ValueError):
        ChartSpec(
            type="bar",
            title="Quarterly totals",
            labels=["Q1", "Q2"],
            datasets=[{"label": "Revenue", "data": [12]}],
        )
    with pytest.raises(ValueError):
        ChartSpec(
            type="line",
            title="Quarterly totals",
            labels=["Q1"],
            datasets=[{"label": "Revenue", "data": ["twelve"]}],
        )
