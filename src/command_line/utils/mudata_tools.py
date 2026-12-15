"""Provides support for MUON files."""
import logging
import os
import re
from pprint import pformat
from typing import Any

import dask.array as da
import mlcroissant as mlc
import muon as mu
import pandas as pd
from fsspec.implementations.asyn_wrapper import AsyncFileSystemWrapper
from fsspec.implementations.http import HTTPFileSystem
from fsspec.implementations.zip import ZipFileSystem

from .api_calls import asset_url, maybe_localize
from .utils import FILESET_KEYWORDS, PANDAS_TO_CROISSANT_TYPES, rel_path_to_id, safe_id

LOGGER = logging.getLogger(__name__)

MUDATA_ENCODINGS = ["application/x-hdf5"]

MUDATA_MATCH_PAIRS = [(elt, ".h5mu") for elt in MUDATA_ENCODINGS]

MUDATA_H5MU_RE = re.compile(r"([^/]*\.h5mu)")


def open_h5mu(url: str, auth_tok: str | None = None) -> mu.MuData:
    """Open a mudata resource stored as an H5MU file."""
    if url.startswith(("http://", "https://")):
        headers = {"Authorization": f"Bearer {auth_tok}"} if auth_tok else {}
        fs = HTTPFileSystem(
            headers=headers,
            block_size=1024 * 1024,
            # asynchronous=True
        )
        return mu.read(fs.open(url, mode="rb"))
    elif url.startswith("file://"):
        return mu.read(url[len("file://") :])
    else:
        raise RuntimeError("Unsupported URL type {url}")


def mudata_fs_func(fs_info: dict) -> dict:
    """Generate a FileSet for mudata."""
    rslt = {key: fs_info[key] for key in FILESET_KEYWORDS}
    LOGGER.info(f"mudata_fs_func returning:\n{pformat(rslt)}")
    return rslt


