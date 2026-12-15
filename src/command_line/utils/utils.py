"""Provide small utility calls."""
import hashlib

import mlcroissant as mlc
import requests

FILESET_KEYWORDS = ["id", "name", "contained_in", "includes", "encoding_formats"]

RECORDSET_KEYWORDS = ["id", "name", "description", "fields"]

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


def safe_id(base: str, key: str | None = None) -> str:
    """Work around mlcommons restrictions on id strings."""
    if key:
        if key.startswith("/"):
            id = f"{base}{key}"
        else:
            id = f"{base}/{key}"
    else:
        id = f"{base}"
    id = id.replace(" ", "--")
    return id


def rel_path_to_id(rel_path: str) -> str:
    """Provide a standard mapping from paths to ID strings."""
    return safe_id(rel_path)


def get_sha256_from_url(url: str, chunk_size: int | None = None) -> str:
    """
    Given a file URL, return the sha256 of the file.
    """
    hash = hashlib.sha256()
    if url.startswith("file://"):
        chunk_size = chunk_size or 16 * 1024 * 1024
        with open(url[len("file://") :], "rb") as fl:
            for chunk in iter(lambda: fl.read(chunk_size), b""):
                hash.update(chunk)
    else:
        chunk_size = chunk_size or 16384
        with requests.get(url, stream=True) as resp:
            resp.raise_for_status()
            for chunk in resp.iter_content(chunk_size=chunk_size):
                if chunk:
                    hash.update(chunk)
    return hash.hexdigest()
