"""Provide small utility calls."""
import hashlib

import mlcroissant as mlc
import requests

from typing import Any

MatchPairChain = list[(str, str)]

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


def prioritized_match(
        full_str: str,
        tail_str: str,
        chain_list: list[(MatchPairChain, Any)]
    ) -> Any:
    """
    Perform a prioritized match on a series of options.

    For each pair in each chain list element, the first
    element will be compared for an exact match to full_str
    and the second element will be checked to see if tail_str
    ends with that element.  If a match is found, the value
    associated with that MatchPairChain is returned.

    First, all chains in chain_list are traversed, checking
    all pairs for which neither element of the pair is None.
    
    Then all chains are traversed, checking all pairs
    for which the first element is not None and the second
    element is None, and a match on the first element alone
    constitutes a successful match.  Thus a second element
    of None is treated as a wildcard.

    Then all chains are traversed, checking all pairs
    for which the first element is None and the second
    element is not None, and a match on the second element
    alone constitutes a successful match.  Thus a first
    element of None is treated as a wildcard.

    Finally, all chains are traversed, checking for pairs
    in which both elements are None.  The function returns
    the first value associated with such a pair.  This
    value thus serves as a default result

    If all these traversals have been completed with no
    match condition found, the function returns None.
    """
    for match_chain, target in chain_list:
        for full_key, tail_key in match_chain:
            if (
                full_key is not None and tail_key is not None
                and full_key == full_str
                and tail_str.endswith(tail_key)
            ):
                return target
    for match_chain, target in chain_list:
        for full_key, tail_key in match_chain:
            if (
                full_key is not None and tail_key is None
                and full_key == full_str
            ):
                return target
    for match_chain, target in chain_list:
        for full_key, tail_key in match_chain:
            if (
                full_key is None and tail_key is not None
                and tail_str.endswith(tail_key)
            ):
                return target
    for match_chain, target in chain_list:
        for full_key, tail_key in match_chain:
            if full_key is None and tail_key is None:
                return target

    return None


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
