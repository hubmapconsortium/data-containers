"""Provides functions to build the Croissant file."""
import logging
import os
import re
from pprint import pformat
from typing import Any

import dask.array as da
import mlcroissant as mlc
import pandas as pd
import zarr
from anndata import AnnData, read_h5ad
from anndata.experimental import StorageType, read_dispatched
from anndata.io import read_elem
from fsspec.implementations.asyn_wrapper import AsyncFileSystemWrapper
from fsspec.implementations.http import HTTPFileSystem
from fsspec.implementations.zip import ZipFileSystem

from .api_calls import asset_url
from .utils import FILESET_KEYWORDS, rel_path_to_id, safe_id

LOGGER = logging.getLogger(__name__)

ANNDATA_ENCODINGS = ["application/x-zarr", "application/x-h5ad"]

ANNDATA_ZARR_RE = re.compile(r"(anndata-zarr/.*anndata.zarr)(/.zgroup)")
ANNDATA_ZARR_ZIP_RE = re.compile(r"(anndata-zarr/.*anndata.zarr.zip)")
ANNDATA_H5AD_RE = re.compile(r"([^/]*\.h5ad)")

PANDAS_TO_CROISSANT_TYPES = {
    "int64": mlc.DataType.INTEGER,
    "uint8": mlc.DataType.INTEGER,
    "float64": mlc.DataType.FLOAT,
    "float32": mlc.DataType.FLOAT,
    "bool": mlc.DataType.BOOL,
    "object": mlc.DataType.TEXT,
    "string": mlc.DataType.TEXT,
    "category": mlc.DataType.TEXT,
}


#
# Copied from hubmapconsortium/portal-visualization utils.py
# many thanks to Nick Akhmetov
#
class SafeZipFileSystem(ZipFileSystem):
    """
    Define ZipFileSystem with better FileNoteFound behavior.

    zarr 3 treats FileNotFoundError as "key absent"; ZipFileSystem raises KeyError,
    which breaks zarr's probes for optional metadata files.
    """

    def _open(self, path, mode="rb", *args, **kwargs):
        try:
            return super()._open(path, mode, *args, **kwargs)
        except KeyError as e:
            raise FileNotFoundError(path) from e


def open_zip_zarr_store(url, token=None):
    """Open a local or remote zipped zarr file via URL."""
    if url.startswith(("http://", "https://")):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        fs = SafeZipFileSystem(
            fo=url,
            target_protocol="https",  # NOT remote_protocol/remote_options: silently ignored
            target_options={"client_kwargs": {"headers": headers}},
        )
        # zarr 3's FsspecStore needs an async filesystem; ZipFileSystem is sync.
        store = zarr.storage.FsspecStore(
            AsyncFileSystemWrapper(fs, asynchronous=True), read_only=True
        )
    elif url.startswith("file://"):
        store = zarr.storage.ZipStore(url[len("file://"):])
    else:
        raise RuntimeError("Unsupported URL type {url}")
    return store


def read_dask(store: StorageType) -> AnnData:
    """Produce an AnnData from a Zarr store with Dask."""

    def callback(func, elem_name: str, elem, iospec):
        if iospec.encoding_type in (
            "dataframe",
            "csr_matrix",
            "csc_matrix",
            "awkward-array",
        ):
            # Preventing recursing inside of these types
            return read_elem(elem)
        elif iospec.encoding_type == "array":
            return da.from_zarr(elem)
        else:
            return func(elem)

    adata = read_dispatched(store, callback=callback)
    return adata


def open_h5ad(url: str, auth_tok: str | None = None) -> AnnData:
    """Open an AnnData resource stored as an H5AD file."""
    if url.startswith(("http://", "https://")):
        headers = {"Authorization": f"Bearer {auth_tok}"} if auth_tok else {}
        fs = HTTPFileSystem(
            headers=headers,
            block_size=1024 * 1024,
            # asynchronous=True
        )
        return read_h5ad(fs.open(url, mode="rb"))
    elif url.startswith("file://"):
        return read_h5ad(url[len("file://"):])
    else:
        raise RuntimeError("Unsupported URL type {url}")