def mudata_rs_func(rs_info: dict) -> list[dict]:
    """Generate a RecordSet for mudata."""
    id_base = rs_info["id"]
    if id_base.endswith("/"):
        id_base = id_base[:-1]  # strip trailing slash
    modalities = rs_info.get("modalities", [])
    obs_dtypes = rs_info.get("obs_dtypes", {})
    var_dtypes = rs_info.get("var_dtypes", {})
    X_shape = rs_info.get("X_shape", {})

    # Build the row index RecordSets
    row_index_rsl = []
    row_field_dict = {}
    for modality in modalities:
        row_field = mlc.Field(
            id=safe_id(id_base, f"/{modality}/cell-id"),
            name="cell_id",
            data_types=[mlc.DataType.TEXT],
            source=mlc.Source(
                file_set=id_base,
                extract=mlc.Extract(json_path=f"$.mod.{modality}.obs.index"),
            ),
        )
        row_field_dict[modality] = row_field
        field_list = [row_field]
        row_index_rsl.append(
            {
                "id": safe_id(id_base, f"/{modality}/cell-id-index"),
                "name": "cell-id-index",
                "description": "individual cell ids",
                "fields": field_list,
            }
        )

    # Build the column index RecordSet
    col_index_rsl = []
    col_field_dict = {}
    for modality in modalities:
        col_field = mlc.Field(
            id=safe_id(id_base, f"/{modality}/channel-id"),
            name="channel_id",
            data_types=[mlc.DataType.TEXT],
            source=mlc.Source(
                file_set=id_base,
                extract=mlc.Extract(json_path=f"$.mod.{modality}.var.index"),
            ),
        )
        col_field_dict[modality] = col_field
        field_list = [col_field]
        col_index_rsl.append(
            {
                "id": safe_id(id_base, f"/{modality}/channel-index"),
                "name": "channel-index",
                "description": "individual channel ids",
                "fields": field_list,
            }
        )

    # Build the RecordSet for X, referencing the indices
    X_rsl = []
    for modality in modalities:
        field_list = [
            {
                "id": safe_id(id_base, f"/{modality}/expression-matrix"),
                "name": "expression-matrix",
                "data_types": [mlc.DataType.FLOAT],
                "is_array": True,
                "array_shape": f"{X_shape[modality][0]},{X_shape[modality][1]}",
                "source": mlc.Source(
                    file_set=id_base,
                    extract=mlc.Extract(json_path=f"$.mod.{modality}.X"),
                ),
            },
            {
                "id": safe_id(id_base, f"/{modality}/expression-rows"),
                "name": "expression-rows",
                "description": "expression matrix row IDs",
                "data_types": [mlc.DataType.TEXT],
                "references": mlc.Source(field=row_field_dict[modality].id),
            },
            {
                "id": safe_id(id_base, f"/{modality}/expression-columns"),
                "name": "expresion-columns",
                "description": "expression matrix column IDs",
                "data_types": [mlc.DataType.TEXT],
                "references": mlc.Source(field=col_field_dict[modality].id),
            },
        ]
        field_list = [mlc.Field(**elt) for elt in field_list]  # convert to fields
        X_rsl.append(
            {
                "id": safe_id(id_base, f"{modality}/expression-matrix-records"),
                "name": "expression-matrix-records",
                "description": "expression data matrix",
                "fields": field_list,
            }
        )

    # Build the Record of fields representing the obs data, if any
    obs_rsl = []
    for modality in modalities:
        if len(obs_dtypes[modality]):
            field_list = []
            for col, dtype in obs_dtypes[modality].items():
                if cr_dtype := PANDAS_TO_CROISSANT_TYPES.get(str(dtype)):
                    field_list.append(
                        {
                            "id": safe_id(id_base, f"/{modality}/obs-rows/{col}"),
                            "name": col,
                            "data_types": [cr_dtype],
                            "source": mlc.Source(
                                file_set=id_base,
                                extract=mlc.Extract(
                                    json_path=f"$.mod.{modality}.obs.'{col}'"
                                ),
                            ),
                        }
                    )
                else:
                    raise RuntimeError(
                        f"obs column {modality}:{col} type {dtype} cannot be mapped to croissant"
                    )
            field_list.append(
                {
                    "id": safe_id(id_base, f"/{modality}/obs-rows"),
                    "name": "obs-rows",
                    "description": "observation matrix row IDs",
                    "data_types": [mlc.DataType.TEXT],
                    "references": mlc.Source(field=row_field_dict[modality].id),
                },
            )
            field_list = [mlc.Field(**elt) for elt in field_list]  # convert to fields
            obs_rsl.append(
                {
                    "id": safe_id(id_base, f"/{modality}/cells-obs"),
                    "name": "cells-obs",
                    "description": "individual cells obs data",
                    "fields": field_list,
                }
            )
        else:
            obs_rsl.append(None)

    # Build the Record of fields representing the var data, if any
    var_rsl = []
    for modality in modalities:
        if len(var_dtypes[modality]):
            field_list = []
            for col, dtype in var_dtypes[modality].items():
                if cr_dtype := PANDAS_TO_CROISSANT_TYPES.get(str(dtype)):
                    field_list.append(
                        {
                            "id": safe_id(id_base, f"/{modality}/var-cols/{col}"),
                            "name": col,
                            "data_types": [cr_dtype],
                            "source": mlc.Source(
                                file_set=id_base,
                                extract=mlc.Extract(
                                    json_path=f"$.mod.{modality}.var.'{col}'"
                                ),
                            ),
                        }
                    )
                else:
                    raise RuntimeError(
                        f"var column {col} type {dtype} cannot be mapped to croissant"
                    )
            field_list.append(
                {
                    "id": safe_id(id_base, f"/{modality}/var-cols"),
                    "name": "var-cols" "",
                    "description": "attribute matrix rows",
                    "data_types": [mlc.DataType.TEXT],
                    "references": mlc.Source(field=col_field_dict[modality].id),
                },
            )
            field_list = [mlc.Field(**elt) for elt in field_list]  # convert to fields
            var_rsl.append(
                {
                    "id": safe_id(id_base, f"/{modality}/cells-var"),
                    "name": "cells-var",
                    "description": "individual cells var data",
                    "fields": field_list,
                }
            )
        else:
            var_rsl.append(None)

    rslt = list(
        elt
        for elt in row_index_rsl + col_index_rsl + X_rsl + obs_rsl + var_rsl
        if elt is not None
    )
    LOGGER.info(f"mudata_rs_func returning:\n{pformat(rslt)}")
    return rslt


