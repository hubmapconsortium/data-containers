from unittest.mock import Mock, patch, ANY

import json
import re
from mlcroissant import Field
from pathlib import Path
from pprint import pprint

import utils.api_calls
from utils.anndata_tools import anndata_detector

from helpers import get_from_test_data

FS_INFO = {
    'contained_in': ['anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip'],
    'encoding_formats': ['application/x-zarr'],
    'id': 'anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip',
    'includes': '**/*',
    'name': 'anndata_directory-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip'
}

RS_INFO = [
    {
        'description': 'individual cell ids',
        'fields': ['Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/cell-id")'],
        'id': 'anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cell-id-index',
        'name': 'cell-id-index'
    },
    {
        'description': 'individual channel ids',
        'fields': ['Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/channel-id")'],
        'id': 'anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/channel-index',
        'name': 'channel-index'
    },
    {
        'description': 'expression data matrix',
        'fields': [
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/expression-matrix")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/expression-rows")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/expression-columns")'
        ],
        'id': 'anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/expression-matrix',
        'name': 'expression-matrix'
    },
    {
        'description': 'individual cells obs data',
        'fields': [
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/leiden")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/marker_gene_0")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/marker_gene_1")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/marker_gene_2")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/marker_gene_3")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/marker_gene_4")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/obs-rows")'
        ],
        'id': 'anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells-obs',
        'name': 'cells-obs'
    },
    {
        'description': 'individual cells var data',
        'fields': [
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/attributes/dispersions_norm")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/attributes/marker_genes_for_heatmap")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/attributes/top_highly_variable")',
            'Field(uuid="anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells/var-rows")'
        ],
        'id': 'anndata-dir-anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip/cells-var',
        'name': 'cells-var'
    }
]


def _fix_fields(target_list):
    for elt in target_list:
        if isinstance(elt, dict) and "fields" in elt:
            field_l = elt["fields"]
            field_str_l = list(str(fld) for fld in field_l)
            elt["fields"] = field_str_l


def test_zarr_zip(monkeypatch):
    hubmap_id = "FAKE.123"
    rel_path = "anndata-zarr/samp1_secondary_analysis_anndata.zarr.zip"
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