def anndata_fs_func(fs_info: dict) -> dict:
    """Generate a FileSet for anndata."""
    rslt = {key: fs_info[key] for key in FILESET_KEYWORDS}
    LOGGER.info(f"anndata_fs_func returning:\n{pformat(rslt)}")
    return rslt


def anndata_rs_func(rs_info: dict) -> list[dict]:
    """Generate a RecordSet for anndata."""
    id_base = rs_info["id"]
    if id_base.endswith("/"):
        id_base = id_base[:-1]  # strip trailing slash
    obs_dtypes = rs_info.get("obs_dtypes", {})
    var_dtypes = rs_info.get("var_dtypes", {})
    X_shape = rs_info.get("X_shape", (-1, -1))

    # Build the row index RecordSet
    row_field = mlc.Field(
        id=safe_id(id_base, "/cells/cell-id"),
        name="cell_id",
        data_types=[mlc.DataType.TEXT],
        source=mlc.Source(
            file_set=id_base, extract=mlc.Extract(json_path="$.obs.index")
        ),
    )
    field_list = [row_field]
    row_index_rs = {
        "id": safe_id(id_base, "/cell-id-index"),
        "name": "cell-id-index",
        "description": "individual cell ids",
        "fields": field_list,
    }

    # Build the column index RecordSet
    col_field = mlc.Field(
        id=safe_id(id_base, "/cells/channel-id"),
        name="channel_id",
        data_types=[mlc.DataType.TEXT],
        source=mlc.Source(
            file_set=id_base, extract=mlc.Extract(json_path="$.var.index")
        ),
    )
    field_list = [col_field]
    col_index_rs = {
        "id": safe_id(id_base, "/channel-index"),
        "name": "cell-index",
        "description": "individual channel ids",
        "fields": field_list,
    }

    # Build the RecordSet for X, referencing the indices
    field_list = [
        {
            "id": safe_id(id_base, "/cells/expression-matrix"),
            "name": "expression-matrix",
            "data_types": [mlc.DataType.FLOAT],
            "is_array": True,
            "array_shape": f"{X_shape[0]},{X_shape[1]}",
            "source": mlc.Source(
                file_set=id_base, extract=mlc.Extract(json_path="$.X")
            ),
        },
        {
            "id": safe_id(id_base, "/cells/expression-rows"),
            "name": "expression-rows",
            "description": "expression matrix row IDs",
            "data_types": [mlc.DataType.TEXT],
            "references": mlc.Source(field=row_field.id),
        },
        {
            "id": safe_id(id_base, "/cells/expression-columns"),
            "name": "expresion-columns",
            "description": "expression matrix column IDs",
            "data_types": [mlc.DataType.TEXT],
            "references": mlc.Source(field=col_field.id),
        },
    ]
    field_list = [mlc.Field(**elt) for elt in field_list]  # convert to fields
    X_rs = {
        "id": safe_id(id_base, "/expression-matrix"),
        "name": "expression-matrix",
        "description": "expression data matrix",
        "fields": field_list,
    }

    # Build the Record of fields representing the obs data, if any
    if len(obs_dtypes):
        field_list = []
        for col, dtype in obs_dtypes.items():
            if cr_dtype := PANDAS_TO_CROISSANT_TYPES.get(str(dtype)):
                field_list.append(
                    {
                        "id": safe_id(id_base, f"/cells/{col}"),
                        "name": col,
                        "data_types": [cr_dtype],
                        "source": mlc.Source(
                            file_set=id_base,
                            extract=mlc.Extract(json_path=f"$.obs.'{col}'"),
                        ),
                    }
                )
            else:
                raise RuntimeError(
                    f"obs column {col} type {dtype} cannot be mapped to croissant"
                )
        field_list.append(
            {
                "id": safe_id(id_base, "/cells/obs-rows"),
                "name": "obs-rows",
                "description": "observation matrix row IDs",
                "data_types": [mlc.DataType.TEXT],
                "references": mlc.Source(field=row_field.id),
            },
        )
        field_list = [mlc.Field(**elt) for elt in field_list]  # convert to fields
        obs_rs = {
            "id": safe_id(id_base, "/cells-obs"),
            "name": "cells-obs",
            "description": "individual cells obs data",
            "fields": field_list,
        }
    else:
        obs_rs = None

    # Build the Record of fields representing the var data, if any
    if len(var_dtypes):
        field_list = []
        for col, dtype in var_dtypes.items():
            if cr_dtype := PANDAS_TO_CROISSANT_TYPES.get(str(dtype)):
                field_list.append(
                    {
                        "id": safe_id(id_base, f"/attributes/{col}"),
                        "name": col,
                        "data_types": [cr_dtype],
                        "source": mlc.Source(
                            file_set=id_base,
                            extract=mlc.Extract(json_path=f"$.var.'{col}'"),
                        ),
                    }
                )
            else:
                raise RuntimeError(
                    f"var column {col} type {dtype} cannot be mapped to croissant"
                )
        field_list.append(
            {
                "id": safe_id(id_base, "/cells/var-rows"),
                "name": "var-rows",
                "description": "attribute matrix rows",
                "data_types": [mlc.DataType.TEXT],
                "references": mlc.Source(field=col_field.id),
            },
        )
        field_list = [mlc.Field(**elt) for elt in field_list]  # convert to fields
        var_rs = {
            "id": safe_id(id_base, "/cells-var"),
            "name": "cells-var",
            "description": "individual cells var data",
            "fields": field_list,
        }
    else:
        var_rs = None

    rslt = list(
        elt
        for elt in [row_index_rs, col_index_rs, X_rs, obs_rs, var_rs]
        if elt is not None
    )
    LOGGER.info(f"anndata_rs_func returning:\n{pformat(rslt)}")
    return rslt


