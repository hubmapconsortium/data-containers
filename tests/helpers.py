import json

import re
from pathlib import Path
from unittest.mock import Mock

from utils.api_calls import ENTITY_API, UUID_API

ENTITY_RE = re.compile(f"({ENTITY_API}/entities/(.*))")

UUID_RE = re.compile(f"({UUID_API}/(.*)/files)")

def entity_test_data(idstr: str) -> dict:
    data_path = Path(__file__).parent / "data" / "entity_api" / f"{idstr}.json"
    with open(data_path) as fl:
        rslt = json.load(fl)
    return rslt


def uuid_test_data(idstr: str) -> dict:
    data_path = Path(__file__).parent / "data" / "files_api" / f"{idstr}_files.json"
    with open(data_path) as fl:
        rslt = json.load(fl)
    return rslt


def get_from_test_data(url: str, **kwargs) -> Mock:
    mock_response = Mock()
    if match := ENTITY_RE.match(url):
        blob = entity_test_data(match.group(2))
        mock_response.json.return_value = blob
        return mock_response
    elif match := UUID_RE.match(url):
        blob = uuid_test_data(match.group(2))
        mock_response.json.return_value = blob
        return mock_response
    else:
        raise RuntimeError(f"Unexpected get URL {url}")


