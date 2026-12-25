import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    User.__table__.create(engine)
    with Session(engine) as database:
        yield database
    engine.dispose()


def test_user_persists_generated_fields_and_nullable_password_hash(session):
    user = User(email="legacy@example.com", full_name="Legacy User")
    session.add(user)
    session.commit()
    session.expire_all()

    persisted = session.get(User, user.id)

    assert persisted is not None
    assert isinstance(persisted.id, uuid.UUID)
    assert persisted.created_at is not None
    assert persisted.password_hash is None


def test_user_email_must_be_unique(session):
    session.add(User(email="duplicate@example.com", full_name="First User"))
    session.commit()

    session.add(User(email="duplicate@example.com", full_name="Second User"))

    with pytest.raises(IntegrityError):
        session.commit()
