from unittest.mock import Mock, patch, ANY

import json
import re
from pathlib import Path
from pprint import pprint

from utils.extractors import WrappedEntity
from utils.api_calls import fetch_entity_info, ENTITY_API

ENTITY_RE = re.compile(f"({ENTITY_API}/entities/(.*))")

ANCESTOR_SUMMARY = [
    {'entity_type': 'Dataset', 'hubmap_id': 'HBM465.BPDW.356'},
    {'entity_type': 'Dataset', 'hubmap_id': 'HBM492.RGPP.466'},
    {'entity_type': 'Sample', 'hubmap_id': 'HBM667.CMGW.649'},
    {'entity_type': 'Sample', 'hubmap_id': 'HBM355.ZTQW.682'},
    {'entity_type': 'Sample', 'hubmap_id': 'HBM639.BGZT.424'},
    {'entity_type': 'Donor', 'hubmap_id': 'HBM476.GSMT.896'}
]

PIPELINE_STEPS = [
    {'commit': '9d31cf3', 'cwl': '', 'name': 'ingest-pipeline',
     'repo': 'https://github.com/hubmapconsortium/ingest-pipeline'},
    {'commit': '12d5861', 'cwl': '', 'name': 'ingest-validation-tools',
     'repo': 'https://github.com/hubmapconsortium/ingest-validation-tools'},
    {'commit': '14985c9', 'cwl': 'pipeline.cwl', 'name': 'multiome-rna-atac-pipeline',
     'repo': 'https://github.com/hubmapconsortium/multiome-rna-atac-pipeline'},
    {'commit': 'd1cc262', 'cwl': 'pipeline.cwl', 'name': 'azimuth-annotate',
     'repo': 'https://github.com/hubmapconsortium/azimuth-annotate'},
    {'commit': 'f6547ce', 'cwl': 'mudata-to-ui.cwl', 'name': 'portal-containers',
     'repo': 'https://github.com/hubmapconsortium/portal-containers'}
]

KEYWORDS = [
    '10X Multiome [Salmon + ArchR + Muon]',
    '10X Multiome',
    'Heart',
    'UBERON:0000948',
    'Homo sapiens',
    'NCBITaxon:9606',
    'HuBMAP'
]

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


@patch("utils.api_calls.requests.get", side_effect=get_from_test_data)
def test_wrapped_entity(mock_get):
    # mock_response = Mock()
    # mock_response.json.return_value = entity_test_data("HBM465.BPDW.356")
    # mock_get.return_value = mock_response

    ds_json = fetch_entity_info("HBM465.BPDW.356")
    mock_get.assert_called_once_with(
        ENTITY_API + "/entities/HBM465.BPDW.356",
        headers=ANY
    )
    wrapped_entity = WrappedEntity(ds_json)
    assert wrapped_entity.is_processed
    assert list(wrapped_entity.keywords()) == KEYWORDS
    assert list(wrapped_entity.pipeline_steps()) == PIPELINE_STEPS
    la = [{
        "hubmap_id": elt["hubmap_id"],
        "entity_type": elt["entity_type"]
        }
        for elt in wrapped_entity.list_ancestors()
    ]
    assert list(la) == ANCESTOR_SUMMARY