def test_element_not_empty(key: str, elem: Any) -> None:
    """Raise a warning/error if an element is unexpectedly not empty."""
    if isinstance(elem, pd.DataFrame):
        if len(elem):
            LOGGER.warning(
                f"AnnData element {key} (a Dataframe)"
                " was detected but not translated"
            )
    elif isinstance(elem, dict):
        if elem:
            LOGGER.warning(
                f"AnnData element {key} (a dict)" " was detected but not translated"
            )
    else:
        if len(elem):
            LOGGER.error(
                f"The untranslated AnnData element {key} is unexpectedly"
                f" of type {type(elem)}"
            )


def anndata_detector(ds_uuid: str, rel_path: str) -> dict | None:
    """If rel_path is an anndata root, return appropriate RecordSet info."""
    re_match_fs = ANNDATA_ZARR_RE.match(rel_path)
    re_match_zip = ANNDATA_ZARR_ZIP_RE.match(rel_path)
    re_match_h5ad = ANNDATA_H5AD_RE.match(rel_path)
    re_match_any = re_match_fs or re_match_zip or re_match_h5ad
    if re_match_any:
        # Information which directly describes the FileSet and can
        # be used to derive the RecordSets
        anchor_id = rel_path_to_id(re_match_any.group(1))
        url = asset_url(ds_uuid, anchor_id)
        auth_tok = os.environ["AUTH_TOK"]
        if re_match_fs:
            enc_format = "application/x-zarr"
            obs_store = zarr.open(
                url,
                mode="r",
                use_consolidated=False,
                path="obs",
                storage_options={"headers": {"Authorization": f"Bearer {auth_tok}"}},
            )
            obs_elem = read_elem(obs_store)
            var_store = zarr.open(
                url,
                mode="r",
                use_consolidated=False,
                path="var",
                storage_options={"headers": {"Authorization": f"Bearer {auth_tok}"}},
            )
            var_elem = read_elem(var_store)
            include_str = "../**/*"
            # We have no examples of the following, but they may be info we
            # ultimately want to capture
            for elt in ["varm", "varp", "obsm", "obsp", "uns"]:
                store = zarr.open(
                    url,
                    mode="r",
                    use_consolidated=False,
                    path=elt,
                    storage_options={
                        "headers": {"Authorization": f"Bearer {auth_tok}"}
                    },
                )
                elem = read_elem(store)
                test_element_not_empty(elt, elem)
        elif re_match_zip:
            enc_format = "application/x-zarr"
            store = open_zip_zarr_store(url, token=auth_tok)
            group = zarr.open_group(store, mode="r", use_consolidated=False)
            obs_elem = read_elem(group["obs"])
            var_elem = read_elem(group["var"])
            include_str = "*/*"
            # We have no examples of the following, but they may be info we
            # ultimately want to capture
            for elt in ["varm", "varp", "obsm", "obsp", "uns"]:
                if elt in group:
                    elem = read_elem(group[elt])
                    test_element_not_empty(elt, elem)
        elif re_match_h5ad:
            enc_format = "application/x-h5ad"
            adata = open_h5ad(url, auth_tok=auth_tok)
            obs_elem = adata.obs
            var_elem = adata.var
            include_str = "*"
            # We have no examples of the following, but they may be info we
            # ultimately want to capture
            for elt in ["varm", "varp", "obsm", "obsp", "uns"]:
                if hasattr(adata, elt):
                    elem = getattr(adata, elt)
                    test_element_not_empty(elt, elem)
        else:
            raise RuntimeError("Internal Error opening remote anndata")

        obs_dtypes = obs_elem.dtypes
        obs_index = obs_elem.index
        var_dtypes = var_elem.dtypes
        var_index = var_elem.index
        return {
            "id": safe_id(f"anndata-dir-{anchor_id}"),
            "name": f"anndata_directory-{anchor_id}",
            "contained_in": [rel_path_to_id(rel_path)],
            "includes": include_str,
            "encoding_formats": [enc_format],
            "fileset_func": anndata_fs_func,
            "recordset_func": anndata_rs_func,
            "obs_dtypes": obs_dtypes,
            "obs_index": obs_index,
            "var_dtypes": var_dtypes,
            "var_index": var_index,
            "X_shape": (obs_elem.shape[0], var_elem.shape[0]),
        }
    else:
        return None


def open_anndata(content_url: str, includes_str: str) -> AnnData:
    """Open an AnnData store by URL."""
    LOGGER.debug(f"Opening {content_url}")
    auth_tok = os.environ["AUTH_TOK"]
    if content_url.endswith("zarr.zip"):
        assert (
            includes_str == "*/*"
        ), f"Unexpected FileSet 'includes' value {includes_str}"
        store = zarr.open(
            open_zip_zarr_store(content_url, token=auth_tok),
            mode="r",
        )
        return read_dask(store)
    elif content_url.endswith("zarr/.zgroup"):
        assert (
            includes_str == "../**/*"
        ), f"Unexpected FileSet 'includes' value {includes_str}"
        offset = content_url.rfind("/")
        base_url = content_url[:offset]
        store = zarr.open(
            base_url,
            mode="r",
            storage_options={"headers": {"Authorization": f"Bearer {auth_tok}"}},
        )
        return read_dask(store)
    elif content_url.endswith("h5ad"):
        assert (
            includes_str == "*"
        ), f"Unexpected FileSet 'includes' value {includes_str}"
        return open_h5ad(content_url, auth_tok=auth_tok)
    else:
        raise RuntimeError(f"Unexpected AnnData file type {content_url}")
