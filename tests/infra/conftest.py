"""7장 인프라 테스트 fixture. 준비와 도우미는 infra_support.py 에 있다(conftest 이름은 폴더마다 있어 import 하지 않는다)."""

import pytest
from infra_support import Infra


@pytest.fixture
def infra() -> Infra:
    return Infra()
