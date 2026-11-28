import pytest
from parceljanitor.workflow import Session

@pytest.fixture(scope='session')
def session():
    return Session()
