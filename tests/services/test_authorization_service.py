
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services import authorization_service


@pytest.fixture
def user():
    return SimpleNamespace(id=uuid4())


@pytest.mark.parametrize(
    "role, permission, expected",
    [
        ("admin", "documents:read", True),
        ("admin", "documents:upload", True),
        ("admin", "documents:edit", True),
        ("admin", "documents:delete", True),
        ("admin", "members:manage", True),

        ("editor", "documents:read", True),
        ("editor", "documents:upload", True),
        ("editor", "documents:edit", True),
        ("editor", "documents:delete", False),
        ("editor", "members:manage", False),

        ("viewer", "documents:read", True),
        ("viewer", "documents:search", True),
        ("viewer", "documents:upload", False),
        ("viewer", "documents:edit", False),
        ("viewer", "documents:delete", False),
    ],
)

#Whether each role has the correct permissions.
def test_role_permissions(
    monkeypatch,
    user,
    role,
    permission,
    expected,
):
    org_id = uuid4()

    membership = SimpleNamespace(role=role)

    monkeypatch.setattr(
        authorization_service,
        "get_membership",
        lambda **kwargs: membership,
    )

    if expected:
        result = authorization_service.authorize_organization_action(
            db=None,
            org_id=org_id,
            current_user=user,
            permission=permission,
        )

        assert result.role == role

    else:
        with pytest.raises(
            authorization_service.OrganizationPermissionDenied
        ):
            authorization_service.authorize_organization_action(
                db=None,
                org_id=org_id,
                current_user=user,
                permission=permission,
            )


def test_non_member_cannot_access_organization(
    monkeypatch,
    user,
):
    monkeypatch.setattr(
        authorization_service,
        "get_membership",
        lambda **kwargs: None,
    )

    with pytest.raises(
        authorization_service.OrganizationAccessDenied
    ):
        authorization_service.authorize_organization_action(
            db=None,
            org_id=uuid4(),
            current_user=user,
            permission="documents:read",
        )


def test_unknown_permission_is_rejected(
    monkeypatch,
    user,
):
    membership = SimpleNamespace(role="admin")

    monkeypatch.setattr(
        authorization_service,
        "get_membership",
        lambda **kwargs: membership,
    )

    with pytest.raises(ValueError):
        authorization_service.authorize_organization_action(
            db=None,
            org_id=uuid4(),
            current_user=user,
            permission="documents:unknown",
        )
