from unittest.mock import Mock, patch, ANY

import json
import re
from pathlib import Path
from pprint import pprint

from utils.extractors import WrappedEntity
from utils.api_calls import fetch_entity_info, ENTITY_API
from utils.croissant_wrapper import build_embedded_provenance

from helpers import get_from_test_data

PROVENANCE = {'prov:wasDerivedFrom': {'@id': 'https://doi.org/10.35079/HBM492.RGPP.466',
                                      '@type': 'prov:Entity',
                                      'hubmap:datasetType': '10X Multiome',
                                      'prov:wasDerivedFrom': {'@id': 'https://portal.hubmapconsortium.org/browse/HBM355.ZTQW.682',
                                                              '@type': 'prov:Entity',
                                                              'hubmap:entityType': 'Sample',
                                                              'hubmap:sampleCategory': 'block',
                                                              'prov:wasDerivedFrom': {'@id': 'https://portal.hubmapconsortium.org/browse/HBM639.BGZT.424',
                                                                                      '@type': 'prov:Entity',
                                                                                      'hubmap:entityType': 'Sample',
                                                                                      'hubmap:sampleCategory': 'organ',
                                                                                      'prov:wasDerivedFrom': {'@id': 'https://portal.hubmapconsortium.org/browse/HBM667.CMGW.649',
                                                                                                              '@type': 'prov:Entity',
                                                                                                              'hubmap:entityType': 'Sample',
                                                                                                              'hubmap:sampleCategory': 'suspension',
                                                                                                              'prov:wasDerivedFrom': {'@id': 'https://portal.hubmapconsortium.org/browse/HBM476.GSMT.896',
                                                                                                                                      '@type': 'prov:Entity',
                                                                                                                                      'hubmap:entityType': 'Donor',
                                                                                                                                      'schema:name': 'HBM476.GSMT.896'},
                                                                                                              'schema:name': 'HBM667.CMGW.649'},
                                                                                      'schema:name': 'HBM639.BGZT.424'},
                                                              'schema:name': 'HBM355.ZTQW.682'},
                                      'prov:wasGeneratedBy': {'@type': 'prov:Activity',
                                                              'prov:used': [{'@id': 'https://dx.doi.org/10.17504/protocols.io.bx3wpqpe',
                                                                             '@type': ['prov:Entity',
                                                                                       'schema:CreativeWork'],
                                                                             'prov:role': 'protocol'}],
                                                              'prov:wasAssociatedWith': [{'@type': 'prov:Organization',
                                                                                          'schema:name': 'TMC '
                                                                                          '- '
                                                                                          "Children's "
                                                                                          'Hospital '
                                                                                          'of '
                                                                                          'Philadelphia'}],
                                                              'schema:name': '10X Multiome '
                                                              'acquisition'},
                                      'schema:name': 'HBM492.RGPP.466'},
              'prov:wasGeneratedBy': {'@type': 'prov:Activity',
                                      'prov:wasAssociatedWith': [{'@type': ['prov:SoftwareAgent',
                                                                            'schema:SoftwareApplication'],
                                                                  'hubmap:commit': '9d31cf3',
                                                                  'schema:codeRepository': 'https://github.com/hubmapconsortium/ingest-pipeline',
                                                                  'schema:name': 'ingest-pipeline'},
                                                                 {'@type': ['prov:SoftwareAgent',
                                                                            'schema:SoftwareApplication'],
                                                                  'hubmap:commit': '12d5861',
                                                                  'schema:codeRepository': 'https://github.com/hubmapconsortium/ingest-validation-tools',
                                                                  'schema:name': 'ingest-validation-tools'},
                                                                 {'@type': ['prov:SoftwareAgent',
                                                                            'schema:SoftwareApplication'],
                                                                  'hubmap:commit': '14985c9',
                                                                  'schema:codeRepository': 'https://github.com/hubmapconsortium/multiome-rna-atac-pipeline',
                                                                  'schema:name': 'multiome-rna-atac-pipeline '
                                                                  '[pipeline.cwl]'},
                                                                 {'@type': ['prov:SoftwareAgent',
                                                                            'schema:SoftwareApplication'],
                                                                  'hubmap:commit': 'd1cc262',
                                                                  'schema:codeRepository': 'https://github.com/hubmapconsortium/azimuth-annotate',
                                                                  'schema:name': 'azimuth-annotate '
                                                                  '[pipeline.cwl]'},
                                                                 {'@type': ['prov:SoftwareAgent',
                                                                            'schema:SoftwareApplication'],
                                                                  'hubmap:commit': 'f6547ce',
                                                                  'schema:codeRepository': 'https://github.com/hubmapconsortium/portal-containers',
                                                                  'schema:name': 'portal-containers '
                                                                  '[mudata-to-ui.cwl]'}],
                                      'schema:name': 'HuBMAP uniform processing pipeline'}}

@patch("utils.api_calls.requests.get", side_effect=get_from_test_data)


def test_build_prov(mock_get):
    hubmap_id = "HBM465.BPDW.356"
    ds_json = fetch_entity_info(hubmap_id)
    mock_get.assert_called_once_with(
        ENTITY_API + f"/entities/{hubmap_id}",
        headers=ANY
    )
    wrapped_entity = WrappedEntity(ds_json)
    prov = build_embedded_provenance(wrapped_entity,
                                     wrapped_entity.get("metadata"))
    assert prov == PROVENANCE


