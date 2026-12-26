"""
folio/graph.py - FOLIO (Federated Open Legal Information Ontology) Python library

https://openlegalstandard.org/

This module provides a Python library for working with FOLIO (Federated Open Legal Information Ontology) data.

TODO: implement token caching layer in system prompt for search; need upstream support in alea-llm-client first
"""

# pylint: disable=fixme,no-member,unsupported-assignment-operation,too-many-lines,too-many-public-methods,invalid-name

# future import for self-referencing type hints
from __future__ import annotations

# imports
import asyncio
import codecs
import hashlib
import importlib.util
import json
import math
import os
import re
import threading
import time
import traceback
import unicodedata
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from copy import copy
from dataclasses import replace
from enum import Enum
from functools import lru_cache, partial, wraps
from itertools import chain, islice
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Dict, List, Literal, Optional, Protocol, Tuple, TypeVar, cast

# packages
import httpx
import lxml.etree

try:
    from alea_llm_client import BaseAIModel
except ImportError:
    BaseAIModel = None  # type: ignore[assignment,misc]

# project imports
from folio.config import (
    DEFAULT_GITHUB_API_URL,
    DEFAULT_GITHUB_OBJECT_URL,
    DEFAULT_GITHUB_REPO_BRANCH,
    DEFAULT_GITHUB_REPO_NAME,
    DEFAULT_GITHUB_REPO_OWNER,
    DEFAULT_HTTP_URL,
    DEFAULT_SOURCE_TYPE,
)
from folio.expansion import (
    DEFAULT_EXPANSION_TIMEOUT,
    DEFAULT_INCLUDE_DEFINITIONS,
    DEFAULT_MAX_EXPANSIONS,
    ExpandedSearchResult,
    search_expanded as _search_expanded,
)
from folio.iri import MAX_IRI_ATTEMPTS, generate_iri
from folio import kaos_search
from folio.fuzzy_search import FuzzyCorpus, compose_accents, phrase_rank
from folio.logger import get_logger
from folio.models import OWLClass, OWLNode, OWLObjectProperty, NSMAP


class FOLIOTypes(Enum):
    """
    Enum for FOLIO types.
    """

    ACTOR_PLAYER = "Actor / Player"
    AREA_OF_LAW = "Area of Law"
    ASSET_TYPE = "Asset Type"
    COMMUNICATION_MODALITY = "Communication Modality"
    CURRENCY = "Currency"
    DATA_FORMAT = "Data Format"
    DOCUMENT_ARTIFACT = "Document / Artifact"
    ENGAGEMENT_TERMS = "Engagement Terms"
    EVENT = "Event"
    FORUMS_VENUES = "Forums and Venues"
    GOVERNMENTAL_BODY = "Governmental Body"
    INDUSTRY = "Industry"
    LANGUAGE = "Language"
    FOLIO_TYPE = "FOLIO Type"
    LEGAL_AUTHORITIES = "Legal Authorities"
    LEGAL_ENTITY = "Legal Entity"
    LOCATION = "Location"
    MATTER_NARRATIVE = "Matter Narrative"
    MATTER_NARRATIVE_FORMAT = "Matter Narrative Format"
    OBJECTIVES = "Objectives"
    SERVICE = "Service"
    STANDARDS_COMPATIBILITY = "Standards Compatibility"
    STATUS = "Status"
    SYSTEM_IDENTIFIERS = "System Identifiers"


FOLIO_TYPE_IRIS: Dict[FOLIOTypes, str] = {
    FOLIOTypes.ACTOR_PLAYER: "R8CdMpOM0RmyrgCCvbpiLS0",
    FOLIOTypes.AREA_OF_LAW: "RSYBzf149Mi5KE0YtmpUmr",
    FOLIOTypes.ASSET_TYPE: "RCIwc6WJi6IT7xePURxsi4T",
    FOLIOTypes.COMMUNICATION_MODALITY: "R8qItBwG2pRMFhUq1HQEMnb",
    FOLIOTypes.CURRENCY: "R767niCLQVC5zIcO5WDQMSl",
    FOLIOTypes.DATA_FORMAT: "R79aItNTJQwHgR002wuX3iC",
    FOLIOTypes.DOCUMENT_ARTIFACT: "RDt4vQCYDfY0R9fZ5FNnTbj",
    FOLIOTypes.ENGAGEMENT_TERMS: "R9kmGZf5FSmFdouXWQ1Nndm",
    FOLIOTypes.EVENT: "R73hoH1RXYjBTYiGfolpsAF",
    FOLIOTypes.FORUMS_VENUES: "RBjHwNNG2ASVmasLFU42otk",
    FOLIOTypes.GOVERNMENTAL_BODY: "RBQGborh1CfXanGZipDL0Qo",
    FOLIOTypes.INDUSTRY: "RDIwFaFcH4KY0gwEY0QlMTp",
    FOLIOTypes.LANGUAGE: "RDOvAHsvY8TKJ1O1orXPM9o",
    FOLIOTypes.FOLIO_TYPE: "R8uI6AZ9vSgpAdKmfGZKfTZ",
    FOLIOTypes.LEGAL_AUTHORITIES: "RC1CZydjfH8oiM4W3rCkma3",
    FOLIOTypes.LEGAL_ENTITY: "R7L5eLIzH0CpOUE74uJvSjL",
    FOLIOTypes.LOCATION: "R9aSzp9cEiBCzObnP92jYFX",
    FOLIOTypes.MATTER_NARRATIVE: "R7ReDY2v13rer1U8AyOj55L",
    FOLIOTypes.MATTER_NARRATIVE_FORMAT: "R8ONVC8pLVJC5dD4eKqCiZL",
    FOLIOTypes.OBJECTIVES: "RlNFgB3TQfMzV26V4V7u4E",
    FOLIOTypes.SERVICE: "RDK1QEdQg1T8B5HQqMK2pZN",
    FOLIOTypes.STANDARDS_COMPATIBILITY: "RB4cFSLB4xvycDlKv73dOg6",
    FOLIOTypes.STATUS: "Rx69EnEj3H3TpcgTfUSoYx",
    FOLIOTypes.SYSTEM_IDENTIFIERS: "R8EoZh39tWmXCkmP2Xzjl6E",
}

PREFIX_LOW_UTILITY_BRANCHES = frozenset(
    {
        FOLIOTypes.LANGUAGE,
        FOLIOTypes.LOCATION,
        FOLIOTypes.STANDARDS_COMPATIBILITY,
        FOLIOTypes.SYSTEM_IDENTIFIERS,
        FOLIOTypes.MATTER_NARRATIVE,
        FOLIOTypes.CURRENCY,
        FOLIOTypes.DATA_FORMAT,
    }
)

OWL_THING = "http://www.w3.org/2002/07/owl#Thing"

# Default cache directory for the ontology
DEFAULT_CACHE_DIR: Path = Path.home() / ".folio" / "cache"

# Default maximum depth for subgraph traversal safety
DEFAULT_MAX_DEPTH: int = 16

# default max tokens to return from LLM
DEFAULT_MAX_TOKENS: int = 1024

# default max depth for parallel search
DEFAULT_SEARCH_MAX_DEPTH = 2

# minimum length for prefix search
MIN_PREFIX_LENGTH: int = 3

# Bound query-result caches so long-running processes cannot retain every unique search forever.
DEFAULT_SEARCH_CACHE_SIZE: int = 128

# Set up logger
LOGGER = get_logger(__name__)


# Ontology download limits, in seconds. The read limit covers each wait for data, not
# the whole transfer, so a slow download that keeps moving never hits it.
DOWNLOAD_TIMEOUT = httpx.Timeout(30.0, connect=10.0)

# One retry follows each delay, so a download makes at most four attempts.
DOWNLOAD_RETRY_DELAYS: Tuple[float, ...] = (1.0, 2.0, 4.0)

# Gateway errors that usually clear on their own. Never add a 4xx status here.
DOWNLOAD_RETRY_STATUSES = frozenset({502, 503, 504})

# The encoding in an XML declaration
_XML_ENCODING = re.compile(
    rb"""<\?xml\s[^>]*?\sencoding\s*=\s*["']([A-Za-z][\w.-]*)["']""", re.ASCII
)


