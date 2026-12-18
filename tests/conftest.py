import pytest

from utils.api_calls import fetch_entity_info, fetch_uuid_files_info

@pytest.fixture(autouse=True)
def clear_caches():
    fetch_entity_info.cache_clear()
    fetch_uuid_files_info.cache_clear()
    yield
    fetch_entity_info.cache_clear()
    fetch_uuid_files_info.cache_clear()