def test_element_not_empty(key: str, elem: Any, label="") -> None:
    """Raise a warning/error if an element is unexpectedly not empty."""
    if isinstance(elem, pd.DataFrame):
        if len(elem):
            LOGGER.warning(
                f"mudata element {label}{key} (a Dataframe)"
                " was detected but not translated"
            )
            LOGGER.debug(f" {label}:{key} value:\n{pformat(elem)}")
    elif isinstance(elem, dict):
        if elem:
            LOGGER.warning(
                f"mudata element {label}{key} (a dict)"
                " was detected but not translated"
            )
            LOGGER.debug(f" {label}:{key} value:\n{pformat(elem)}")
    else:
        if len(elem):
            LOGGER.error(
                f"The untranslated mudata element {label}{key} is unexpectedly"
                f" of type {type(elem)}"
            )
            LOGGER.debug(f" {label}:{key} value:\n{pformat(elem)}")


def _get_part(obj: mu.MuData | dict, target: str) -> mu.MuData | dict:
    """Works for both an mudata object and a dict."""
    if hasattr(obj, target):
        return getattr(obj, target)
    else:
        return obj[target]


def mudata_detector(
    ds_uuid: str, rel_path: str, try_local: bool = False
) -> dict | None:
    """If rel_path is an mudata root, return appropriate RecordSet info."""
    re_match_h5 = MUDATA_H5MU_RE.match(rel_path)
    re_match_any = re_match_h5
    if re_match_any:
        # Information which directly describes the FileSet and can
        # be used to derive the RecordSets
        anchor_id = rel_path_to_id(re_match_any.group(1))
        url = asset_url(ds_uuid, anchor_id)
        if try_local:
            url = maybe_localize(url)
        if re_match_h5:
            enc_format = "application/x-hdf5"
            include_str = "*"
        else:
            raise RuntimeError("Internal Error opening remote mudata")

        mudata = open_mudata(url, include_str)
        print(f"MUDATA FOUND {mudata}")
        for elt in mudata.mod:
            print(f"MODALITY {elt} {mudata[elt]}")

        modalities = []
        obs_elem = {}
        var_elem = {}
        for modality in mudata.mod:
            modalities.append(modality)
            obs_elem[modality] = _get_part(mudata[modality], "obs")
            var_elem[modality] = _get_part(mudata[modality], "var")
            # We have no examples of the following, but they may be info we
            # ultimately want to capture
            for elt in ["varm", "varp", "obsm", "obsp", "uns"]:
                elem = _get_part(mudata[modality], elt)
                test_element_not_empty(elt, elem, label=f"{modality}:")

        obs_dtypes = {key: obs_elem[key].dtypes for key in modalities}
        obs_index = {key: obs_elem[key].index for key in modalities}
        var_dtypes = {key: var_elem[key].dtypes for key in modalities}
        var_index = {key: var_elem[key].index for key in modalities}
        X_shape = {
            key: (obs_elem[key].shape[0], var_elem[key].shape[0]) for key in modalities
        }
        return {
            "id": safe_id(f"mudata-dir-{anchor_id}"),
            "name": f"mudata_directory-{anchor_id}",
            "contained_in": [rel_path_to_id(rel_path)],
            "includes": include_str,
            "encoding_formats": [enc_format],
            "fileset_func": mudata_fs_func,
            "recordset_func": mudata_rs_func,
            "modalities": modalities,
            "obs_dtypes": obs_dtypes,
            "obs_index": obs_index,
            "var_dtypes": var_dtypes,
            "var_index": var_index,
            "X_shape": X_shape,
        }
    else:
        return None


def open_mudata(
    content_url: str,
    include_str: str,
) -> mu.MuData:
    """Open an mudata store by URL."""
    LOGGER.debug(f"Opening {content_url} include_str={include_str}")
    auth_tok = os.environ["AUTH_TOK"]
    if content_url.endswith("h5mu"):
        assert include_str == "*", f"Unexpected FileSet 'includes' value {include_str}"
        return open_h5mu(content_url, auth_tok=auth_tok)
    else:
        raise RuntimeError(f"Unexpected mudata file type {content_url}")