# A byte order mark settles the encoding, whatever the server or the declaration says.
# UTF-32 comes first, because its little-endian mark begins with that of UTF-16.
_BYTE_ORDER_MARKS: Tuple[Tuple[bytes, str], ...] = (
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


def _declared_encoding(content: bytes) -> Optional[str]:
    """Return the encoding that an XML declaration names, if it can be right."""
    declaration = _XML_ENCODING.match(content)
    if declaration is None:
        return None
    name = declaration.group(1).decode("ascii")
    try:
        # The declaration must read the same in the encoding that it names.
        if declaration.group().decode(name) == declaration.group().decode("ascii"):
            return name
    except (LookupError, UnicodeError):
        pass
    LOGGER.warning("Ignoring the encoding that the ontology declares: %s", name)
    return None


def _ontology_text(response: httpx.Response) -> str:
    """
    Decode a downloaded ontology.

    As RFC 7303 sets out for XML, a byte order mark comes first, then the charset that
    the server names, then the XML declaration, then UTF-8. An encoding that cannot
    decode the whole file is passed over: GitHub, for one, calls every file UTF-8.
    """
    content = response.content
    for mark, name in _BYTE_ORDER_MARKS:
        if content.startswith(mark):
            return content.decode(name, errors="replace")

    encodings = (response.charset_encoding, _declared_encoding(content), "utf-8")
    for errors in ("strict", "replace"):
        for encoding in filter(None, encodings):
            try:
                return content.decode(encoding, errors)
            except (LookupError, UnicodeError):
                continue
    return content.decode("utf-8", errors="replace")


def _get_ontology(client: httpx.Client, url: str) -> httpx.Response:
    """
    GET the ontology, retrying transient failures.

    Timeouts, dropped connections, and HTTP 502, 503, or 504 responses are retried after
    each delay in DOWNLOAD_RETRY_DELAYS. The last attempt's exception or response reaches
    the caller. Every other status, including all 4xx, returns at once.
    """
    for delay in DOWNLOAD_RETRY_DELAYS:
        try:
            response = client.get(url)
        except (
            httpx.TimeoutException,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
        ) as e:
            reason = type(e).__name__
        else:
            if response.status_code not in DOWNLOAD_RETRY_STATUSES:
                return response
            reason = f"HTTP {response.status_code}"
        LOGGER.warning("Ontology download failed (%s); retrying in %ss", reason, delay)
        time.sleep(delay)
    return client.get(url)


# Choosing and evicting the oldest prefix entry takes several dict operations.
_PREFIX_CACHE_LOCK = threading.Lock()


def _store_prefix_cache(
    cache_map: Dict[str, List[OWLClass]], key: str, classes: List[OWLClass]
) -> None:
    """Store one prefix-search result and evict the oldest entry at capacity."""
    with _PREFIX_CACHE_LOCK:
        cache_map[key] = classes
        while len(cache_map) > DEFAULT_SEARCH_CACHE_SIZE:
            cache_map.pop(next(iter(cache_map)))


# Import each optional package on its own, so one that is absent or broken cannot
# disable the others; log if not able to.
try:
    if importlib.util.find_spec("rapidfuzz") is not None:
        import rapidfuzz
    else:
        LOGGER.warning("Disabling search functionality: rapidfuzz not found.")
        rapidfuzz = None
except ImportError as e:
    LOGGER.warning("Disabling search functionality: rapidfuzz failed: %s", e)
    rapidfuzz = None

try:
    if importlib.util.find_spec("marisa_trie") is not None:
        marisa_trie = importlib.import_module("marisa_trie")
    else:
        LOGGER.warning("Disabling search functionality: marisa_trie not found.")
        marisa_trie = None
except ImportError as e:
    LOGGER.warning("Disabling search functionality: marisa_trie failed: %s", e)
    marisa_trie = None

try:
    if importlib.util.find_spec("alea_llm_client") is not None:
        import alea_llm_client
        from alea_llm_client import get_llm_kwargs
        from alea_llm_client.llms.prompts.sections import (
            format_prompt,
            format_instructions,
        )
    else:
        LOGGER.warning("Disabling search functionality: alea_llm_client not found.")
        alea_llm_client = None
        get_llm_kwargs = None
except ImportError as e:
    LOGGER.warning("Disabling search functionality: alea_llm_client failed: %s", e)
    alea_llm_client = None
    get_llm_kwargs = None


class _PrefixTrie(Protocol):
    """The prefix lookup surface used from the optional MARISA extension."""

    def keys(self, prefix: str = "") -> List[str]: ...


# The root-level elements that FOLIO.parse_node() reads.
_DECLARATION_TAGS = frozenset(
    f"{{{NSMAP[prefix]}}}{name}"
    for prefix, name in (
        ("owl", "Class"),
        ("owl", "Ontology"),
        ("owl", "ObjectProperty"),
        ("owl", "DatatypeProperty"),
        ("owl", "AnnotationProperty"),
        ("owl", "NamedIndividual"),
        ("rdf", "Description"),
    )
)


class NotAnOntologyError(ValueError):
    """The document is well-formed XML, but it holds no RDF/XML ontology."""


LLMSearchResult = Tuple[OWLClass, int | float] | Tuple[OWLClass, int | float, str]


def _parse_relevance(value: object) -> int | float:
    """Read an LLM relevance score, scoring anything but a finite number as 0."""
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError:
            return 0
        value = int(value) if value.is_integer() else value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    # isfinite() overflows on an int too large for a float; every int is finite.
    return value if isinstance(value, int) or math.isfinite(value) else 0


def _nfc(text: str) -> str:
    """Compose the accents of a query; a missing one stays a search for nothing."""
    return compose_accents(text) or text


def _has_non_ascii(text: object) -> bool:
    """Tell whether a text can have accents; the NaN of an empty cell cannot."""
    return isinstance(text, str) and not text.isascii()


def _accent_forms(prefix: str) -> List[str]:
    """Return the text as given, then its composed and decomposed spellings."""
    if not _has_non_ascii(prefix):
        return [prefix]
    return list(
        dict.fromkeys((prefix, _nfc(prefix), unicodedata.normalize("NFD", prefix)))
    )


# pylint: disable=too-many-instance-attributes
def _capture_owl_node(node: lxml.etree._Element) -> OWLNode:
    """Copy element values without retaining or changing the source XML tree."""
    tag = node.tag
    assert isinstance(tag, str)
    text = node.text
    children: list[OWLNode] = []
    for child in node:
        if isinstance(child.tag, str):
            children.append(_capture_owl_node(child))
        elif child.tail is not None:
            # Omit non-elements, but keep their following mixed-content text.
            if children:
                previous = children[-1]
                children[-1] = replace(
                    previous, tail=(previous.tail or "") + child.tail
                )
            else:
                text = (text or "") + child.tail
    return OWLNode(tag, tuple(node.attrib.items()), text, node.tail, tuple(children))


_Method = TypeVar("_Method", bound=Callable[..., Any])


def _reads_one_ontology(method: _Method) -> _Method:
    """Run a method against one ontology, even if refresh() replaces it meanwhile.

    refresh() replaces every field at once, so a method read one ontology if the
    class list is the same before and after. If not, run it again on a view. The
    method must not change the graph or use up an iterator that a caller passed.
    """

    @wraps(method)
    def wrapper(self: "FOLIO", *args: Any, **kwargs: Any) -> Any:
        classes = self.classes
        try:
            result = method(self, *args, **kwargs)
            if classes is self.classes:
                return result
        except Exception:
            if classes is self.classes:
                raise
        return method(self._view(), *args, **kwargs)

    return cast(_Method, wrapper)


class _OntologyState:
    """Fields owned by one parsed ontology, including its derived indexes."""

    def __init__(self) -> None:
        # initialize the tree and parser
        self.tree: Optional[lxml.etree._Element] = None
        self.parser: Optional[lxml.etree.XMLParser] = None

        # ontology data structures
        self.title: Optional[str] = None
        self.description: Optional[str] = None
        self.classes: List[OWLClass] = []
        self.object_properties: List[OWLObjectProperty] = []
        self._datatype_properties: tuple[OWLNode, ...] = ()
        self._annotation_properties: tuple[OWLNode, ...] = ()
        self._named_individuals: tuple[OWLNode, ...] = ()
        self._rdf_descriptions: tuple[OWLNode, ...] = ()
        self.iri_to_index: Dict[str, int] = {}
        self.iri_to_property_index: Dict[str, int] = {}
        self.label_to_index: Dict[str, List[int]] = {}
        self.alt_label_to_index: Dict[str, List[int]] = {}
        # (class index, label) pairs whose label is only a skos:hiddenLabel
        self._hidden_only_labels: set[Tuple[int, str]] = set()
        self.property_label_to_index: Dict[str, List[int]] = {}
        self.class_edges: Dict[str, List[str]] = {}
        self._set_triple_snapshot(())
        self._label_trie: Optional[_PrefixTrie] = None
        self._lowercase_label_trie: Optional[_PrefixTrie] = None
        self._lowercase_to_original: Dict[str, List[str]] = {}
        self._prefix_cache: Dict[str, List[OWLClass]] = {}
        self._ci_prefix_cache: Dict[str, List[OWLClass]] = {}
        self._prefix_rank_bonus: List[float] = []
        self._kaos_indices = kaos_search.KaosSearchIndices()
        self._fuzzy_corpora: Dict[str, FuzzyCorpus] = {}
        self.triples: List[Tuple[str, str, str]] = []

    def _set_triple_snapshot(self, triples: Tuple[Tuple[str, str, str], ...]) -> None:
        """Replace the triple snapshot and give it fresh query indexes."""
        # Each position is indexed on first use, in graph order.
        indexes: Dict[int, Dict[str, List[Tuple[str, str, str]]]] = {}

        def matching_triples(
            position: Literal[0, 1, 2], value: str
        ) -> Sequence[Tuple[str, str, str]]:
            index = indexes.get(position)
            if index is None:
                index = {}
                for triple in triples:
                    index.setdefault(triple[position], []).append(triple)
                # Publish only a complete index to concurrent readers.
                indexes[position] = index
            return index.get(value, ())

        self._cached_triples = triples
        self._matching_triples = matching_triples


class FOLIO(_OntologyState):
    """
    FOLIO (Federated Open Legal Information Ontology) Python library

    This class provides a Python library for working with FOLIO (Federated Open Legal Information Ontology) data.
    """

    # True on the short-lived copies from _view()
    _is_view = False

    # pylint: disable=too-many-positional-arguments
    def __init__(
        self,
        source_type: str = DEFAULT_SOURCE_TYPE,
        http_url: Optional[str] = DEFAULT_HTTP_URL,
        github_repo_owner: str = DEFAULT_GITHUB_REPO_OWNER,
        github_repo_name: str = DEFAULT_GITHUB_REPO_NAME,
        github_repo_branch: str = DEFAULT_GITHUB_REPO_BRANCH,
        use_cache: bool = True,
        llm: Optional[BaseAIModel] = None,
        llm_kwargs: Optional[dict] = None,
        effort: Optional[str] = None,
        tier: Optional[str] = None,
    ) -> None:
        """
        Initialize the FOLIO ontology.

        Args:
            source_type (str): The source type for loading the ontology. Either "github" or "http".
            http_url (Optional[str]): The HTTP URL for the ontology.
            github_repo_owner (str): The owner of the GitHub repository.
            github_repo_name (str): The name of the GitHub repository.
            github_repo_branch (str): The branch of the GitHub repository.
            use_cache (bool): Whether to use the local cache
            llm (Optional[BaseAIModel]): an alea_llm_client BaseAIModel instance for searching via decoder
            llm_kwargs (Optional[dict]): Extra kwargs passed to LLM calls (e.g. reasoning_effort, service_tier).
                If effort/tier are also provided, they are merged (llm_kwargs take precedence).
            effort (Optional[str]): Universal effort level ("low", "medium", "high").
                Translates to provider-specific params via get_llm_kwargs.
            tier (Optional[str]): Universal service tier ("flex", "standard", "priority").
                Translates to provider-specific params via get_llm_kwargs.

        Returns:
            None
        """
        # store the source configuration
        self.source_type: str = source_type
        self.http_url: Optional[str] = http_url
        self.github_repo_owner: str = github_repo_owner
        self.github_repo_name: str = github_repo_name
        self.github_repo_branch: str = github_repo_branch
        self.use_cache: bool = use_cache

        super().__init__()

        # load the ontology
        LOGGER.info("Loading FOLIO ontology from %s...", source_type)
        start_time = time.time()
        owl_buffer = FOLIO.load_owl(
            source_type=source_type,
            http_url=http_url,
            github_repo_owner=github_repo_owner,
            github_repo_name=github_repo_name,
            github_repo_branch=github_repo_branch,
            use_cache=use_cache,
        )
        end_time = time.time()
        LOGGER.info("Loaded FOLIO ontology in %.2f seconds", end_time - start_time)

        # parse the ontology
        LOGGER.info("Parsing FOLIO ontology...")
        start_time = time.time()
        try:
            self.parse_owl(owl_buffer)
        except (lxml.etree.XMLSyntaxError, NotAnOntologyError):
            if not use_cache:
                raise
            self._replace_damaged_cache()
        end_time = time.time()
        LOGGER.info("Parsed FOLIO ontology in %.2f seconds", end_time - start_time)

        # store llm kwargs for search calls
        self.llm_kwargs: dict = llm_kwargs or {}

        # try to initialize a model
        self.llm: Optional[BaseAIModel] = None
        if alea_llm_client is not None:
            try:
                if llm is None:
                    self.llm = alea_llm_client.OpenAIModel(model="gpt-5.4")
                else:
                    self.llm = llm
                LOGGER.info("Initialized LLM model: %s", self.llm)

                # Merge effort/tier into llm_kwargs using provider detection
                if (
                    effort is not None or tier is not None
                ) and get_llm_kwargs is not None:
                    provider_kwargs = get_llm_kwargs(self.llm, effort=effort, tier=tier)
                    # provider_kwargs is base, llm_kwargs overrides
                    merged = {**provider_kwargs, **self.llm_kwargs}
                    self.llm_kwargs = merged

            except Exception:  # pylint: disable=broad-except
                LOGGER.warning(
                    "Failed to initialize LLM model: %s", traceback.format_exc()
                )

    def _replace_damaged_cache(self) -> None:
        """Parse a fresh download, then store it over an entry that does not parse."""
        LOGGER.warning("The cached ontology is damaged; downloading it again")
        load = partial(
            FOLIO.load_owl,
            source_type=self.source_type,
            http_url=self.http_url,
            github_repo_owner=self.github_repo_owner,
            github_repo_name=self.github_repo_name,
            github_repo_branch=self.github_repo_branch,
        )
        owl_buffer = load(use_cache=False)
        self.parse_owl(owl_buffer)
        try:
            FOLIO.save_cache(buffer=owl_buffer, **load.keywords)
        except OSError as e:
            LOGGER.warning("Could not repair the ontology cache: %s", e)

    @staticmethod
    def list_branches(
        repo_owner: str = DEFAULT_GITHUB_REPO_OWNER,
        repo_name: str = DEFAULT_GITHUB_REPO_NAME,
    ) -> List[str]:
        """
        List all branches in a GitHub repository in API order.

        For optional authentication, set the GITHUB_TOKEN or GH_TOKEN environment
        variable. A non-empty GITHUB_TOKEN takes precedence over GH_TOKEN.

        Args:
            repo_owner (str): The owner of the GitHub repository.
            repo_name (str): The name of the GitHub repository.

        Returns:
            List[str]: A list of branch names in the GitHub repository.
        """
        endpoint = httpx.URL(
            f"{DEFAULT_GITHUB_API_URL}/repos/{repo_owner}/{repo_name}/branches"
        )

        headers = {"Accept": "application/vnd.github.v3+json"}
        token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"

        branches: list[str] = []
        url = endpoint
        try:
            with httpx.Client() as client:
                LOGGER.info("Listing branches for %s/%s", repo_owner, repo_name)
                while True:
                    response = client.get(url, headers=headers)
                    response.raise_for_status()
                    branches.extend(branch["name"] for branch in response.json())

                    next_link = response.links.get("next")
                    if next_link is None:
                        return branches

                    # GitHub can use a repository ID path in its pagination links.
                    url = endpoint.copy_with(query=httpx.URL(next_link["url"]).query)
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"Error listing branches for {repo_owner}/{repo_name}"
            ) from e

    @staticmethod
    def load_cache(
        cache_path: str | Path = DEFAULT_CACHE_DIR,
        source_type: str = DEFAULT_SOURCE_TYPE,
        http_url: Optional[str] = DEFAULT_HTTP_URL,
        github_repo_owner: str = DEFAULT_GITHUB_REPO_OWNER,
        github_repo_name: str = DEFAULT_GITHUB_REPO_NAME,
        github_repo_branch: str = DEFAULT_GITHUB_REPO_BRANCH,
    ) -> Optional[str]:
        """
        Load the FOLIO ontology from a local cache.

        Args:
            cache_path (str | Path): The path to the cache directory.
            source_type (str): The source type for loading the ontology. Either "github" or "http".
            http_url (Optional[str]): The HTTP URL for the ontology.
            github_repo_owner (str): The owner of the GitHub repository.
            github_repo_name (str): The name of the GitHub repository.
            github_repo_branch (str): The branch of the GitHub repository.

        Returns:
            str | None: The raw ontology buffer, or None if the cache file does not
                exist or is not UTF-8 text.
        """
        # determine the cache file path
        if isinstance(cache_path, str):
            cache_root_path = Path(cache_path)
        else:
            cache_root_path = cache_path

        # determine the cache file name
        if source_type == "github":
            cache_key = f"{github_repo_owner}/{github_repo_name}/{github_repo_branch}"
        elif source_type == "http":
            if http_url is None:
                raise ValueError("HTTP URL must be provided for source type 'http'.")
            cache_key = http_url
        else:
            raise ValueError("Invalid source type. Must be either 'github' or 'http'.")

        # hash the cache key
        cache_key_hash = hashlib.blake2b(cache_key.encode()).hexdigest()
        cache_file_path = cache_root_path / source_type / f"{cache_key_hash}.owl"

        # create the cache directory if it does not exist
        cache_file_path.parent.mkdir(parents=True, exist_ok=True)

        # check if the cache file exists
        if cache_file_path.exists():
            LOGGER.info("Loaded ontology from cache: %s", cache_file_path)
            try:
                with cache_file_path.open("rt", encoding="utf-8") as input_file:
                    return input_file.read()
            except UnicodeDecodeError:
                LOGGER.warning("Ignoring a damaged cache file: %s", cache_file_path)
                return None

        # return None if the cache file does not exist
        LOGGER.info("Cache file does not exist: %s", cache_file_path)
        return None

    @staticmethod
    def save_cache(
        buffer: str,
        cache_path: str | Path = DEFAULT_CACHE_DIR,
        source_type: str = DEFAULT_SOURCE_TYPE,
        http_url: Optional[str] = DEFAULT_HTTP_URL,
        github_repo_owner: str = DEFAULT_GITHUB_REPO_OWNER,
        github_repo_name: str = DEFAULT_GITHUB_REPO_NAME,
        github_repo_branch: str = DEFAULT_GITHUB_REPO_BRANCH,
    ) -> None:
        """
        Save the FOLIO ontology to a local cache.

        Args:
            buffer (str): The raw ontology buffer.
            cache_path (str | Path): The path to the cache directory.
            source_type (str): The source type for loading the ontology. Either "github" or "http".
            http_url (Optional[str]): The HTTP URL for the ontology.
            github_repo_owner (str): The owner of the GitHub repository.
            github_repo_name (str): The name of the GitHub repository.
            github_repo_branch (str): The branch of the GitHub repository.
        """
        # determine the cache file path
        if isinstance(cache_path, str):
            cache_root_path = Path(cache_path)
        else:
            cache_root_path = cache_path

        # determine the cache file name
        if source_type == "github":
            cache_key = f"{github_repo_owner}/{github_repo_name}/{github_repo_branch}"
        elif source_type == "http":
            if http_url is None:
                raise ValueError("HTTP URL must be provided for source type 'http'.")
            cache_key = http_url
        else:
            raise ValueError("Invalid source type. Must be either 'github' or 'http'.")

        # hash the cache key
        cache_key_hash = hashlib.blake2b(cache_key.encode()).hexdigest()
        cache_file_path = cache_root_path / source_type / f"{cache_key_hash}.owl"

        # create the cache directory if it does not exist
        cache_file_path.parent.mkdir(parents=True, exist_ok=True)

        staging_file = NamedTemporaryFile(
            mode="wt", encoding="utf-8", dir=cache_file_path.parent, delete=False
        )
        staging_path = Path(staging_file.name)
        try:
            with staging_file:
                staging_file.write(buffer)
            staging_path.replace(cache_file_path)
        except BaseException:
            staging_path.unlink(missing_ok=True)
            raise

        LOGGER.info("Saved to cache: %s", cache_file_path)

    @staticmethod
    def load_owl_github(
        repo_owner: str = DEFAULT_GITHUB_REPO_OWNER,
        repo_name: str = DEFAULT_GITHUB_REPO_NAME,
        repo_branch: str = DEFAULT_GITHUB_REPO_BRANCH,
    ) -> str:
        """
        Load the FOLIO ontology in OWL format from a GitHub repository.

        Transient failures are retried up to three times, after 1, 2, and 4 seconds. Each
        attempt allows 10 seconds to connect and 30 seconds for each wait for data.

        Args:
            repo_owner (str): The owner of the GitHub repository.
            repo_name (str): The name of the GitHub repository.
            repo_branch (str): The branch of the GitHub repository.
        """
        # GitHub URL for the ontology file
        url = f"{DEFAULT_GITHUB_OBJECT_URL}/{repo_owner}/{repo_name}/{repo_branch}/FOLIO.owl"

        # Load the ontology from the GitHub URL
        try:
            # setup client in context handler and make the request
            with httpx.Client(timeout=DOWNLOAD_TIMEOUT) as client:
                LOGGER.info(
                    "Loading ontology from %s/%s/%s", repo_owner, repo_name, repo_branch
                )
                response = _get_ontology(client, url)

                # Check if the request was successful
                response.raise_for_status()

                # return the raw ontology buffer
                return _ontology_text(response)
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"Error loading ontology from {repo_owner}/{repo_name}/{repo_branch}"
            ) from e

    @staticmethod
    def load_owl_http(http_url: Optional[str] = DEFAULT_HTTP_URL) -> str:
        """
        Load the FOLIO ontology in OWL format from an HTTP URL.

        Transient failures are retried up to three times, after 1, 2, and 4 seconds. Each
        attempt allows 10 seconds to connect and 30 seconds for each wait for data.

        Args:
            http_url (str): The HTTP URL for the ontology.
        """
        if http_url is None:
            raise TypeError("http_url must be a string")

        # Load the ontology from the HTTP URL
        try:
            # setup client in context handler and make the request
            with httpx.Client(
                timeout=DOWNLOAD_TIMEOUT, follow_redirects=True
            ) as client:
                LOGGER.info("Loading ontology from %s", http_url)
                response = _get_ontology(client, http_url)

                # Check if the request was successful
                response.raise_for_status()

                # return the raw ontology buffer
                return _ontology_text(response)
        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"Error loading ontology from {http_url}") from e

    @staticmethod
    def load_owl(
        source_type: str = DEFAULT_SOURCE_TYPE,
        http_url: Optional[str] = DEFAULT_HTTP_URL,
        github_repo_owner: str = DEFAULT_GITHUB_REPO_OWNER,
        github_repo_name: str = DEFAULT_GITHUB_REPO_NAME,
        github_repo_branch: str = DEFAULT_GITHUB_REPO_BRANCH,
        use_cache: bool = True,
    ) -> str:
        """
        Load the FOLIO ontology in OWL format.

        Args:
            source_type (str): The source type for loading the ontology. Either "github" or "http".
            http_url (Optional[str]): The HTTP URL for the ontology.
            github_repo_owner (str): The owner of the GitHub repository.
            github_repo_name (str): The name of the GitHub repository.
            github_repo_branch (str): The branch of the GitHub repository.
            use_cache (bool): Whether to use the local cache. A cache folder that
                cannot be read or written is logged and does not stop the load.
        """
        owl_buffer: Optional[str] = None
        if use_cache:
            # Load the ontology from the cache
            try:
                owl_buffer = FOLIO.load_cache(
                    source_type=source_type,
                    http_url=http_url,
                    github_repo_owner=github_repo_owner,
                    github_repo_name=github_repo_name,
                    github_repo_branch=github_repo_branch,
                )
            except OSError as e:
                LOGGER.warning("Could not read the ontology cache: %s", e)

        if not owl_buffer:
            if source_type == "github":
                # Load the ontology from GitHub
                owl_buffer = FOLIO.load_owl_github(
                    repo_owner=github_repo_owner,
                    repo_name=github_repo_name,
                    repo_branch=github_repo_branch,
                )
            elif source_type == "http":
                if http_url is None:
                    raise ValueError(
                        "HTTP URL must be provided for source type 'http'."
                    )

                # Load the ontology from an HTTP URL
                owl_buffer = FOLIO.load_owl_http(http_url=http_url)
            else:
                raise ValueError(
                    "Invalid source type. Must be either 'github' or 'http'."
                )

            # Save the downloaded ontology; a cache hit is already on disk
            if use_cache:
                try:
                    FOLIO.save_cache(
                        buffer=owl_buffer,
                        source_type=source_type,
                        http_url=http_url,
                        github_repo_owner=github_repo_owner,
                        github_repo_name=github_repo_name,
                        github_repo_branch=github_repo_branch,
                    )
                except OSError as e:
                    LOGGER.warning("Could not write the ontology cache: %s", e)

        return owl_buffer

    @staticmethod
    @lru_cache(maxsize=DEFAULT_SEARCH_CACHE_SIZE)
    def get_ns_tag(ns: str, tag: str) -> str:
        """
        Get the namespace tag for an XML element.

        Args:
            ns (str): The namespace.
            tag (str): The tag name.

        Returns:
            str: The namespace tag.
        """
        # DO NOT use nested f-strings for this method; not supported in older Python versions.
        if ns in NSMAP:
            return "{%s}%s" % (NSMAP[ns], tag)

        return tag

    # pylint: disable=too-many-branches,too-many-statements
    def parse_owl_class(self, node: lxml.etree._Element) -> None:
        """
        Parse an OWL class in the FOLIO ontology.

        Args:
            node (lxml.etree._Element): The node element.

        Returns:
            None. A valid class joins `classes`; an invalid one is skipped.
        """
        # get the rdf:about
        iri = node.attrib.get(self.get_ns_tag("rdf", "about"), None)
        if iri is None:
            LOGGER.info("Missing IRI for OWL class: %s", node)
            return

        # initialize the OWL class
        owl_class = OWLClass(iri=iri)
        visible_alt_labels: set[str] = set()
        hidden_labels: set[str] = set()

        for child in node:
            if child.tag == self.get_ns_tag("rdfs", "label") and child.text is not None:
                # set label
                owl_class.label = child.text

                # add triple
                self.triples.append((owl_class.iri, "rdfs:label", child.text))
            elif child.tag == self.get_ns_tag("rdfs", "subClassOf"):
                # set parent class
                parent_class = child.attrib.get(
                    self.get_ns_tag("rdf", "resource"), None
                )
                if parent_class:
                    owl_class.sub_class_of.append(parent_class)

                    # add triple
                    self.triples.append(
                        (owl_class.iri, "rdfs:subClassOf", parent_class)
                    )
                # Check for owl:Restriction with seeAlso relation
                else:
                    for restriction in child.findall(
                        f".//{{{NSMAP['owl']}}}Restriction"
                    ):
                        on_property = restriction.find(
                            f".//{{{NSMAP['owl']}}}onProperty"
                        )
                        if on_property is not None:
                            property_resource = on_property.attrib.get(
                                self.get_ns_tag("rdf", "resource"), None
                            )

                            # Check if it's a seeAlso restriction
                            if (
                                property_resource
                                == "http://www.w3.org/2000/01/rdf-schema#seeAlso"
                            ):
                                some_values_from = restriction.find(
                                    f".//{{{NSMAP['owl']}}}someValuesFrom"
                                )
                                if some_values_from is not None:
                                    target_resource = some_values_from.attrib.get(
                                        self.get_ns_tag("rdf", "resource"), None
                                    )
                                    if target_resource:
                                        # Add to regular seeAlso list instead of a separate restrictions list
                                        owl_class.see_also.append(target_resource)

                                        # Add triple for the restriction
                                        self.triples.append(
                                            (
                                                owl_class.iri,
                                                "rdfs:seeAlso",
                                                target_resource,
                                            )
                                        )
            elif child.tag == self.get_ns_tag("rdfs", "isDefinedBy"):
                # set defined by
                defined_by = child.attrib.get(self.get_ns_tag("rdf", "resource"), None)
                if defined_by:
                    owl_class.is_defined_by = defined_by

                    # add triple
                    self.triples.append((owl_class.iri, "rdfs:isDefinedBy", defined_by))
                elif child.text and child.text.strip():
                    # Some isDefinedBy elements describe the origin in prose;
                    # a reference on the same class takes precedence.
                    if owl_class.is_defined_by is None:
                        owl_class.is_defined_by = child.text

                    # add triple
                    self.triples.append((owl_class.iri, "rdfs:isDefinedBy", child.text))
            elif child.tag == self.get_ns_tag("rdfs", "seeAlso"):
                # set see also
                see_also = child.attrib.get(self.get_ns_tag("rdf", "resource"), None)
                if see_also:
                    owl_class.see_also.append(see_also)

                    # add triple
                    self.triples.append((owl_class.iri, "rdfs:seeAlso", see_also))
                elif child.text:  # Handle case where seeAlso has text content
                    owl_class.see_also.append(child.text)

                    # add triple
                    self.triples.append((owl_class.iri, "rdfs:seeAlso", child.text))
            elif (
                child.tag == self.get_ns_tag("rdfs", "comment")
                and child.text is not None
            ):
                # set comment
                owl_class.comment = child.text

                # add triple
                self.triples.append((owl_class.iri, "rdfs:comment", child.text))
            elif child.tag == self.get_ns_tag("owl", "deprecated"):
                # Empty or unrecognized annotations retain the legacy true value.
                owl_class.deprecated = (child.text or "").strip() not in ("false", "0")
                self.triples.append(
                    (
                        owl_class.iri,
                        "owl:deprecated",
                        "true" if owl_class.deprecated else "false",
                    )
                )
            elif (
                child.tag == self.get_ns_tag("skos", "prefLabel")
                and child.text is not None
            ):
                # set preferred label
                owl_class.preferred_label = child.text

                # add triple
                self.triples.append((owl_class.iri, "skos:prefLabel", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "altLabel")
                and child.text is not None
            ):
                # set alternative label
                lang = child.attrib.get(self.get_ns_tag("xml", "lang"), None)
                if lang:
                    owl_class.translations[lang] = child.text
                # Always add to alternative_labels for search indexing; an equal hidden
                # label has an entry of its own (see below).
                if child.text not in visible_alt_labels:
                    owl_class.alternative_labels.append(child.text)
                visible_alt_labels.add(child.text)

                # add triple
                self.triples.append((owl_class.iri, "skos:altLabel", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "hiddenLabel")
                and child.text is not None
            ):
                # set hidden label
                owl_class.hidden_label = child.text

                # add to alternative labels
                if child.text not in hidden_labels:
                    owl_class.alternative_labels.append(child.text)
                hidden_labels.add(child.text)

                # add triple
                self.triples.append((owl_class.iri, "skos:hiddenLabel", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "definition")
                and child.text is not None
            ):
                # set definition
                owl_class.definition = child.text

                # add triple
                self.triples.append((owl_class.iri, "skos:definition", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "example")
                and child.text is not None
            ):
                # add example
                owl_class.examples.append(child.text)

                # add triple
                self.triples.append((owl_class.iri, "skos:example", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "note") and child.text is not None
            ):
                # add note
                owl_class.notes.append(child.text)

                # add triple
                self.triples.append((owl_class.iri, "skos:note", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "historyNote")
                and child.text is not None
            ):
                # set history note
                owl_class.history_note = child.text

                # add triple
                self.triples.append((owl_class.iri, "skos:historyNote", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "editorialNote")
                and child.text is not None
            ):
                # set editorial note
                owl_class.editorial_note = child.text

                # add triple
                self.triples.append((owl_class.iri, "skos:editorialNote", child.text))
            elif child.tag == self.get_ns_tag("skos", "inScheme"):
                scheme = child.attrib.get(self.get_ns_tag("rdf", "resource"), None)
                if scheme:
                    # SKOS schemes are links; text on the same class takes precedence.
                    if owl_class.in_scheme is None:
                        owl_class.in_scheme = scheme
                    # add triple
                    self.triples.append((owl_class.iri, "skos:inScheme", scheme))
                elif child.text is not None:
                    # set in scheme
                    owl_class.in_scheme = child.text
                    # add triple
                    self.triples.append((owl_class.iri, "skos:inScheme", child.text))
            elif (
                child.tag == self.get_ns_tag("dc", "identifier")
                and child.text is not None
            ):
                # set identifier
                owl_class.identifier = child.text

                # add triple
                self.triples.append((owl_class.iri, "dc:identifier", child.text))
            elif (
                child.tag == self.get_ns_tag("dc", "description")
                and child.text is not None
            ):
                # set description
                owl_class.description = child.text

                # add triple
                self.triples.append((owl_class.iri, "dc:description", child.text))
            elif child.tag == self.get_ns_tag("dc", "source"):
                source = child.attrib.get(self.get_ns_tag("rdf", "resource"), None)
                if source:
                    # Many sources are links; text on the same class takes precedence.
                    if owl_class.source is None:
                        owl_class.source = source

                    # add triple
                    self.triples.append((owl_class.iri, "dc:source", source))
                elif child.text is not None:
                    # set source
                    owl_class.source = child.text

                    # add triple
                    self.triples.append((owl_class.iri, "dc:source", child.text))
            elif (
                child.tag == self.get_ns_tag("v1", "country") and child.text is not None
            ):
                # set country
                owl_class.country = child.text

                # add triple
                self.triples.append((owl_class.iri, "v1:country", child.text))
            else:
                # raise RuntimeError(f"Unknown tag: {child.tag}")
                LOGGER.debug("Unknown tag: %s", child.tag)

        # A text in both roles is listed twice, whichever comes first, so that exports
        # can tell it from one that is only hidden. They write one hidden label, the
        # last, so list the text of any other once.
        for text in hidden_labels & visible_alt_labels - {owl_class.hidden_label}:
            owl_class.alternative_labels.reverse()
            owl_class.alternative_labels.remove(text)
            owl_class.alternative_labels.reverse()

        # skip invalid classes
        if not owl_class.is_valid() and owl_class.iri != OWL_THING:
            LOGGER.info("Invalid OWL class: %s", owl_class)
            return

        # append and update indices
        self.classes.append(owl_class)

        # update the indices
        index = len(self.classes) - 1
        self.iri_to_index[owl_class.iri] = index

        # update the label index with pref label
        if owl_class.label:
            if owl_class.label not in self.label_to_index:
                self.label_to_index[owl_class.label] = [index]
            else:
                self.label_to_index[owl_class.label].append(index)

        # update the alt label index with the preferred label, then alt labels;
        # one class can repeat a label in several of these roles
        for alt_label in dict.fromkeys(
            (owl_class.preferred_label, *owl_class.alternative_labels)
        ):
            if alt_label:
                if alt_label not in self.alt_label_to_index:
                    self.alt_label_to_index[alt_label] = [index]
                else:
                    self.alt_label_to_index[alt_label].append(index)

        visible_alt_labels.add(owl_class.preferred_label or "")
        self._hidden_only_labels.update(
            (index, hidden_label) for hidden_label in hidden_labels - visible_alt_labels
        )

    def parse_owl_object_property(self, node: lxml.etree._Element) -> None:
        """
        Parse an OWL object property in the FOLIO ontology.

        Args:
            node (lxml.etree._Element): The node element.

        Returns:
            None
        """
        # get the rdf:about
        iri = node.attrib.get(self.get_ns_tag("rdf", "about"), None)
        if iri is None:
            LOGGER.info("Missing IRI for OWL object property: %s", node)
            return

        # initialize the OWL object property
        owl_property = OWLObjectProperty(iri=iri)

        for child in node:
            if child.tag == self.get_ns_tag("rdfs", "label") and child.text is not None:
                # set label
                owl_property.label = child.text

                # add triple
                self.triples.append((owl_property.iri, "rdfs:label", child.text))
            elif child.tag == self.get_ns_tag("rdfs", "subPropertyOf"):
                # set parent property
                parent_property = child.attrib.get(
                    self.get_ns_tag("rdf", "resource"), None
                )
                if parent_property:
                    owl_property.sub_property_of.append(parent_property)

                    # add triple
                    self.triples.append(
                        (owl_property.iri, "rdfs:subPropertyOf", parent_property)
                    )
            elif child.tag == self.get_ns_tag("rdfs", "domain"):
                # set domain
                domain = child.attrib.get(self.get_ns_tag("rdf", "resource"), None)
                if domain:
                    owl_property.domain.append(domain)

                    # add triple
                    self.triples.append((owl_property.iri, "rdfs:domain", domain))
            elif child.tag == self.get_ns_tag("rdfs", "range"):
                # set range
                range_value = child.attrib.get(self.get_ns_tag("rdf", "resource"), None)
                if range_value:
                    owl_property.range.append(range_value)

                    # add triple
                    self.triples.append((owl_property.iri, "rdfs:range", range_value))
            elif child.tag == self.get_ns_tag("owl", "inverseOf"):
                # set inverse of
                inverse_of = child.attrib.get(self.get_ns_tag("rdf", "resource"), None)
                if inverse_of:
                    owl_property.inverse_of = inverse_of

                    # add triple
                    self.triples.append((owl_property.iri, "owl:inverseOf", inverse_of))
                elif child.text:
                    # Some inverseOf elements have text content instead of resource attribute
                    owl_property.inverse_of = child.text

                    # add triple
                    self.triples.append((owl_property.iri, "owl:inverseOf", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "prefLabel")
                and child.text is not None
            ):
                # set preferred label
                owl_property.preferred_label = child.text

                # add triple
                self.triples.append((owl_property.iri, "skos:prefLabel", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "altLabel")
                and child.text is not None
            ):
                # set alternative label
                owl_property.alternative_labels.append(child.text)

                # add triple
                self.triples.append((owl_property.iri, "skos:altLabel", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "definition")
                and child.text is not None
            ):
                # set definition
                owl_property.definition = child.text

                # add triple
                self.triples.append((owl_property.iri, "skos:definition", child.text))
            elif (
                child.tag == self.get_ns_tag("skos", "example")
                and child.text is not None
            ):
                # add example
                owl_property.examples.append(child.text)

                # add triple
                self.triples.append((owl_property.iri, "skos:example", child.text))
            else:
                LOGGER.debug("Unknown tag in ObjectProperty: %s", child.tag)

        # skip invalid properties
        if owl_property.label is None:
            LOGGER.info("Invalid OWL object property: %s", owl_property)
            return

        # append and update indices
        self.object_properties.append(owl_property)

        # update the indices
        index = len(self.object_properties) - 1
        self.iri_to_property_index[owl_property.iri] = index

        # update the property label index
        if owl_property.label:
            if owl_property.label not in self.property_label_to_index:
                self.property_label_to_index[owl_property.label] = [index]
            else:
                self.property_label_to_index[owl_property.label].append(index)

        # update the property label index with preferred label
        if (
            owl_property.preferred_label
            and owl_property.preferred_label != owl_property.label
        ):
            if owl_property.preferred_label not in self.property_label_to_index:
                self.property_label_to_index[owl_property.preferred_label] = [index]
            else:
                self.property_label_to_index[owl_property.preferred_label].append(index)

        # Add an edge triple for every domain/range pair to support graph traversal
        for domain in owl_property.domain:
            for range_val in owl_property.range:
                edge_triple = (domain, owl_property.label, range_val)
                if edge_triple not in self.triples:
                    self.triples.append(edge_triple)

    def parse_owl_ontology(self, node: lxml.etree._Element) -> None:
        """
        Parse an OWL ontology in the FOLIO ontology.

        Args:
            node (lxml.etree._Element): The node element.

        Returns:
            None
        """
        for child in node:
            if child.tag == self.get_ns_tag("dc", "title"):
                self.title = child.text
            elif child.tag == self.get_ns_tag("dc", "description"):
                self.description = child.text

    @property
    def datatype_properties(self) -> tuple[OWLNode, ...]:
        """Read-only snapshots of root owl:DatatypeProperty declarations, in order."""
        return self._datatype_properties

    @property
    def annotation_properties(self) -> tuple[OWLNode, ...]:
        """Read-only snapshots of root owl:AnnotationProperty declarations, in order."""
        return self._annotation_properties

    @property
    def named_individuals(self) -> tuple[OWLNode, ...]:
        """Read-only snapshots of root owl:NamedIndividual declarations, in order."""
        return self._named_individuals

    @property
    def rdf_descriptions(self) -> tuple[OWLNode, ...]:
        """Read-only snapshots of root rdf:Description declarations, in order."""
        return self._rdf_descriptions

    def parse_node(self, node: lxml.etree._Element) -> None:
        """
        Parse a node in the FOLIO ontology.

        Datatype/annotation properties, named individuals and RDF descriptions
        append detached OWLNode records to their respective collections. Their
        nested elements remain structural data, separate from classes, object
        properties, indexes and triples.

        Switch on these types:
            - owl:Class
            - owl:ObjectProperty
            - owl:DatatypeProperty
            - owl:AnnotationProperty
            - owl:NamedIndividual
            - owl:Ontology
            - rdf:Description

        Args:
            node (lxml.etree._Element): The node element.

        Returns:
            None
        """
        if node.tag == self.get_ns_tag("owl", "Class"):
            self.parse_owl_class(node)
        elif node.tag == self.get_ns_tag("owl", "Ontology"):
            self.parse_owl_ontology(node)
        elif node.tag == self.get_ns_tag("owl", "ObjectProperty"):
            self.parse_owl_object_property(node)
        elif node.tag == self.get_ns_tag("owl", "DatatypeProperty"):
            self._datatype_properties += (_capture_owl_node(node),)
        elif node.tag == self.get_ns_tag("owl", "AnnotationProperty"):
            self._annotation_properties += (_capture_owl_node(node),)
        elif node.tag == self.get_ns_tag("owl", "NamedIndividual"):
            self._named_individuals += (_capture_owl_node(node),)
        elif node.tag == self.get_ns_tag("rdf", "Description"):
            self._rdf_descriptions += (_capture_owl_node(node),)
        else:
            LOGGER.debug("Unknown node type: %s", node.tag)

    def parse_owl(self, buffer: str | bytes) -> None:
        """
        Parse the FOLIO ontology in OWL format.

        Args:
            buffer (str | bytes): The raw ontology buffer; bytes must be UTF-8.

        Returns:
            None. The parsed classes, properties, and triples join this graph.

        Raises:
            lxml.etree.XMLSyntaxError: If the buffer is not well-formed XML.
            NotAnOntologyError: If it is XML of another kind, such as a web page.
        """
        # initialize the parser
        self.parser = lxml.etree.XMLParser(
            encoding="utf-8", remove_comments=True, ns_clean=True
        )

        # parse the buffer into a tree. lxml rejects a str with an encoding
        # declaration; the parser's encoding overrides any declaration in bytes.
        data = buffer.encode("utf-8") if isinstance(buffer, str) else buffer
        tree = lxml.etree.fromstring(data, parser=self.parser)
        if tree.tag != self.get_ns_tag("rdf", "RDF") and not any(
            node.tag in _DECLARATION_TAGS for node in tree
        ):
            raise NotAnOntologyError(
                f"Not an RDF/XML ontology: the root element is <{tree.tag}>"
            )
        self.tree = tree

        # Replace metadata only after valid XML is available. Held tuples remain
        # snapshots across reparses, refreshes and direct parse_node() calls.
        self._datatype_properties = ()
        self._annotation_properties = ()
        self._named_individuals = ()
        self._rdf_descriptions = ()

        # parse node types
        for node in self.tree.iterchildren():
            self.parse_node(node)

        # build the class edges; a graph that already holds an ontology keeps its
        # links and gains only the missing ones
        linked = {parent: set(names) for parent, names in self.class_edges.items()}
        children: Dict[str, set[str]] = {}
        for owl_class in self.classes:
            for parent_class in owl_class.sub_class_of:
                # skip owl thing
                if parent_class == OWL_THING:
                    continue

                # add forward edge
                if parent_class not in self.class_edges:
                    self.class_edges[parent_class] = []
                names = linked.setdefault(parent_class, set())
                if owl_class.iri not in names:
                    names.add(owl_class.iri)
                    self.class_edges[parent_class].append(owl_class.iri)

                # add reverse edge to the parent class
                parent = self[parent_class]
                if parent is None:
                    LOGGER.warning("Parent class not found: %s", parent_class)
                    continue
                names = children.setdefault(parent.iri, set(parent.parent_class_of))
                if owl_class.iri not in names:
                    names.add(owl_class.iri)
                    parent.parent_class_of.append(owl_class.iri)

        # freeze triple tuples
        self._set_triple_snapshot(tuple(self.triples))
        self._build_prefix_rank_bonus()

        # clear prefix caches and search indexes, which describe the previous labels
        self._prefix_cache = {}
        self._ci_prefix_cache = {}
        self._kaos_indices = kaos_search.KaosSearchIndices()

        # now create the Trie for the labels in label_to_index and alt_label_to_index
        if marisa_trie is not None:
            all_labels = [
                label
                for label in list(self.label_to_index.keys())
                + list(self.alt_label_to_index.keys())
                if len(label) >= MIN_PREFIX_LENGTH
            ]
            self._label_trie = marisa_trie.Trie(all_labels)

            # build lowercase-to-original bridge dict and lowercase trie
            self._lowercase_to_original = {}
            for label in all_labels:
                folded = label.casefold()
                if folded not in self._lowercase_to_original:
                    self._lowercase_to_original[folded] = []
                self._lowercase_to_original[folded].append(label)
            self._lowercase_label_trie = marisa_trie.Trie(
                list(self._lowercase_to_original.keys())
            )

    def _build_prefix_rank_bonus(self) -> None:
        """Precompute structural scores once per parse; retain one float per class.

        Depth is the shortest path from virtual owl:Thing (parentless custom
        classes start at depth one). Missing-only ancestry and rootless cycles
        receive no depth bonus. All recognized branch ancestries count: mixed
        ordinary/low-utility membership receives no penalty.

        Direct locatedIn restrictions from distinct valid classes supply a
        bounded prominence proxy for locations, not a claim about popularity.
        Resource operands must be empty apart from whitespace, and restrictions
        cannot share a subclass edge with a named parent.
        Only the temporary XML/graph views grow with edges and references.
        """
        children: Dict[str, set[str]] = {}
        depths = {OWL_THING: 0}
        for cls in self.classes:
            for parent in cls.sub_class_of:
                children.setdefault(parent, set()).add(cls.iri)
            if not cls.sub_class_of and cls.iri != OWL_THING:
                depths[cls.iri] = 1
        pending = deque(depths)
        while pending:
            parent = pending.popleft()
            for child in children.get(parent, ()):
                depth = depths[parent] + 1
                if child not in depths or depth < depths[child]:
                    depths[child] = depth
                    pending.append(child)

        branches: Dict[str, set[FOLIOTypes]] = {}
        for branch, root in FOLIO_TYPE_IRIS.items():
            root = self.normalize_iri(root)
            if root not in self.iri_to_index:
                continue
            pending = deque([root])
            while pending:
                current = pending.popleft()
                memberships = branches.setdefault(current, set())
                if branch in memberships:
                    continue
                memberships.add(branch)
                pending.extend(children.get(current, ()))

        # Start from the few locatedIn links and check what surrounds each one;
        # visiting every class element instead takes most of this method's time.
        sources: Dict[str, set[str]] = {}
        about = self.get_ns_tag("rdf", "about")
        resource = self.get_ns_tag("rdf", "resource")
        located_in = NSMAP["rdfs"] + "locatedIn"
        assert self.tree is not None
        for on_property in self.tree.iter(self.get_ns_tag("owl", "onProperty")):
            if on_property.get(resource) != located_in:
                continue
            restriction = on_property.getparent()
            subclass = None if restriction is None else restriction.getparent()
            node = None if subclass is None else subclass.getparent()
            if (
                restriction is None
                or subclass is None
                or node is None
                or node.getparent() is not self.tree
                or restriction.tag != self.get_ns_tag("owl", "Restriction")
                or subclass.tag != self.get_ns_tag("rdfs", "subClassOf")
                or subclass.get(resource) is not None
                or node.tag != self.get_ns_tag("owl", "Class")
            ):
                continue
            source = node.get(about)
            if (
                source is None
                or source not in self.iri_to_index
                or (
                    source != OWL_THING
                    and not any(
                        label.text is not None
                        for label in node.findall("rdfs:label", NSMAP)
                    )
                )
            ):
                continue
            properties = restriction.findall("owl:onProperty", NSMAP)
            targets = restriction.findall("owl:someValuesFrom", NSMAP)
            if len(properties) != 1 or len(targets) != 1:
                continue
            if any(
                len(operand) or (operand.text or "").strip()
                for operand in properties + targets
            ):
                continue
            target = targets[0].get(resource)
            if (
                target is not None
                and target != source
                and FOLIOTypes.LOCATION in branches.get(target, ())
            ):
                sources.setdefault(target, set()).add(source)

        self._prefix_rank_bonus = []
        for cls in self.classes:
            depth = depths.get(cls.iri)
            memberships = branches.get(cls.iri, set())
            count = len(sources.get(cls.iri, ()))
            self._prefix_rank_bonus.append(
                (5 / (1 + depth) if depth is not None else 0)
                - (
                    2
                    if memberships and memberships <= PREFIX_LOW_UTILITY_BRANCHES
                    else 0
                )
                + 5 * count / (1 + count)
            )

    @_reads_one_ontology
    def get_subgraph(
        self, iri: str, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the starting class and its distinct descendants in depth-first
        discovery order.

        Args:
            iri (str): The IRI of the OWL class to start from.
            max_depth (int): The maximum number of edges to follow.
                A negative value leaves the depth unlimited.

        Returns:
            List[OWLClass]: The subgraph of the FOLIO ontology.
        """
        return self._walk_class_hierarchy(iri, max_depth, upward=False)

    @_reads_one_ontology
    def get_children(
        self, iri: str, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the distinct descendants of an OWL class in depth-first discovery order.

        Args:
            iri (str): The IRI of the OWL class to start from.
            max_depth (int): The maximum number of edges to follow.
                A negative value leaves the depth unlimited.

        Returns:
            List[OWLClass]: The children of the OWL class.
        """
        return self.get_subgraph(iri, max_depth)[1:]

    @_reads_one_ontology
    def get_parents(
        self, iri: str, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the starting class and its distinct ancestors in depth-first
        discovery order.

        Args:
            iri (str): The IRI of the OWL class to start from.
            max_depth (int): The maximum number of edges to follow.
                A negative value leaves the depth unlimited.

        Returns:
            List[OWLClass]: The parents of the OWL class.
        """
        return self._walk_class_hierarchy(iri, max_depth, upward=True)

    def _walk_class_hierarchy(
        self, iri: str, max_depth: int, *, upward: bool
    ) -> List[OWLClass]:
        result: List[OWLClass] = []
        best_depth: Dict[int, int] = {}
        pending = [(iri, 0)]
        unlimited = max_depth < 0

        while pending:
            current, depth = pending.pop()
            index = self.iri_to_index.get(self._known_iri(current))
            if index is None:
                continue

            # A shorter path can reach more neighbors within the depth limit.
            previous_depth = best_depth.get(index)
            if previous_depth is not None and (unlimited or depth >= previous_depth):
                continue
            best_depth[index] = depth
            owl_class = self.classes[index]
            if previous_depth is None:
                result.append(owl_class)
            if depth == max_depth:
                continue

            links = owl_class.sub_class_of if upward else owl_class.parent_class_of
            pending.extend((link, depth + 1) for link in reversed(links))

        return result

    @staticmethod
    @lru_cache(maxsize=DEFAULT_SEARCH_CACHE_SIZE)
    def normalize_iri(iri: str) -> str:
        """
        Normalize an IRI by removing the FOLIO prefix or by handling legacy IRIs.

        Args:
            iri (str): The IRI to normalize.

        Returns:
            str: The normalized IRI.
        """
        if iri.startswith("https://folio.openlegalstandard.org/"):
            return iri

        # Legacy support for SOLI URLs
        # Legacy support - redirect old URLs
        if iri.startswith("https://soli.openlegalstandard.org/"):
            return iri.replace(
                "https://soli.openlegalstandard.org/",
                "https://folio.openlegalstandard.org/",
            )

        if iri.startswith("folio:"):
            iri = iri[len("folio:") :]

        # Legacy support for 'soli:' prefix
        if iri.startswith("soli:"):
            iri = iri[len("soli:") :]

        if iri.startswith("lmss:"):
            iri = iri[len("lmss:") :]

        if iri.startswith("http://lmss.sali.org/"):
            iri = iri[len("http://lmss.sali.org/") :]

        if iri.count("/") == 0:
            return f"https://folio.openlegalstandard.org/{iri}"

        return iri

    def _view(self) -> "FOLIO":
        """Return a shallow copy that keeps the present ontology, for several reads.

        The copy shares every index and cache with this graph. Copying the fields
        is one dictionary update, as is the replacement in refresh(), so a view
        never mixes two ontologies.
        """
        if self._is_view:
            return self
        view = object.__new__(type(self))
        vars(view).update(vars(self))
        view._is_view = True
        return view

    def _known_iri(self, iri: str) -> str:
        """Return the IRI as given if a class has it, or else its normalized form.

        normalize_iri() reads an IRI without a slash as a short FOLIO name, so an
        ontology that uses another form, such as urn:example:lease, needs the first.
        """
        return iri if iri in self.iri_to_index else self.normalize_iri(iri)

    def __contains__(self, item: str) -> bool:
        """
        Check if an OWL class is in the FOLIO ontology.

        Args:
            item (str): The IRI of the OWL class.

        Returns:
            bool: True if the OWL class is in the ontology, False otherwise.
        """
        # one read of the field, which refresh() can replace; see _known_iri()
        index = self.iri_to_index
        return item in index or self.normalize_iri(item) in index

    def __getitem__(self, item: str | int) -> Optional[OWLClass]:
        """
        Get an OWL class by index (int) or IRI (str).

        Args:
            item (str | int): The index or IRI of the OWL class.

        Returns:
            OWLClass | None: The OWL class, or None if the class is not found.
        """
        if isinstance(item, int):
            try:
                return self.classes[item]
            except IndexError:
                return None
        elif isinstance(item, str):
            # refresh() replaces both fields at once: an index belongs to the
            # list if the list is the same before and after reading the index.
            while True:
                classes = self.classes
                index = self.iri_to_index.get(self._known_iri(item), None)
                if classes is self.classes:
                    return None if index is None else classes[index]
        else:
            raise TypeError("Invalid item type. Must be str or int.")

    def get_property(self, item: str | int) -> Optional[OWLObjectProperty]:
        """
        Get an OWL object property by index (int) or IRI (str).

        Args:
            item (str | int): The index or IRI of the OWL object property.

        Returns:
            OWLObjectProperty | None: The OWL object property, or None if not found.
        """
        if isinstance(item, int):
            try:
                return self.object_properties[item]
            except IndexError:
                return None
        elif isinstance(item, str):
            # see __getitem__() and _known_iri()
            while True:
                properties = self.object_properties
                index = self.iri_to_property_index.get(item, None)
                if index is None:
                    index = self.iri_to_property_index.get(
                        self.normalize_iri(item), None
                    )
                if properties is self.object_properties:
                    return None if index is None else properties[index]
        else:
            raise TypeError("Invalid item type. Must be str or int.")

    @_reads_one_ontology
    def get_by_label(
        self, label: str, include_alt_labels: bool = False
    ) -> List[OWLClass]:
        """
        Get an OWL class by label.

        Args:
            label (str): The label of the OWL class.
            include_alt_labels (bool): Whether to include alternative labels.

        Returns:
            List[OWLClass]: The distinct OWL classes with the given label.
        """
        index_maps = [self.label_to_index]
        if include_alt_labels:
            index_maps.append(self.alt_label_to_index)

        return [
            self.classes[index]
            for index in dict.fromkeys(
                index
                for index_map in index_maps
                for form in _accent_forms(label)
                for index in index_map.get(form, ())
            )
        ]

    @_reads_one_ontology
    def get_properties_by_label(self, label: str) -> List[OWLObjectProperty]:
        """
        Get OWL object properties by label.

        Args:
            label (str): The label of the OWL object property.

        Returns:
            List[OWLObjectProperty]: The list of OWL object properties with the given label.
        """
        return [
            self.object_properties[index]
            for index in dict.fromkeys(
                index
                for form in _accent_forms(label)
                for index in self.property_label_to_index.get(form, ())
            )
        ]

    @_reads_one_ontology
    def get_by_alt_label(
        self, alt_label: str, include_hidden_labels: bool = True
    ) -> List[OWLClass]:
        """
        Get an OWL class by alternative label.

        Args:
            alt_label (str): The alternative label of the OWL class.
            include_hidden_labels (bool): Whether to include classes that have
                the label only as a hidden label. The default also includes
                classes that have it as their primary label.

        Returns:
            List[OWLClass]: The distinct OWL classes with the given alternative label.
        """
        forms = _accent_forms(alt_label)
        matches = (
            index
            for form in forms
            for index in self.alt_label_to_index.get(form, ())
            if include_hidden_labels or (index, form) not in self._hidden_only_labels
        )
        if include_hidden_labels:
            matches = chain(
                matches,
                (
                    index
                    for form in forms
                    for index in self.label_to_index.get(form, ())
                ),
            )

        return [self.classes[index] for index in dict.fromkeys(matches)]

    def refresh(self) -> None:
        """
        Refresh the FOLIO ontology, retaining the live graph if refresh raises.

        When the graph uses the disk cache, the refreshed ontology replaces the
        cached one, so later graphs load it too.

        Other threads can keep using the graph. Each lookup, traversal, search, or
        query that overlaps the refresh reads either the old ontology or the new one.

        Returns:
            None
        """
        # load the ontology
        LOGGER.info("Refreshing FOLIO ontology with use_cache=False...")
        start_time = time.time()
        owl_buffer = FOLIO.load_owl(
            source_type=self.source_type,
            http_url=self.http_url,
            github_repo_owner=self.github_repo_owner,
            github_repo_name=self.github_repo_name,
            github_repo_branch=self.github_repo_branch,
            use_cache=False,
        )
        end_time = time.time()
        LOGGER.info("Refreshed FOLIO ontology in %.2f seconds", end_time - start_time)

        # parse the ontology
        LOGGER.info("Parsing FOLIO ontology...")
        start_time = time.time()
        # Keep the parser's method dispatch and give it fresh ontology fields.
        candidate = copy(self)
        fresh_state = vars(_OntologyState())
        vars(candidate).update(fresh_state)
        candidate.parse_owl(owl_buffer)
        vars(self).update({field: vars(candidate)[field] for field in fresh_state})
        end_time = time.time()
        LOGGER.info("Parsed FOLIO ontology in %.2f seconds", end_time - start_time)

        # store only an ontology that parsed
        if self.use_cache:
            try:
                FOLIO.save_cache(
                    buffer=owl_buffer,
                    source_type=self.source_type,
                    http_url=self.http_url,
                    github_repo_owner=self.github_repo_owner,
                    github_repo_name=self.github_repo_name,
                    github_repo_branch=self.github_repo_branch,
                )
            except OSError as e:
                LOGGER.warning("Could not cache the refreshed ontology: %s", e)

    def search_by_prefix(
        self, prefix: str, case_sensitive: bool = False
    ) -> List[OWLClass]:
        """
        Search primary and alternative labels by prefix, ordered by relevance.

        A class's best matching label determines its score. Primary labels
        always precede aliases; within each group exact matches precede prefix
        matches. Bounded secondary scores favor shorter matching labels and
        shallower ontology depth, penalize exclusively low-utility branches
        (PREFIX_LOW_UTILITY_BRANCHES), and favor locations referenced by more
        distinct classes through direct locatedIn restrictions. This last term
        is an ontology prominence proxy, not measured popularity. Unknown
        depth and unclassified branches are neutral. Ties use canonical IRI.
        Both case modes retain separate bounded 128-entry result caches.

        Args:
            prefix (str): The prefix to search for.
            case_sensitive (bool): If True, match original-case labels exactly.
                If False (default), match case-insensitively via a parallel
                lowercase trie.

        Returns:
            List[OWLClass]: A fresh list of OWL classes whose labels start with
                the prefix, sorted by descending relevance with no duplicates.
                Callers can modify the list independently.
        """
        # A cached result is one read; only a new search needs a view.
        cached = (
            self._prefix_cache.get(prefix)
            if case_sensitive
            else self._ci_prefix_cache.get(prefix.casefold())
        )
        if cached is not None:
            return list(cached)
        graph = self._view()
        if case_sensitive:
            return list(graph._search_by_prefix_sensitive(prefix))
        return list(graph._search_by_prefix_insensitive(prefix))

    def _rank_prefix_matches(
        self, keys: Iterable[str], prefix: str, case_sensitive: bool
    ) -> List[OWLClass]:
        """Rank each class by its best matching primary or alias occurrence.

        Score = 1000 * primary + 100 * exact + 20 / (1 + key length)
        + 5 / (1 + known depth) - 2 * exclusively low-utility membership
        + 5 * location references / (1 + location references).

        Unknown depth contributes zero. Structural terms are precomputed at
        parse time. Secondary terms span at most 32 points, so primary always
        beats alias and exact beats prefix within either provenance tier.
        Exactness and length use casefolded text in insensitive mode. Ties use
        canonical IRI, then class index, independent of backend enumeration.
        """
        scores: Dict[int, float] = {}
        prefix = _nfc(prefix)
        for key in set(keys):
            normalized = _nfc(key if case_sensitive else key.casefold())
            lexical = 100 * (normalized == prefix) + 20 / (1 + len(normalized))
            for index_map, primary in (
                (self.label_to_index, True),
                (self.alt_label_to_index, False),
            ):
                for index in index_map.get(key, ()):
                    score = 1000 * primary + lexical + self._prefix_rank_bonus[index]
                    scores[index] = max(scores.get(index, float("-inf")), score)
        indices = sorted(
            scores, key=lambda index: (-scores[index], self.classes[index].iri, index)
        )
        return [self.classes[index] for index in indices]

    def _search_by_prefix_sensitive(self, prefix: str) -> List[OWLClass]:
        # A refresh during this search replaces the cache; keep old results out of it.
        cache_map = self._prefix_cache
        cached = cache_map.get(prefix)
        if cached is not None:
            return cached

        forms = _accent_forms(prefix)
        if self._label_trie is not None:
            trie = self._label_trie
            keys: Iterable[str] = (key for form in forms for key in trie.keys(form))
        else:
            keys = (
                label
                for label in chain(self.label_to_index, self.alt_label_to_index)
                if label.startswith(tuple(forms))
            )
        classes = self._rank_prefix_matches(keys, prefix, case_sensitive=True)
        _store_prefix_cache(cache_map, prefix, classes)
        return classes

    def _search_by_prefix_insensitive(self, prefix: str) -> List[OWLClass]:
        folded = prefix.casefold()
        cache_map = self._ci_prefix_cache
        cached = cache_map.get(folded)
        if cached is not None:
            return cached

        forms = _accent_forms(folded)
        if marisa_trie is not None and self._lowercase_label_trie is not None:
            trie = self._lowercase_label_trie
            original_keys = (
                original
                for form in forms
                for key in trie.keys(form)
                for original in self._lowercase_to_original.get(key, ())
            )
        else:
            original_keys = (
                label
                for label in chain(self.label_to_index, self.alt_label_to_index)
                if label.casefold().startswith(tuple(forms))
            )
        classes = self._rank_prefix_matches(original_keys, folded, case_sensitive=False)
        _store_prefix_cache(cache_map, folded, classes)
        return classes

    @staticmethod
    @lru_cache(maxsize=DEFAULT_SEARCH_CACHE_SIZE)
    def _basic_search(
        query: str,
        search_list: Tuple[Optional[str], ...],
        limit: int = 10,
        search_type: Literal["string", "token"] = "string",
    ) -> List[Tuple[str, int | float, int]]:
        """
        Basic search function using rapidfuzz.

        Args:
            query (str): The search query.
            search_list (List[str]): The list of strings to search.
            limit (int): The maximum number of results to return.
            search_type (str): The type of search to perform. Either "string" or "token".

        Returns:
            List[Tuple[str, int | float, int]]: The list of search results with
                the string, the search score, and the index.
        """
        if rapidfuzz is None:
            raise RuntimeError(
                "search extra must be installed to use search functions: pip install folio-python[search]"
            )
        if search_type == "string":
            return sorted(
                rapidfuzz.process.extract(
                    query,
                    search_list,
                    scorer=rapidfuzz.fuzz.WRatio,
                    processor=rapidfuzz.utils.default_process,
                    limit=limit,
                ),
                # sort first by score, then by length of text
                key=lambda x: (-x[1], len(x[0])),
            )

        # Any shared word, even "of", scores 100 here, so thousands of texts can tie.
        # Compare whole texts to order the ties before cutting them to the limit.
        if isinstance(search_list, FuzzyCorpus) and limit > 0:
            closest = search_list.closest_with_shared_word(query, limit)
            if closest is not None:
                return closest

        # Too few texts share a word, so weaker matches fill the page.
        hits = rapidfuzz.process.extract(
            query,
            search_list,
            scorer=rapidfuzz.fuzz.partial_token_set_ratio,
            processor=rapidfuzz.utils.default_process,
            limit=None,
        )
        lowest_score = hits[min(limit, len(hits)) - 1][1] if hits else 0
        hits = [hit for hit in hits if hit[1] >= lowest_score]
        similarity = {
            index: score
            for _, score, index in rapidfuzz.process.extract(
                query,
                {index: text for text, _, index in hits},
                scorer=rapidfuzz.fuzz.token_set_ratio,
                processor=rapidfuzz.utils.default_process,
                limit=None,
            )
        }
        # A definition usually opens with its own term, so among equal similarities
        # prefer one that defines the query, then the earliest use of it.
        process = rapidfuzz.utils.default_process
        phrase = process(query or "")
        return sorted(
            hits,
            key=lambda x: (
                -x[1],
                -similarity.get(x[2], 0),
                phrase_rank(phrase, process(x[0])),
                len(x[0]),
                x[2],
            ),
        )[:limit]

    def _shared_corpus(
        self, name: str, texts: Tuple[Optional[str], ...]
    ) -> FuzzyCorpus:
        """Return one prepared corpus for equal texts, so searches share its work."""
        shared = self._fuzzy_corpora.get(name)
        if shared is None or shared.source != texts:
            shared = self._fuzzy_corpora[name] = FuzzyCorpus(texts)
        return shared

    @_reads_one_ontology
    def search_by_label(
        self, label: str, include_alt_labels: bool = True, limit: int = 10
    ) -> List[Tuple[OWLClass, int | float]]:
        """
        Search for an OWL class by label.

        Args:
            label (str): The label to search for.
            include_alt_labels (bool): Whether to include alternative labels.
            limit (int): The maximum number of distinct classes to return.
                Zero or a negative value returns an empty list.

        Returns:
            List[Tuple[OWLClass, int | float]]: The list of search results with
                the OWL class and the search score (0-100, higher is better,
                best first).

        When the optional ``kaos`` extra (kaos-nlp-core, Python >= 3.13) is
        installed, a GIL-releasing BM25 index is used instead of RapidFuzz;
        see :mod:`folio.kaos_search`.
        """
        # use the kaos-nlp-core trigram BM25 index when installed
        if kaos_search.kaos_enabled():
            return self._kaos_search_by_label(label, include_alt_labels, limit)

        # check if we can search
        if rapidfuzz is None:
            raise RuntimeError(
                "search extra must be installed to use search functions: pip install folio-python[search]"
            )

        if limit <= 0:
            return []

        labels = (
            tuple(chain(self.label_to_index, self.alt_label_to_index))
            if include_alt_labels
            else tuple(self.label_to_index)
        )
        search_labels = self._shared_corpus(
            "all labels" if include_alt_labels else "primary labels", labels
        )

        def find(count: int) -> List[Tuple[str, int | float, int]]:
            """Search composed text, then restore each label's own spelling."""
            return [
                (labels[index], score, index)
                for _, score, index in self._basic_search(
                    _nfc(label), search_labels, limit=count
                )
            ]

        results: list[tuple[OWLClass, int | float, int]] = []
        seen_classes: set[str] = set()
        fetch = kaos_search.overfetch(limit)
        hits = find(fetch)
        ranked = sorted(hits, key=lambda hit: (-hit[1], hit[2]))
        while True:
            # Skip aliases of classes already returned before filling open slots.
            remaining = limit - len(results)
            batch = list(
                islice(
                    (
                        hit
                        for hit in ranked
                        if any(
                            label_class.iri not in seen_classes
                            for label_class in self.get_by_label(
                                hit[0], include_alt_labels
                            )
                        )
                    ),
                    remaining,
                )
            )
            if len(batch) < remaining and len(hits) == fetch:
                # Those aliases used up the page, so read further down the ranking.
                fetch *= 4
                hits = find(fetch)
                ranked = sorted(hits, key=lambda hit: (-hit[1], hit[2]))
                continue

            for search_label, score, _ in sorted(
                batch, key=lambda hit: (-hit[1], len(hit[0]))
            ):
                for label_class in self.get_by_label(search_label, include_alt_labels):
                    if label_class.iri in seen_classes:
                        continue
                    seen_classes.add(label_class.iri)
                    results.append((label_class, score, len(search_label)))
                    if len(results) == limit:
                        break
                if len(results) == limit:
                    break

            if len(results) == limit or len(batch) < remaining:
                break

        # Apply _basic_search's tie rule across batches as well.
        results.sort(key=lambda hit: (-hit[1], hit[2]))
        # RapidFuzz still fills the page when nothing matches, with scores of zero.
        return [(label_class, score) for label_class, score, _ in results if score > 0]

    @_reads_one_ontology
    def search_by_definition(
        self, definition: str, limit: int = 10
    ) -> List[Tuple[OWLClass, int | float]]:
        """
        Search for an OWL class by definition.

        Args:
            definition (str): The definition to search for.
            limit (int): The maximum number of results to return. Zero or a
                negative value returns an empty list.

        Returns:
            List[Tuple[OWLClass, int | float]]: The list of search results with
                the OWL class and the search score (0-100, higher is better,
                best first). RapidFuzz gives any shared word 100; equal scores
                are ordered by similarity to the whole definition. If that is
                equal too, a definition of the query itself comes first, then
                the definitions that use the whole query earliest.

        When the optional ``kaos`` extra (kaos-nlp-core, Python >= 3.13) is
        installed, a GIL-releasing BM25 index is used instead of RapidFuzz;
        see :mod:`folio.kaos_search`.
        """
        # use the kaos-nlp-core BM25 index when installed
        if kaos_search.kaos_enabled():
            return self._kaos_search_by_definition(definition, limit)

        # check if we can search
        if rapidfuzz is None:
            raise RuntimeError(
                "search extra must be installed to use search functions: pip install folio-python[search]"
            )

        if limit <= 0:
            return []

        # one entry per class; RapidFuzz skips the classes without a definition
        class_definitions = self._shared_corpus(
            "definitions", tuple([c.definition for c in self.classes])
        )

        # use basic rapidfuzz convenience function for this
        results = []
        for _, score, search_index in self._basic_search(
            _nfc(definition), class_definitions, limit=limit, search_type="token"
        ):
            # RapidFuzz still fills the page when nothing matches; drop those hits.
            if score <= 0:
                break
            results.append((self.classes[search_index], score))
            if len(results) >= limit:
                break

        return results

    def _kaos_search_by_label(
        self, label: str, include_alt_labels: bool, limit: int
    ) -> List[Tuple[OWLClass, int | float]]:
        """Label search backed by the kaos-nlp-core trigram BM25 index."""
        # a missing query finds nothing, as in the RapidFuzz search
        if limit <= 0 or not label:
            return []

        def source() -> List[str]:
            if not include_alt_labels:
                return list(self.label_to_index.keys())
            return list(self.label_to_index.keys()) + list(
                self.alt_label_to_index.keys()
            )

        index = self._kaos_indices.labels(include_alt_labels, source)
        query_words = kaos_search.tokenize_words(label)
        fetch = kaos_search.overfetch(limit)
        candidates: List[Tuple[OWLClass, int | float]] = []
        seen_classes = set()
        for search_label, score in index.search(label, fetch):
            for label_class in self.get_by_label(
                search_label, include_alt_labels=include_alt_labels
            ):
                if label_class.iri not in seen_classes:
                    seen_classes.add(label_class.iri)
                    candidates.append((label_class, score))
            if len(candidates) >= fetch:
                break

        # One alt label can be shared by many classes (e.g. "Bankruptcy" on
        # "Time Records - Bankruptcy", "Wages Motion", ...), and they all tie on
        # score. Within a score, put classes whose primary label matches the
        # query first; the stable sort keeps BM25 order otherwise.
        def primary_rank(cls: OWLClass) -> int:
            words = kaos_search.tokenize_words(cls.label or "")
            if words == query_words:
                return 0
            if query_words and words[: len(query_words)] == query_words:
                return 1
            if query_words and set(query_words) <= set(words):
                return 2
            return 3

        candidates.sort(key=lambda item: (-item[1], primary_rank(item[0])))
        return candidates[:limit]

    def _kaos_search_by_definition(
        self, definition: str, limit: int
    ) -> List[Tuple[OWLClass, int | float]]:
        """Definition search backed by the kaos-nlp-core word BM25 index."""
        # a missing query finds nothing, as in the RapidFuzz search
        if limit <= 0 or not definition:
            return []

        def source() -> List[Tuple[int, str]]:
            return [
                (i, c.definition)
                for i, c in enumerate(self.classes)
                if c.definition and c.definition.strip()
            ]

        index = self._kaos_indices.definitions(source)
        return [
            (self.classes[class_index], score)
            for class_index, score in index.search(definition, limit)
        ]

    def format_classes_for_llm(
        self,
        owl_classes: List[OWLClass],
    ) -> str:
        """
        Format a list of OWL classes for an LLM.

        Args:
            owl_classes (List[OWLClass]): The list of OWL classes.

        Returns:
            str: The formatted LLM input.
        """
        graph = self._view()
        formatted_classes = []
        for owl_class in owl_classes:
            parents = [graph[parent_iri] for parent_iri in owl_class.sub_class_of]
            fields = {
                "iri": owl_class.iri,
                "label": owl_class.label,
                "preferred_label": owl_class.preferred_label,
                "definition": owl_class.definition,
                "alt_labels": owl_class.alternative_labels,
                "parents": [
                    parent.preferred_label or parent.label
                    for parent in parents
                    if parent is not None
                ],
            }
            formatted_classes.append(json.dumps({k: v for k, v in fields.items() if v}))
        return "\n".join(formatted_classes)

    async def search_by_llm(
        self,
        query: str,
        search_set: List[OWLClass],
        limit: int = 10,
        scale: int = 10,
        include_reason: bool = False,
    ) -> List[LLMSearchResult]:
        """
        Search for an OWL class by LLM.

        Args:
            query (str): The query to search for.
            search_set (List[OWLClass]): The list of OWL classes to search.
            limit (int): The maximum number of results to return. Zero or a
                negative value returns an empty list without calling the LLM.
            scale (int): The scale for the LLM relevancy scoring.
            include_reason (bool): Whether to include the reason for the search.

        Returns:
            List[LLMSearchResult]: The list of search results with
                the OWL class and score, plus the explanation when include_reason is True.
        """
        # skip if we don't have llm
        if self.llm is None:
            raise RuntimeError(
                "search extra must be installed to use llm search functions: pip install folio-python[search]"
            )

        if limit <= 0:
            return []

        # The ontology may be refreshed while the model answers; keep to this one.
        graph = self._view()

        # the prompt and the result filter both read the set, so keep one-shot iterables
        search_set = list(search_set)

        # set up instructions based on args
        instructions = [
            "Think carefully about the intent and context of the QUERY.",
            f"Score the relevance of the ITEMS above to the QUERY below on a scale from 1 to {scale}.",
            "Only score items that are directly relevant to the query.",
            f"Include up to the {limit} most relevant items.",
            "Include a brief explanation for why you believe each item is relevant."
            if include_reason
            else "",
            "Return the items identified by iri in order from most relevant to least relevant.",
            "If there are no relevant items, return an empty list.",
            "Respond in JSON.  Carefully adhere to the SCHEMA below.",
        ]

        # set up the schema
        if include_reason:
            schema = """{"results": [{"iri": string, "relevance": integer, "explanation": string}]}"""
        else:
            schema = """{"results": [{"iri": string, "relevance": integer}]}"""

        # format the prompt
        prompt = format_prompt(
            {
                "items": graph.format_classes_for_llm(search_set),
                "instructions": format_instructions(
                    [
                        instruction
                        for instruction in instructions
                        if len(instruction.strip()) > 0
                    ]
                ),
                "query": query,
                "schema": schema,
            }
        )

        # get the response
        try:
            llm_response = await self.llm.json_async(
                prompt,
                system="You are a legal knowledge management platform searching for relevant items in a taxonomy.\n"
                "Always respond in JSON according to SCHEMA.",
                **self.llm_kwargs,
            )
            llm_response_data = llm_response.data

            # parse the results
            if isinstance(llm_response_data, dict) and "results" in llm_response_data:
                llm_results = llm_response_data["results"]
            elif isinstance(llm_response_data, list):
                llm_results = llm_response_data
            else:
                llm_results = []

            # filter and return the results, skipping malformed items and
            # classes that the model named from outside the search set
            offered_iris = {owl_class.iri for owl_class in search_set}
            seen_iris = set()
            search_results: List[LLMSearchResult] = []
            for result in llm_results if isinstance(llm_results, list) else []:
                if not isinstance(result, dict):
                    continue
                iri = result.get("iri", None)
                if (
                    isinstance(iri, str)
                    and iri not in seen_iris
                    and iri in offered_iris
                    and (owl_class := graph[iri]) is not None
                ):
                    seen_iris.add(iri)
                    relevance = _parse_relevance(result.get("relevance", 0))
                    if include_reason:
                        search_results.append(
                            (
                                owl_class,
                                relevance,
                                result.get("explanation", ""),
                            )
                        )
                    else:
                        search_results.append((owl_class, relevance))

            return sorted(search_results, key=lambda x: -x[1])[:limit]
        except Exception as e:
            LOGGER.error("Error searching with LLM: %s", traceback.format_exc())
            raise RuntimeError("Error searching with LLM.") from e

    async def parallel_search_by_llm(
        self,
        query: str,
        search_sets: Optional[List[List[OWLClass]]] = None,
        limit: int = 10,
        scale: int = 10,
        include_reason: bool = False,
        max_depth: int = DEFAULT_SEARCH_MAX_DEPTH,
    ) -> List[LLMSearchResult]:
        """
        Parallel search using gather() pattern across one or more search sets.

        Args:
            query (str): The query to search for.
            search_sets (List[List[OWLClass]]): The list of search sets to search; if None, use all classes.
            limit (int): The maximum number of results to return. Zero or a
                negative value returns an empty list without calling the LLM.
            scale (int): The scale for the LLM relevancy scoring.
            include_reason (bool): Whether to include the reason for the search.
            max_depth (int): The maximum depth to search for classes if search_sets is None.

        Returns:
            List[LLMSearchResult]: The list of search results with
                the OWL class and score, plus the explanation when include_reason is True.
                A class found in several search sets appears once, with its best score.
        """
        # skip if we don't have llm
        if self.llm is None:
            raise RuntimeError(
                "search extra must be installed to use llm search functions: pip install folio-python[search]"
            )

        if limit <= 0:
            return []

        # every search set must come from the same ontology
        graph = self._view()

        # get the search sets
        if search_sets is None:
            search_sets = list(graph.get_folio_branches(max_depth=max_depth).values())

        # get the responses
        try:
            # gather across the search sets
            search_set_results = await asyncio.gather(
                *[
                    graph.search_by_llm(
                        query,
                        search_set,
                        limit=limit,
                        scale=scale,
                        include_reason=include_reason,
                    )
                    for search_set in search_sets
                ]
            )

            # flatten the results and sort again
            search_results = sorted(
                [
                    search_result
                    for search_set_result in search_set_results
                    for search_result in search_set_result
                ],
                key=lambda x: -x[1],
            )

            # A class can sit in several branches; keep only its best result.
            distinct_results: Dict[str, LLMSearchResult] = {}
            for search_result in search_results:
                distinct_results.setdefault(search_result[0].iri, search_result)

            return list(distinct_results.values())[:limit]
        except Exception as e:
            LOGGER.error("Error searching with LLM: %s", traceback.format_exc())
            raise RuntimeError("Error searching with LLM.") from e

    async def search_expanded(
        self,
        query: str,
        limit: int = 10,
        include_definitions: bool = DEFAULT_INCLUDE_DEFINITIONS,
        max_expansions: int = DEFAULT_MAX_EXPANSIONS,
        timeout: float = DEFAULT_EXPANSION_TIMEOUT,
    ) -> ExpandedSearchResult:
        """
        Search with LLM query expansion and reciprocal rank fusion.

        The LLM rewrites ``query`` into up to ``max_expansions`` synonyms and legal
        terms of art; the original query and every expansion are searched with
        ``search_by_label`` (and ``search_by_definition``, at half weight, unless
        ``include_definitions=False``), and the ranked lists are merged by IRI with
        score-weighted reciprocal rank fusion (k=60; original query weighted 2x;
        later expansions weighted less).  Expansions are cached per normalised
        query.  If the LLM is unavailable, fails, times out or returns garbage,
        this degrades to plain label search and does not raise.

        Args:
            query (str): The natural-language query.
            limit (int): The maximum number of results to return. Zero or a
                negative value returns no hits without calling the LLM.
            include_definitions (bool): Whether to also search definitions.
            max_expansions (int): Maximum LLM expansions (0-10; 0 disables the LLM).
            timeout (float): Hard timeout in seconds for the LLM call.

        Returns:
            ExpandedSearchResult: ``hits`` (class, score, matched_via), the
                ``expansions`` used, and ``expansion_source`` ("llm", "cache", "none").
        """
        return await _search_expanded(
            self,
            query,
            limit=limit,
            include_definitions=include_definitions,
            max_expansions=max_expansions,
            timeout=timeout,
        )

    def get_all_properties(self) -> List[OWLObjectProperty]:
        """
        Get all OWL object properties in the ontology.

        Returns:
            List[OWLObjectProperty]: A list of all OWL object properties.
        """
        return self.object_properties.copy()

    def __iter__(self) -> Iterator[OWLClass]:
        """
        Iterate over the classes in the FOLIO ontology.

        Returns:
            Iterator[OWLClass]: The classes in graph order.
        """
        return iter(self.classes)

    def __len__(self) -> int:
        """
        Get the number of classes in the FOLIO ontology.

        Returns:
            int: The number of classes in the FOLIO ontology.
        """
        return len(self.classes)

    def __str__(self) -> str:
        """
        Get the string representation of the FOLIO ontology.

        Returns:
            str: The string representation of the FOLIO ontology.
        """
        if self.source_type == "github":
            return f"FOLIO <{self.source_type}/{self.github_repo_owner}/{self.github_repo_name}/{self.github_repo_branch}>"

        if self.source_type == "http":
            return f"FOLIO <{self.source_type}/{self.http_url}>"

        return "FOLIO <unknown>"

    def get_player_actors(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the player actors in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of player actors.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.ACTOR_PLAYER], max_depth=max_depth
        )

    def get_areas_of_law(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the areas of law in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of areas of law.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.AREA_OF_LAW], max_depth=max_depth
        )

    def get_asset_types(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the asset types in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of asset types.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.ASSET_TYPE], max_depth=max_depth
        )

    def get_communication_modalities(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the communication modalities in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of communication modalities.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.COMMUNICATION_MODALITY], max_depth=max_depth
        )

    @_reads_one_ontology
    def get_folio_branches(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> Dict[FOLIOTypes, List[OWLClass]]:
        """
        Get the FOLIO branches in the FOLIO ontology.

        Returns:
            Dict[FOLIOTypes, List[OWLClass]]: The classes of each branch.
        """
        return {
            folio_type: self.get_children(folio_type_iri, max_depth=max_depth)
            for folio_type, folio_type_iri in FOLIO_TYPE_IRIS.items()
        }

    def get_currencies(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the currencies in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of currencies.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.CURRENCY], max_depth=max_depth
        )

    def get_data_formats(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the data formats in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of data formats.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.DATA_FORMAT], max_depth=max_depth
        )

    def get_document_artifacts(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the document artifacts in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of document artifacts.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.DOCUMENT_ARTIFACT], max_depth=max_depth
        )

    def get_engagement_terms(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the engagement terms in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of engagement terms.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.ENGAGEMENT_TERMS], max_depth=max_depth
        )

    def get_events(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the events in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of events.
        """
        return self.get_children(FOLIO_TYPE_IRIS[FOLIOTypes.EVENT], max_depth=max_depth)

    def get_forum_venues(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the forum venues in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of forum venues.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.FORUMS_VENUES], max_depth=max_depth
        )

    def get_governmental_bodies(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the governmental bodies in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of governmental bodies.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.GOVERNMENTAL_BODY], max_depth=max_depth
        )

    def get_industries(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the industries in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of industries.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.INDUSTRY], max_depth=max_depth
        )

    def get_languages(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the languages in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of languages.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.LANGUAGE], max_depth=max_depth
        )

    def get_folio_types(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the FOLIO types in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of FOLIO types.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.FOLIO_TYPE], max_depth=max_depth
        )

    def get_legal_authorities(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the legal authorities in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of legal authorities.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.LEGAL_AUTHORITIES], max_depth=max_depth
        )

    def get_legal_entities(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the legal entities in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of legal entities.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.LEGAL_ENTITY], max_depth=max_depth
        )

    def get_locations(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the locations in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of locations.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.LOCATION], max_depth=max_depth
        )

    def get_matter_narratives(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the matter narratives in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of matter narratives.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.MATTER_NARRATIVE], max_depth=max_depth
        )

    def get_matter_narrative_formats(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the matter narrative formats in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of matter narrative formats.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.MATTER_NARRATIVE_FORMAT], max_depth=max_depth
        )

    def get_objectives(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the objectives in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of objectives.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.OBJECTIVES], max_depth=max_depth
        )

    def get_services(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the services in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of services.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.SERVICE], max_depth=max_depth
        )

    def get_standards_compatibilities(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the standards compatibilities in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of standards compatibilities.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.STANDARDS_COMPATIBILITY], max_depth=max_depth
        )

    def get_statuses(self, max_depth: int = DEFAULT_MAX_DEPTH) -> List[OWLClass]:
        """
        Get the statuses in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of statuses.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.STATUS], max_depth=max_depth
        )

    def get_system_identifiers(
        self, max_depth: int = DEFAULT_MAX_DEPTH
    ) -> List[OWLClass]:
        """
        Get the system identifiers in the FOLIO ontology.

        Returns:
            List[OWLClass]: The list of system identifiers.
        """
        return self.get_children(
            FOLIO_TYPE_IRIS[FOLIOTypes.SYSTEM_IDENTIFIERS], max_depth=max_depth
        )

    def get_triples_by_subject(self, subject: str) -> List[Tuple[str, str, str]]:
        """
        Get triples by subject.

        Args:
            subject (str): The subject to filter by.

        Returns:
            List[Tuple[str, str, str]]: A fresh list of matching triples in graph
                order. Callers can modify the list independently.
        """
        return list(self._matching_triples(0, subject))

    def get_triples_by_predicate(self, predicate: str) -> List[Tuple[str, str, str]]:
        """
        Get triples by predicate.

        Args:
            predicate (str): The predicate to filter by.

        Returns:
            List[Tuple[str, str, str]]: A fresh list of matching triples in graph
                order. Callers can modify the list independently.
        """
        return list(self._matching_triples(1, predicate))

    def get_triples_by_object(self, obj: str) -> List[Tuple[str, str, str]]:
        """
        Get triples by object.

        Args:
            obj (str): The object to filter by.

        Returns:
            List[Tuple[str, str, str]]: A fresh list of matching triples in graph
                order. Callers can modify the list independently.
        """
        return list(self._matching_triples(2, obj))

    @_reads_one_ontology
    def query(
        self,
        label: Optional[str] = None,
        definition: Optional[str] = None,
        alt_label: Optional[str] = None,
        example: Optional[str] = None,
        any_text: Optional[str] = None,
        branch: str | FOLIOTypes | None = None,
        parent_iri: Optional[str] = None,
        has_children: Optional[bool] = None,
        deprecated: bool = False,
        country: Optional[str] = None,
        match_mode: str = "substring",
        limit: int = 20,
    ) -> List[OWLClass]:
        """
        Query classes with composable text and structural filters.

        Text filters (optional; supplied filters must all match):
            label: Match against rdfs:label.
            definition: Match against skos:definition.
            alt_label: Match against skos:altLabel entries.
            example: Match against skos:example entries.
            any_text: Match against all text fields (label, definition, alt_labels, examples, notes, comment).

        Structural filters:
            branch: Limit results to a taxonomy branch (a FOLIOTypes member, its value, or its name).
            parent_iri: Only classes that are descendants of this IRI (transitive subClassOf).
            has_children: If True, only non-leaf classes. If False, only leaf classes.
            deprecated: If True, include deprecated classes. Default False excludes them.
            country: Match against mads:country field.

        Control:
            match_mode: "substring" (default), "exact", "regex", or "fuzzy".
            limit: Maximum results to return (default 20). Zero or a negative
                value returns an empty list without scanning the graph.

        Returns:
            List[OWLClass]: Matching classes in stored iteration order, up to limit.
        """
        if limit <= 0:
            return []

        import re as _re

        # Pre-compute branch set if branch filter specified
        branch_iris: Optional[set] = None
        if branch is not None:
            # Try to resolve branch name to a FOLIOTypes enum
            branch_type = None
            branch_name = branch.name if isinstance(branch, FOLIOTypes) else branch
            for ft in FOLIOTypes:
                if (
                    ft.name.lower() == branch_name.lower()
                    or ft.value.lower() == branch_name.lower()
                ):
                    branch_type = ft
                    break
            if branch_type is not None and branch_type in FOLIO_TYPE_IRIS:
                branch_classes = self.get_children(
                    FOLIO_TYPE_IRIS[branch_type], max_depth=DEFAULT_MAX_DEPTH
                )
                branch_iris = {c.iri for c in branch_classes}
            else:
                return []  # Unknown branch

        # Pre-compute ancestor set if parent_iri filter specified
        ancestor_iris: Optional[set] = None
        if parent_iri is not None:
            descendants = self.get_children(parent_iri, max_depth=DEFAULT_MAX_DEPTH)
            ancestor_iris = {c.iri for c in descendants}

        def _text_match(text: Optional[str], pattern: str) -> bool:
            if text is None:
                return False
            if match_mode != "regex" and _has_non_ascii(pattern):
                text, pattern = _nfc(text), _nfc(pattern)
            if match_mode == "exact":
                return text == pattern
            elif match_mode == "substring":
                return pattern.lower() in text.lower()
            elif match_mode == "regex":
                return bool(_re.search(pattern, text, _re.IGNORECASE))
            elif match_mode == "fuzzy":
                if rapidfuzz is None:
                    raise RuntimeError("search extra required for fuzzy matching")
                score = rapidfuzz.fuzz.partial_ratio(pattern.lower(), text.lower())
                return score >= 70
            return False

        def _list_match(items: List[str], pattern: str) -> bool:
            return any(_text_match(item, pattern) for item in items)

        results = []
        for cls in self.classes:
            # Structural filters (fast rejection)
            if not deprecated and cls.deprecated:
                continue
            if branch_iris is not None and cls.iri not in branch_iris:
                continue
            if ancestor_iris is not None and cls.iri not in ancestor_iris:
                continue
            if has_children is True and not cls.parent_class_of:
                continue
            if has_children is False and cls.parent_class_of:
                continue
            if country is not None and not _text_match(cls.country, country):
                continue

            # Text filters (any specified filter must match)
            text_matched = True

            if label is not None and not _text_match(cls.label, label):
                text_matched = False
            if (
                text_matched
                and definition is not None
                and not _text_match(cls.definition, definition)
            ):
                text_matched = False
            if (
                text_matched
                and alt_label is not None
                and not _list_match(cls.alternative_labels, alt_label)
            ):
                text_matched = False
            if (
                text_matched
                and example is not None
                and not _list_match(cls.examples, example)
            ):
                text_matched = False
            if text_matched and any_text is not None:
                # Check all text fields
                if not (
                    _text_match(cls.label, any_text)
                    or _text_match(cls.definition, any_text)
                    or _list_match(cls.alternative_labels, any_text)
                    or _list_match(cls.examples, any_text)
                    or _list_match(cls.notes, any_text)
                    or _text_match(cls.comment, any_text)
                    or _text_match(cls.description, any_text)
                ):
                    text_matched = False

            if not text_matched:
                continue

            results.append(cls)
            if len(results) >= limit:
                break

        return results

    @_reads_one_ontology
    def query_properties(
        self,
        label: Optional[str] = None,
        definition: Optional[str] = None,
        domain_iri: Optional[str] = None,
        range_iri: Optional[str] = None,
        has_inverse: Optional[bool] = None,
        match_mode: str = "substring",
        limit: int = 20,
    ) -> List[OWLObjectProperty]:
        """
        Query object properties with composable text and structural filters.

        Text filters:
            label: Match against rdfs:label.
            definition: Match against skos:definition.

        Structural filters:
            domain_iri: Only properties whose domain includes this class IRI.
            range_iri: Only properties whose range includes this class IRI.
            has_inverse: If True, only properties with inverses. If False, only without.

        Control:
            match_mode: "substring" (default), "exact", "regex", or "fuzzy".
            limit: Maximum results to return (default 20). Zero or a negative
                value returns an empty list without scanning the graph.

        Returns:
            List[OWLObjectProperty]: Matching properties in stored iteration order, up to limit.
        """
        if limit <= 0:
            return []

        import re as _re

        # A property can name a class that the ontology does not declare, so the IRI
        # as given counts as well.
        domains = {domain_iri, self._known_iri(domain_iri)} if domain_iri else None
        ranges = {range_iri, self._known_iri(range_iri)} if range_iri else None

        def _text_match(text: Optional[str], pattern: str) -> bool:
            if text is None:
                return False
            if match_mode != "regex" and _has_non_ascii(pattern):
                text, pattern = _nfc(text), _nfc(pattern)
            if match_mode == "exact":
                return text == pattern
            elif match_mode == "substring":
                return pattern.lower() in text.lower()
            elif match_mode == "regex":
                return bool(_re.search(pattern, text, _re.IGNORECASE))
            elif match_mode == "fuzzy":
                if rapidfuzz is None:
                    raise RuntimeError("search extra required for fuzzy matching")
                score = rapidfuzz.fuzz.partial_ratio(pattern.lower(), text.lower())
                return score >= 70
            return False

        results = []
        for prop in self.object_properties:
            # Structural filters
            if domains is not None and domains.isdisjoint(prop.domain):
                continue
            if ranges is not None and ranges.isdisjoint(prop.range):
                continue
            if has_inverse is True and not prop.inverse_of:
                continue
            if has_inverse is False and prop.inverse_of:
                continue

            # Text filters
            if label is not None and not _text_match(prop.label, label):
                continue
            if definition is not None and not _text_match(prop.definition, definition):
                continue

            results.append(prop)
            if len(results) >= limit:
                break

        return results

    @_reads_one_ontology
    def find_connections(
        self,
        subject_class: str | OWLClass,
        property_name: str | OWLObjectProperty | None = None,
        object_class: str | OWLClass | None = None,
    ) -> List[Tuple[OWLClass, OWLObjectProperty, OWLClass]]:
        """
        Find all instances where a property connects specific classes.

        This method allows finding semantic connections between classes using object properties.
        You can specify any combination of subject, property, and/or object to filter the results.

        Args:
            subject_class (str | OWLClass): The subject class IRI or OWLClass instance.
            property_name (str | OWLObjectProperty | None): The property name, IRI, or OWLObjectProperty instance.
                                                            An IRI or instance selects one property.
                                                            A label or None can match multiple properties.
            object_class (str | OWLClass | None): The object class IRI or OWLClass instance.
                                                  If None, returns connections to any object class.

        Returns:
            List[Tuple[OWLClass, OWLObjectProperty, OWLClass]]: List of triples containing the
                                                                subject class, property, and object class.
        """
        # Normalize inputs to IRIs
        subject_iri = (
            subject_class.iri
            if isinstance(subject_class, OWLClass)
            else self._known_iri(subject_class)
        )

        property_reference = (
            property_name.iri
            if isinstance(property_name, OWLObjectProperty)
            else property_name
        )
        selected_property = None
        if property_reference is not None:
            if not isinstance(property_reference, str):
                raise TypeError("property_name must be a string or OWLObjectProperty")
            property_index = self.iri_to_property_index.get(property_reference)
            selected_property = self.get_property(
                property_reference if property_index is None else property_index
            )
        if isinstance(property_name, OWLObjectProperty) and selected_property is None:
            return []
        property_label = (
            selected_property.label
            if selected_property is not None
            else property_reference
        )

        if object_class is not None:
            object_iri = (
                object_class.iri
                if isinstance(object_class, OWLClass)
                else self._known_iri(object_class)
            )
        else:
            object_iri = None

        subject = self[subject_iri]
        if subject is None:
            return []

        connections = []
        seen: set[tuple[str, str]] = set()
        for _, label, target_iri in self._matching_triples(0, subject_iri):
            if property_label is not None and label != property_label:
                continue
            if object_iri is not None and target_iri != object_iri:
                continue
            target = self[target_iri]
            if target is None:
                continue

            properties = (
                [selected_property]
                if selected_property is not None
                else self.get_properties_by_label(label)
            )
            for prop in properties:
                connection_key = (prop.iri, target_iri)
                if (
                    connection_key in seen
                    or prop.label != label
                    or subject_iri not in prop.domain
                    or target_iri not in prop.range
                ):
                    continue
                seen.add(connection_key)
                connections.append((subject, prop, target))

        return connections

    def generate_iri(self) -> str:
        """
        Generate a new IRI for the FOLIO ontology.

        The scheme is "R" followed by base62 of 127 random bits, which is what
        the great majority of published FOLIO concepts already use. See
        folio.iri for the derivation and for the note on the previous
        base64url-derived scheme.

        Returns:
            str: The new IRI.
        """
        return generate_iri(self.iri_to_index, max_attempts=MAX_IRI_ATTEMPTS)
