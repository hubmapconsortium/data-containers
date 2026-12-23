from pathlib import Path
from pprint import pprint

import utils.api_calls
from utils.mudata_tools import mudata_detector

FS_INFO = {
    'contained_in': ['secondary_analysis.h5mu'],
    'encoding_formats': ['application/x-hdf5'],
    'id': 'mudata-dir-secondary_analysis.h5mu',
    'includes': '*',
    'name': 'mudata_directory-secondary_analysis.h5mu'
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

RS_INFO = [
    {
        'description': 'individual cell ids',
        'fields': ['Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/cell-id")'],
        'id': 'mudata-dir-secondary_analysis.h5mu/rna/cell-id-index',
        'name': 'cell-id-index'
    },
    {
        'description': 'individual cell ids',
        'fields': ['Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/cell-id")'],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbg/cell-id-index',
        'name': 'cell-id-index'
    },
    {
        'description': 'individual cell ids',
        'fields': ['Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/cell-id")'],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbb/cell-id-index',
        'name': 'cell-id-index'
    },
    {
        'description': 'individual channel ids',
        'fields': ['Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/channel-id")'],
        'id': 'mudata-dir-secondary_analysis.h5mu/rna/channel-index',
        'name': 'channel-index'
    },
    {
        'description': 'individual channel ids',
        'fields': ['Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/channel-id")'],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbg/channel-index',
        'name': 'channel-index'
    },
    {
        'description': 'individual channel ids',
        'fields': ['Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/channel-id")'],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbb/channel-index',
        'name': 'channel-index'
    },
    {
        'description': 'expression data matrix',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/expression-matrix")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/expression-rows")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/expression-columns")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/rna/expression-matrix-records',
        'name': 'expression-matrix-records'
    },
    {
        'description': 'expression data matrix',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/expression-matrix")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/expression-rows")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/expression-columns")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbg/expression-matrix-records',
        'name': 'expression-matrix-records'
    },
    {
        'description': 'expression data matrix',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/expression-matrix")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/expression-rows")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/expression-columns")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbb/expression-matrix-records',
        'name': 'expression-matrix-records'
    },
    {
        'description': 'individual cells obs data',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/obs-rows/leiden")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/obs-rows")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/rna/cells-obs',
        'name': 'cells-obs'
    },
    {
        'description': 'individual cells obs data',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/obs-rows/Clusters")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/obs-rows")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbg/cells-obs',
        'name': 'cells-obs'
    },
    {
        'description': 'individual cells obs data',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/obs-rows/Clusters")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/obs-rows")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbb/cells-obs',
        'name': 'cells-obs'
    },
    {
        'description': 'individual cells var data',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/var-cols/dispersions_norm")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/rna/var-cols")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/rna/cells-var',
        'name': 'cells-var'
    },
    {
        'description': 'individual cells var data',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/var-cols/highly_variable")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbg/var-cols")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbg/cells-var',
        'name': 'cells-var'
    },
    {
        'description': 'individual cells var data',
        'fields': [
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/var-cols/chrom")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/var-cols/bin_start")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/var-cols/bin_stop")',
            'Field(uuid="mudata-dir-secondary_analysis.h5mu/atac_cbb/var-cols")'
        ],
        'id': 'mudata-dir-secondary_analysis.h5mu/atac_cbb/cells-var',
        'name': 'cells-var'
    }
]


def _fix_fields(target_list):
    for elt in target_list:
        if isinstance(elt, dict) and "fields" in elt:
            field_l = elt["fields"]
            field_str_l = list(str(fld) for fld in field_l)
            elt["fields"] = field_str_l


def test_h5mu(monkeypatch):
    hubmap_id = "FAKE.789"
    rel_path = "secondary_analysis.h5mu"
    data_base_path = Path(__file__).parent / "data" / "assay_data"
    monkeypatch.setattr(utils.api_calls, "LOCAL_DATA_BASE_PATH", str(data_base_path)
    )
    test_info = mudata_detector(
        hubmap_id, rel_path, True
    )
    assert test_info
    fs_info = test_info["fileset_func"](test_info)
    assert fs_info == FS_INFO
    rs_info = test_info["recordset_func"](test_info)
    _fix_fields(rs_info)
    assert rs_info == RS_INFO
