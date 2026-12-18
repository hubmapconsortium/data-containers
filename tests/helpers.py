import json

import re
from pathlib import Path
from unittest.mock import Mock

from utils.api_calls import ENTITY_API

ENTITY_RE = re.compile(f"({ENTITY_API}/entities/(.*))")


def entity_test_data(fname: str) -> dict:
    data_path = Path(__file__).parent / "data" / "entity_api" / f"{fname}.json"
    with open(data_path) as fl:
        rslt = json.load(fl)
    return rslt


def get_from_test_data(url: str, **kwargs) -> Mock:
    mock_response = Mock()
    match = ENTITY_RE.match(url)
    assert match
    blob = entity_test_data(match.group(2))
    mock_response.json.return_value = blob
    return mock_response


