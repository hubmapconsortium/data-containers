from pathlib import Path
from pprint import pprint

import utils.api_calls
from utils.anndata_tools import anndata_detector

FS_INFO = {
    'contained_in': ['secondary_analysis.h5ad'],
    'encoding_formats': ['application/x-h5ad'],
    'id': 'anndata-dir-secondary_analysis.h5ad',
    'includes': '*',
    'name': 'anndata_directory-secondary_analysis.h5ad'
}

RS_INFO = [
    {
        'description': 'individual cell ids',
        'fields': ['Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/cell-id")'],
        'id': 'anndata-dir-secondary_analysis.h5ad/cell-id-index',
        'name': 'cell-id-index'
    },
    {
        'description': 'individual channel ids',
        'fields': ['Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/channel-id")'],
        'id': 'anndata-dir-secondary_analysis.h5ad/channel-index',
        'name': 'channel-index'
    },
    {
        'description': 'expression data matrix',
        'fields': [
            'Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/expression-matrix")',
            'Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/expression-rows")',
            'Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/expression-columns")'
        ],
        'id': 'anndata-dir-secondary_analysis.h5ad/expression-matrix',
        'name': 'expression-matrix'
    },
    {
        'description': 'individual cells obs data',
        'fields': [
            'Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/leiden")',
            'Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/obs-rows")'
        ],
        'id': 'anndata-dir-secondary_analysis.h5ad/cells-obs',
        'name': 'cells-obs'
    },
    {
        'description': 'individual cells var data',
        'fields': [
            'Field(uuid="anndata-dir-secondary_analysis.h5ad/attributes/dispersions_norm")',
            'Field(uuid="anndata-dir-secondary_analysis.h5ad/cells/var-rows")'
        ],
        'id': 'anndata-dir-secondary_analysis.h5ad/cells-var',
        'name': 'cells-var'
    }
]


def _fix_fields(target_list):
    for elt in target_list:
        if isinstance(elt, dict) and "fields" in elt:
            field_l = elt["fields"]
            field_str_l = list(str(fld) for fld in field_l)
            elt["fields"] = field_str_l


def test_h5ad(monkeypatch):
    hubmap_id = "FAKE.456"
    rel_path = "secondary_analysis.h5ad"
    data_base_path = Path(__file__).parent / "data" / "assay_data"
    monkeypatch.setattr(utils.api_calls, "LOCAL_DATA_BASE_PATH", str(data_base_path)
    )
    test_info = anndata_detector(
        hubmap_id, rel_path, True
    )
    assert test_info
    fs_info = test_info["fileset_func"](test_info)
    assert fs_info == FS_INFO
    rs_info = test_info["recordset_func"](test_info)
    _fix_fields(rs_info)
    assert rs_info == RS_INFO
