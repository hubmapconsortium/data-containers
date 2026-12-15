#!/usr/bin/env python
"""Utilities for pushing data containers to Hugging Face."""
from __future__ import annotations

import argparse
import io
import json
import logging
from pathlib import Path
from pprint import pformat
from string import Template
from typing import Any, Union
from zipfile import ZipFile

import mlcroissant as mlc
import pandas as pd
import yaml
from anndata import AnnData
from datasets import Dataset
from huggingface_hub import HfApi
from jsonpath_ng import parse
from muon import MuData
from utils.anndata_tools import ANNDATA_MATCH_PAIRS, open_anndata
from utils.api_calls import LOCAL_DATA_BASE_PATH, maybe_localize
from utils.dataframe_factories import (
    ExpressionMatrixDataFrameFactory,
    SeriesListDataFrameFactory,
)
from utils.mudata_tools import MUDATA_ENCODINGS, MUDATA_MATCH_PAIRS, open_mudata

DataSource = Union[AnnData, MuData]

logging.basicConfig(
    level=logging.INFO,
)

README_TEMPLATE_FNAME = str(Path(__file__).parent / "readme_template.md")

LOGGER = logging.getLogger(__name__)

#
# Test boundaries for choosing to not transcribe certain dataframes
#
ELIDE_MAX_COLS = 500

#
# These DataFrameFactory classes translate RecordSets to HF tables.
# The table created by the first applicable type will be identified
# as the 'default' table in the HF Dataset Viewer, so these classes
# should be arranged with the highest priority first.
#
FACTORY_TYPES = [
    ExpressionMatrixDataFrameFactory,
    SeriesListDataFrameFactory,
]


def data_from_filesets(
    ds_json: dict[str, Any], try_local: bool = False
) -> dict[str, DataSource]:
    """Build AnnData objects for all filesets."""
    rslt = {}
    for file_set in [
        elt for elt in ds_json["schema:distribution"] if elt["@type"] == "cr:FileSet"
    ]:
        fs_id = file_set["@id"]
        contained_in = file_set["schema:containedIn"]["@id"]
        encoding_format = file_set.get("schema:encodingFormat")
        container = [
            elt for elt in ds_json["schema:distribution"] if elt["@id"] == contained_in
        ][0]
        content_url = container["schema:contentUrl"]
        if try_local:
            content_url = maybe_localize(content_url)
        include_str = file_set.get("includes")
        match_test_chain = [
            (ANNDATA_MATCH_PAIRS, open_anndata),
            (MUDATA_MATCH_PAIRS, open_mudata),
        ]
        access_func = None
        # Order of operations matters here
        for match_pairs, func in match_test_chain:
            for pair in match_pairs:
                encoding, ext = pair
                if encoding == encoding_format and content_url.endswith(ext):
                    access_func = func
        for match_pairs, func in match_test_chain:
            for pair in match_pairs:
                encoding, ext = pair
                if encoding == encoding_format and ext is None:
                    access_func = func
        for match_pairs, func in match_test_chain:
            for pair in match_pairs:
                encoding, ext = pair
                if encoding is None and content_url.endswith(ext):
                    access_func = func
        if access_func:
            rslt[fs_id] = access_func(content_url, include_str)
            LOGGER.info(
                f"successfully accessed {type(rslt[fs_id]).__name__} from fileset {fs_id}"
            )
        else:
            LOGGER.error(
                f"Unrecognized encodingFormat {encoding_format} for fileset {fs_id}"
                f" at url {content_url}"
            )
    return rslt


def _get_part(obj: AnnData | dict, target: str) -> AnnData | dict:
    """Works for both an AnnData object and a dict."""
    if hasattr(obj, target):
        return getattr(obj, target)
    else:
        return obj[target]


def get_adata_by_jsonpath(adata: AnnData, path_str: str) -> Any:
    """Given an AnnData, get a sub-part by JSON path."""
    path_segments = []
    current_expr = parse(path_str)
    while hasattr(current_expr, "left") and hasattr(current_expr, "right"):
        if hasattr(current_expr.right, "fields"):
            path_segments.insert(0, current_expr.right.fields[0])
        elif hasattr(current_expr.right, "index"):
            path_segments.insert(0, current_expr.right.index)
        current_expr = current_expr.left

    if hasattr(current_expr, "fields"):
        path_segments.insert(0, current_expr.fields[0])
    if hasattr(current_expr, "index"):
        path_segments.insert(0, current_expr.index)

    cur_obj = _get_part(adata, path_segments[0])
    for seg in path_segments[1:]:
        cur_obj = _get_part(cur_obj, seg)
    return cur_obj


