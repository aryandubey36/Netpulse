import pytest

from app.sagas.models import Base, create_session_factory


@pytest.fixture
def session_factory():
    factory = create_session_factory()
    yield factory
    Base.metadata.drop_all(factory.kw["bind"])