def read_croissant_json(target_crate: str) -> dict[str, Any]:
    """Read the JSON from croissant.json, even if it is zipped."""
    if target_crate.endswith(".json"):
        ds = mlc.Dataset(target_crate)
    elif target_crate.endswith(".zip"):
        with ZipFile(target_crate, "r") as zf:
            if "croissant.json" in zf.namelist():
                with zf.open("croissant.json") as jsonf:
                    json_blob = json.load(jsonf)
                ds = mlc.Dataset(jsonld=json_blob)
            else:
                raise RuntimeError(
                    f"Zip file {target_crate} does not contain croissant.json"
                )
    else:
        err_str = f"{target_crate} is not JSON or a zip"
        LOGGER.error(err_str)
        raise RuntimeError(err_str)
    return ds.metadata.to_json()


def collect_fields(ds_json: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Collect Field structures from all recordSets."""
    all_fields_d = {}
    for record_set in ds_json.get("recordSet", []):
        for fld in record_set["field"]:
            assert fld["@id"] not in all_fields_d, f"redundant field {fld['@id']}"
            all_fields_d[fld["@id"]] = fld
    return all_fields_d


def collect_field_values(
    all_fields_d: dict[str, dict[str, Any]], fileset_d: dict[str, AnnData]
) -> dict[str, Any]:
    """
    Calculate and collect the values of known fields.

    Fields that get their values from reference are left unresolved.  Some syntax
    checking is applied to make sure the field json implements the expected
    relationships.
    """
    all_field_values_d = {}
    for fld_id in all_fields_d:
        fld = all_fields_d[fld_id]
        if "references" in fld:
            refs = fld["references"]
            for key in refs:
                if key == "field":
                    ref_field_d = refs["field"]
                    for keykey in ref_field_d:
                        if keykey == "@id":
                            assert ref_field_d["@id"] in all_fields_d
                        else:
                            raise RuntimeError(
                                f"Unexpected key {keykey} in references[field] for Field {fld_id}"
                            )
                else:
                    raise RuntimeError(
                        f"Unexpected key {key} in references for Field {fld_id}"
                    )
        else:
            try:
                assert "source" in fld
                assert "fileSet" in fld["source"] and "@id" in fld["source"]["fileSet"]
                assert (
                    "extract" in fld["source"]
                    and "jsonPath" in fld["source"]["extract"]
                )
            except AssertionError as excp:
                LOGGER.error(
                    "Failed assertion on the following field:\n" f"{pformat(fld)}"
                )
                raise excp
            value = get_adata_by_jsonpath(
                fileset_d[fld["source"]["fileSet"]["@id"]],
                fld["source"]["extract"]["jsonPath"],
            )
            LOGGER.debug(f"{fld_id} yielded {type(value)}")
            all_field_values_d[fld_id] = value
    return all_field_values_d


def resolve_references(
    all_fields_d: dict[str, dict[str, Any]],
    all_field_values_d: dict[str, Any],
) -> None:
    """Associate values with reference fields."""
    for fld_id in [elt for elt in all_fields_d if "references" in all_fields_d[elt]]:
        fld = all_fields_d[fld_id]
        ref_field_d = fld["references"]
        all_field_values_d[fld_id] = all_field_values_d[ref_field_d["field"]["@id"]]


def license_to_hf_license(license: str) -> str:
    """
    Attempt to map spdx.org license name to HuggingFace name.

    See https://huggingface.co/docs/hub/repositories-licenses for a full
    list of supported HF license strings.  If this function returns an
    invalid string the call to upload the README information will fail.
    """
    suffix = license[license.rfind("/") + 1 :]
    return suffix.lower()


def build_metadata(
    ds_json: dict[str, Any], config_list: list[dict[str, Any]]
) -> dict[str, Any]:
    """Construct the metadata that goes in the YAML block of the readme.md file."""
    return {
        "description": ds_json["schema:description"],
        "citation": ds_json["citeAs"],
        "license": license_to_hf_license(ds_json["schema:license"]),
        "tags": ds_json["schema:keywords"],
        "configs": config_list,
    }


def build_readme(ds_json: dict[str, Any], config_list: list[dict[str, Any]]) -> str:
    """Build a HF-specific README.md from the dataset's croissant JSON."""
    md_info = build_metadata(ds_json, config_list)
    LOGGER.debug(f"Metadata:\n{pformat(md_info)}")

    descr = ds_json["schema:description"].replace("[", r"\[").replace("]", r"\]")

    readme_template = Path(README_TEMPLATE_FNAME).read_text()

    with io.StringIO() as readme_fo:
        readme_fo.write(
            Template(readme_template).safe_substitute(
                {
                    "metadata": yaml.safe_dump(md_info),
                    "name": ds_json["schema:name"],
                    "description": descr,
                }
            )
        )
        return readme_fo.getvalue()


def id_to_name_hint(id_str: str) -> str:
    """
    Return an identifying recordSet name component based on an id string.

    Unfortunately the available dataset descriptive information does not
    fully distinguish between multiple files of the same type in a dataset.
    For example, multiple AnnData files may be present with filenames
    containing strings like "secondary" and "scvelo" but no distinguishing
    descriptions.  This routine is a hack specific to HuBMAP datasets to
    help distinguish the RecordSets derived from these files.
    """
    elts = []
    for key in [
        "raw",
        "secondary_analysis",
        "scvelo_annotated",
        "atac",
        "cell_by_gene",
        "cell_by_bin",
        "rna",
        "atac_cbg",
        "atac_cbb",
    ]:
        if key in id_str:
            elts.append(key)
    if elts:
        rslt = "-".join(elts)
    else:
        rslt = ""
    LOGGER.debug(f"name hint {id_str} -> {rslt}")
    return rslt


def elision_test(df: pd.DataFrame, config_name: str) -> bool:
    """Test if this DataFrame should be dropped from transcription."""
    nrows, ncols = df.shape

    # Some dataframes are just too wide for HF.  For example, we can't
    # work with a dataset that has a column for every RNA sequence.
    if ncols > ELIDE_MAX_COLS:
        LOGGER.info(f"DataFrame for {config_name} has too many columns")
        return True
    return False


def main() -> None:
    """Parse command line and carry out construction of the RO-Crate and Croissant files."""
    parser = argparse.ArgumentParser()
    parser.add_argument("target_crate", help="Croissant or crate zip to upload")
    parser.add_argument(
        "--debug",
        "-d",
        action="store_true",
        help="Enable debug logging",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Build internal data structures but do not actually upload anything to HF",
    )
    parser.add_argument(
        "--try-local-files",
        action="store_true",
        help=(
            "When opening assets, check to see if a local version exists"
            f"in {LOCAL_DATA_BASE_PATH} before loading via http"
        ),
    )
    args = parser.parse_args()
    target_crate = args.target_crate
    debug = args.debug
    dry_run = args.dry_run
    try_local = args.try_local_files

    if debug:
        LOGGER.setLevel(logging.DEBUG)
        logging.getLogger("requests").setLevel(logging.DEBUG)
        logging.getLogger("urllib3").setLevel(logging.DEBUG)
        logging.getLogger("utils.datafame_factories").setLevel(logging.DEBUG)
        logging.getLogger("utils.anndata_tools").setLevel(logging.DEBUG)
        logging.getLogger("utils.croissant_wrapper").setLevel(logging.DEBUG)
        logging.getLogger("utils.dataframe_factories").setLevel(logging.DEBUG)
        logging.getLogger("utils.mudata_tools").setLevel(logging.DEBUG)

    ds_json = read_croissant_json(target_crate)

    base_name = ds_json["schema:name"]
    repo_id = f"HuBMAP/{base_name}"

    fileset_d = data_from_filesets(ds_json, try_local)
    all_fields_d = collect_fields(ds_json)
    all_field_values_d = collect_field_values(all_fields_d, fileset_d)
    resolve_references(all_fields_d, all_field_values_d)
    config_list = []
    for record_set in ds_json.get("recordSet", []):
        rs_name = record_set["schema:name"]
        rs_id = record_set["@id"]
        name_hint = id_to_name_hint(rs_id)
        rs_transcribed = False
        rs_ds_count = 0
        for factory_type in FACTORY_TYPES:
            factory = factory_type(record_set["field"], all_field_values_d)
            if factory.test():
                for df in factory:
                    count_str = f"{int(rs_ds_count) + 1}" if rs_ds_count else ""
                    config_name = "-".join(
                        [elt for elt in [rs_name, name_hint, count_str] if elt]
                    )
                    if elision_test(df, config_name):
                        LOGGER.info(f"RecordSet {config_name} was elided")
                        continue
                    rs_transcribed = True
                    dataset = Dataset.from_pandas(df)
                    config_list.append(
                        {
                            "config_name": config_name,
                            "data_files": [
                                {"split": "train", "path": f"{config_name}/train-*"}
                            ],
                        }
                    )
                    if dry_run:
                        LOGGER.info(
                            f"Dry run ; skipping push of {repo_id} {config_name}"
                        )
                    else:
                        LOGGER.info(f"Beginning {config_name} push_to_hub")
                        dataset.push_to_hub(
                            repo_id=repo_id,
                            config_name=config_name,
                            max_shard_size="16MB",
                        )
                        LOGGER.info(
                            f"Pushed {repo_id} {config_name} to HuggingFace hub"
                        )
                    rs_ds_count += 1
        if rs_transcribed:
            LOGGER.info(
                f"{rs_ds_count} datasets were transcribed from RecordSet {rs_name} {rs_id}"
            )
        else:
            LOGGER.info(f"RecordSet {rs_name} {rs_id} was not transcribed")

    if config_list:
        config_list[0]["default"] = True  # set default data table
    readme_str = build_readme(ds_json, config_list)
    if dry_run:
        LOGGER.info("Dry run; not installing the following readme.md:")
        LOGGER.info(f"{readme_str}")
    else:
        api = HfApi()
        api.upload_file(
            path_or_fileobj=io.BytesIO(readme_str.encode("utf-8")),
            path_in_repo="README.md",
            repo_id=repo_id,
            repo_type="dataset",
        )


if __name__ == "__main__":
    main()
