"""
OWL class/property models and immutable structural metadata for the FOLIO package.
"""

# pylint: disable=fixme,no-member,unsupported-assignment-operation,too-many-lines,too-many-public-methods

# imports
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Any

# packages
import lxml.etree
from pydantic import BaseModel, Field

# Default values for configuration
NSMAP: Dict[Optional[str], str] = {
    None: "https://folio.openlegalstandard.org/",
    "dc": "http://purl.org/dc/elements/1.1/",
    "v1": "http://www.loc.gov/mads/rdf/v1#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "folio": "https://folio.openlegalstandard.org/",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "xml": "http://www.w3.org/XML/1998/namespace",
}


_ABSOLUTE_IRI = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:\S+")


def _is_iri(value: str) -> bool:
    """Tell a link from prose: an absolute IRI has a scheme and no whitespace."""
    return _ABSOLUTE_IRI.fullmatch(value) is not None


@dataclass(frozen=True, slots=True)
class OWLNode:
    """Detached, read-only XML element snapshot, without RDF inference.

    Tags and attribute names use expanded ``{namespace}local`` names. Immutable
    tuples preserve attribute pairs and child order, including repeated predicates.
    Text and tail retain whitespace; namespace prefix spelling is not preserved.
    """

    tag: str
    attributes: tuple[tuple[str, str], ...] = ()
    text: Optional[str] = None
    tail: Optional[str] = None
    children: tuple["OWLNode", ...] = ()

    @property
    def iri(self) -> Optional[str]:
        """The literal rdf:about value, or None for nodes without one."""
        return dict(self.attributes).get(f"{{{NSMAP['rdf']}}}about")


class OWLObjectProperty(BaseModel):
    """
    OWLObjectProperty model for the FOLIO package, which represents an OWL object property
    that connects two instances/classes in the ontology.
    """

    iri: str = Field(..., description="{http://www.w3.org/2002/07/owl#}ObjectProperty")
    label: Optional[str] = Field(
        None, description="{http://www.w3.org/2000/01/rdf-schema#}label"
    )
    sub_property_of: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2000/01/rdf-schema#}subPropertyOf",
    )
    domain: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2000/01/rdf-schema#}domain",
    )
    range: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2000/01/rdf-schema#}range",
    )
    inverse_of: Optional[str] = Field(
        None, description="{http://www.w3.org/2002/07/owl#}inverseOf"
    )
    preferred_label: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}prefLabel"
    )
    alternative_labels: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2004/02/skos/core#}altLabel",
    )
    definition: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}definition"
    )
    examples: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2004/02/skos/core#}example",
    )

    def is_valid(self) -> bool:
        """
        Check if the OWL property is valid.

        Returns:
            bool: True if the OWL property is valid, False otherwise.
        """
        return self.label is not None

    def __str__(self) -> str:
        return f"OWLObjectProperty(label={self.label}, iri={self.iri})"


class OWLClass(BaseModel):
    """
    OWLClass model for the FOLIO package, which represents an OWL class in the FOLIO
    ontology/taxonomy style.

    TODO: think about future-proofing for next-gen roadmap.
    """

    iri: str = Field(..., description="{http://www.w3.org/2002/07/owl#}Class")
    label: Optional[str] = Field(
        None, description="{http://www.w3.org/2000/01/rdf-schema#}label"
    )
    sub_class_of: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2000/01/rdf-schema#}subClassOf",
    )
    parent_class_of: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2000/01/rdf-schema#}subClassOf",
    )
    is_defined_by: Optional[str] = Field(
        None, description="{http://www.w3.org/2000/01/rdf-schema#}isDefinedBy"
    )
    see_also: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2000/01/rdf-schema#}seeAlso",
    )
    comment: Optional[str] = Field(
        None, description="{http://www.w3.org/2000/01/rdf-schema#}comment"
    )
    deprecated: bool = Field(
        False, description="{http://www.w3.org/2002/07/owl#}deprecated"
    )
    preferred_label: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}prefLabel"
    )
    alternative_labels: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2004/02/skos/core#}altLabel",
    )
    translations: Dict[str, str] = Field(
        default_factory=dict, description="translations from other languages"
    )
    hidden_label: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}hiddenLabel"
    )
    definition: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}definition"
    )
    examples: List[str] = Field(
        default_factory=list,
        description="{http://www.w3.org/2004/02/skos/core#}example",
    )
    notes: List[str] = Field(
        default_factory=list, description="{http://www.w3.org/2004/02/skos/core#}note"
    )
    history_note: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}historyNote"
    )
    editorial_note: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}editorialNote"
    )
    in_scheme: Optional[str] = Field(
        None, description="{http://www.w3.org/2004/02/skos/core#}inScheme"
    )
    identifier: Optional[str] = Field(
        None, description="{http://purl.org/dc/elements/1.1/}identifier"
    )
    description: Optional[str] = Field(
        None, description="{http://purl.org/dc/elements/1.1/}description"
    )
    source: Optional[str] = Field(
        None, description="{http://purl.org/dc/elements/1.1/}source"
    )
    country: Optional[str] = Field(
        None, description="{http://www.loc.gov/mads/rdf/v1#}country"
    )

    def is_valid(self) -> bool:
        """
        Check if the OWL class is valid.

        Returns:
            bool: True if the OWL class is valid, False otherwise.
        """
        return self.label is not None

    def __str__(self) -> str:
        return f"OWLClass(label={self.label}, iri={self.iri})"

    def _declared_alt_labels(self) -> List[tuple[str, Optional[str]]]:
        """List each skos:altLabel once, with its language if it is a translation."""
        # alternative_labels also holds the text of the hidden label and of every
        # translation, so export each of those once, in its own role.
        untagged_labels = list(self.alternative_labels)
        if self.hidden_label in untagged_labels:
            untagged_labels.reverse()
            untagged_labels.remove(self.hidden_label)
            untagged_labels.reverse()
        languages: Dict[str, List[str]] = {}
        for lang, translation in sorted(self.translations.items()):
            languages.setdefault(translation, []).append(lang)
        alt_labels: List[tuple[str, Optional[str]]] = []
        for alt_label in untagged_labels:
            alt_labels.extend(
                (alt_label, lang) for lang in languages.pop(alt_label, [None])
            )
        for translation, langs in languages.items():
            alt_labels.extend((translation, lang) for lang in langs)
        return alt_labels

    # pylint: disable=not-an-iterable
    def to_owl_element(self) -> lxml.etree._Element:
        """
        Convert the OWL class to an XML element.

        Returns:
            lxml.etree._Element: The XML element representing the OWL class.
        """
        # create the XML element
        owl_class = lxml.etree.Element(f"{{{NSMAP['owl']}}}Class", nsmap=NSMAP)

        # set the IRI
        owl_class.set(f"{{{NSMAP['rdf']}}}about", self.iri)

        # add the subClassOf elements
        for sub_class_of in self.sub_class_of:
            sub_class_of_element = lxml.etree.Element(
                f"{{{NSMAP['rdfs']}}}subClassOf", nsmap=NSMAP
            )
            sub_class_of_element.set(f"{{{NSMAP['rdf']}}}resource", sub_class_of)
            owl_class.append(sub_class_of_element)

        # add the isDefinedBy element
        if self.is_defined_by:
            is_defined_by_element = lxml.etree.Element(
                f"{{{NSMAP['rdfs']}}}isDefinedBy", nsmap=NSMAP
            )
            if _is_iri(self.is_defined_by):
                is_defined_by_element.set(
                    f"{{{NSMAP['rdf']}}}resource", self.is_defined_by
                )
            else:
                is_defined_by_element.text = self.is_defined_by
            owl_class.append(is_defined_by_element)

        # We no longer need to handle seeAlso restrictions separately since all seeAlso
        # relationships are now in the main see_also list

        # add the label element
        if self.label is not None:
            label_element = lxml.etree.Element(f"{{{NSMAP['rdfs']}}}label", nsmap=NSMAP)
            label_element.text = self.label
            owl_class.append(label_element)

        # add the alt label elements, with xml:lang on translations
        for alt_label, alt_lang in self._declared_alt_labels():
            alt_label_element = lxml.etree.Element(
                f"{{{NSMAP['skos']}}}altLabel", nsmap=NSMAP
            )
            alt_label_element.text = alt_label
            if alt_lang is not None:
                alt_label_element.set(f"{{{NSMAP['xml']}}}lang", alt_lang)
            owl_class.append(alt_label_element)

        # add the seeAlso elements
        for see_also in self.see_also:
            see_also_element = lxml.etree.Element(
                f"{{{NSMAP['rdfs']}}}seeAlso", nsmap=NSMAP
            )
            # If it looks like a URI, add it as a resource attribute
            if see_also.startswith("http"):
                see_also_element.set(f"{{{NSMAP['rdf']}}}resource", see_also)
            else:
                see_also_element.text = see_also
            owl_class.append(see_also_element)

        # add the hidden label
        if self.hidden_label:
            hidden_label_element = lxml.etree.Element(
                f"{{{NSMAP['skos']}}}hiddenLabel", nsmap=NSMAP
            )
            hidden_label_element.text = self.hidden_label
            owl_class.append(hidden_label_element)

        # add the preferred label
        if self.preferred_label:
            preferred_label_element = lxml.etree.Element(
                f"{{{NSMAP['skos']}}}prefLabel", nsmap=NSMAP
            )
            preferred_label_element.text = self.preferred_label
            owl_class.append(preferred_label_element)

        # add the definition element
        if self.definition:
            definition_element = lxml.etree.Element(
                f"{{{NSMAP['skos']}}}definition", nsmap=NSMAP
            )
            definition_element.text = self.definition
            owl_class.append(definition_element)

        # add the examples elements
        for example in self.examples:
            example_element = lxml.etree.Element(
                f"{{{NSMAP['skos']}}}example", nsmap=NSMAP
            )
            example_element.text = example
            owl_class.append(example_element)

        # add the comment element
        if self.comment:
            comment_element = lxml.etree.Element(
                f"{{{NSMAP['rdfs']}}}comment", nsmap=NSMAP
            )
            comment_element.text = self.comment
            owl_class.append(comment_element)

        if self.deprecated:
            deprecated_element = lxml.etree.SubElement(
                owl_class, f"{{{NSMAP['owl']}}}deprecated"
            )
            deprecated_element.set(
                f"{{{NSMAP['rdf']}}}datatype", f"{NSMAP['xsd']}boolean"
            )
            deprecated_element.text = "true"

        # add the note elements
        for note in self.notes:
            note_element = lxml.etree.Element(f"{{{NSMAP['skos']}}}note", nsmap=NSMAP)
            note_element.text = note
            owl_class.append(note_element)

        # add the remaining single-valued annotations
        for prefix, name, value in (
            ("skos", "historyNote", self.history_note),
            ("skos", "editorialNote", self.editorial_note),
            ("dc", "identifier", self.identifier),
            ("dc", "description", self.description),
            ("v1", "country", self.country),
        ):
            if value:
                annotation = lxml.etree.SubElement(
                    owl_class, f"{{{NSMAP[prefix]}}}{name}"
                )
                annotation.text = value

        # add the scheme and source, which are links or text
        for prefix, name, value in (
            ("skos", "inScheme", self.in_scheme),
            ("dc", "source", self.source),
        ):
            if value:
                annotation = lxml.etree.SubElement(
                    owl_class, f"{{{NSMAP[prefix]}}}{name}"
                )
                if _is_iri(value):
                    annotation.set(f"{{{NSMAP['rdf']}}}resource", value)
                else:
                    annotation.text = value

        # return the XML element
        return owl_class

    def to_owl_xml(self) -> str:
        """
        Convert the OWL class to an XML string.

        Returns:
            str: The XML string representing the OWL class.
        """
        # convert the XML element to a string
        return lxml.etree.tostring(
            self.to_owl_element(), pretty_print=True, encoding="utf-8"
        ).decode("utf-8")

    # pylint: disable=too-many-branches,too-many-statements
    def to_markdown(self) -> str:
        """
        Convert the OWL class to a markdown string.

        Returns:
            str: The markdown string representing the OWL class.
        """
        # create the markdown string
        markdown = f"# {self.label}\n\n"

        # add IRI
        markdown += f"**IRI:** {self.iri}\n\n"

        markdown += "## Labels\n\n"

        # add preferred label
        if self.preferred_label:
            markdown += f"**Preferred Label:** {self.preferred_label}\n\n"

        # add list of alternative labels
        if self.alternative_labels:
            markdown += "**Alternative Labels:**\n"
            for alt_label in self.alternative_labels:
                markdown += f"\n- {alt_label}"
            markdown += "\n\n"

        # add list of translations
        if self.translations:
            markdown += "**Translations:**\n"
            for lang, translation in sorted(self.translations.items()):
                markdown += f"\n- {lang}: {translation}"
            markdown += "\n\n"

        # add hidden label
        if self.hidden_label:
            markdown += f"**Hidden Label:** {self.hidden_label}\n\n"

        # add definition
        if self.definition:
            markdown += "## Definition\n\n"
            markdown += f"{self.definition}\n\n"

        # add examples
        if self.examples:
            markdown += "## Examples\n\n"
            for example in self.examples:
                markdown += f"- {example}\n"
            markdown += "\n"

        # add subClassOf
        if self.sub_class_of:
            markdown += "## Sub Class Of\n\n"
            for sub_class_of in self.sub_class_of:
                markdown += f"- {sub_class_of}\n"
            markdown += "\n"

        # add parentClassOf
        if self.parent_class_of:
            markdown += "## Parent Class Of\n\n"
            for parent_class_of in self.parent_class_of:
                markdown += f"- {parent_class_of}\n"
            markdown += "\n"

        # add isDefinedBy
        if self.is_defined_by:
            markdown += f"**Is Defined By:** {self.is_defined_by}\n\n"

        # add seeAlso
        if self.see_also:
            markdown += "## See Also\n\n"
            for see_also in self.see_also:
                markdown += f"- {see_also}\n"
            markdown += "\n"

        # add comment
        if self.comment:
            markdown += f"**Comment:** {self.comment}\n\n"

        # add deprecated
        markdown += f"**Deprecated:** {self.deprecated}\n\n"

        # add notes
        if self.notes:
            markdown += "## Notes\n\n"
            for note in self.notes:
                markdown += f"- {note}\n"
            markdown += "\n"

        # add historyNote
        if self.history_note:
            markdown += f"**History Note:** {self.history_note}\n\n"

        # add editorialNote
        if self.editorial_note:
            markdown += f"**Editorial Note:** {self.editorial_note}\n\n"

        # add inScheme
        if self.in_scheme:
            markdown += f"**In Scheme:** {self.in_scheme}\n\n"

        # add identifier
        if self.identifier:
            markdown += f"**Identifier:** {self.identifier}\n\n"

        # add description
        if self.description:
            markdown += f"**Description:** {self.description}\n\n"

        # add source
        if self.source:
            markdown += f"**Source:** {self.source}\n\n"

        # add country
        if self.country:
            markdown += f"**Country:** {self.country}\n\n"

        # return the markdown string
        return markdown

    def to_jsonld(self) -> dict:
        """
        Convert the OWL class to a JSON-LD dictionary.

        Returns:
            dict: The JSON-LD document representing the OWL class.
        """
        # initialize the JSON-LD dictionary
        # set up NSMAP -> @context
        jsonld_data: dict[str, Any] = {
            "@context": {
                "@vocab": "https://folio.openlegalstandard.org/",
                "dc": "http://purl.org/dc/elements/1.1/",
                "v1": "http://www.loc.gov/mads/rdf/v1#",
                "owl": "http://www.w3.org/2002/07/owl#",
                "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
                "xsd": "http://www.w3.org/2001/XMLSchema#",
                "folio": "https://folio.openlegalstandard.org/",
                "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
                "skos": "http://www.w3.org/2004/02/skos/core#",
                "xml": "http://www.w3.org/XML/1998/namespace",
                # read the plain string below as a reference, not a literal
                "rdfs:isDefinedBy": {"@type": "@id"},
            },
            "@id": self.iri,
            "@type": "owl:Class",
            "rdfs:label": self.label,
        }

        # add the isDefinedBy
        if self.is_defined_by:
            jsonld_data["rdfs:isDefinedBy"] = (
                self.is_defined_by
                if _is_iri(self.is_defined_by)
                else {"@value": self.is_defined_by}
            )

        # add the seeAlso
        if self.see_also:
            jsonld_data["rdfs:seeAlso"] = []
            for see_also in self.see_also:
                if see_also.startswith("http"):
                    jsonld_data["rdfs:seeAlso"].append({"@id": see_also})
                else:
                    jsonld_data["rdfs:seeAlso"].append(see_also)

        # add the comment
        if self.comment:
            jsonld_data["rdfs:comment"] = self.comment

        # add the deprecated
        if self.deprecated:
            jsonld_data["owl:deprecated"] = self.deprecated

        # add the prefLabel
        if self.preferred_label:
            jsonld_data["skos:prefLabel"] = self.preferred_label

        # add the altLabels, with @language on translations
        alt_labels = self._declared_alt_labels()
        if alt_labels:
            jsonld_data["skos:altLabel"] = [
                alt_label if lang is None else {"@value": alt_label, "@language": lang}
                for alt_label, lang in alt_labels
            ]

        # add the subClassOf
        if self.sub_class_of:
            jsonld_data["rdfs:subClassOf"] = []
            for sub_class_of in self.sub_class_of:
                jsonld_data["rdfs:subClassOf"].append({"@id": sub_class_of})

        # add skos hidden label
        if self.hidden_label:
            jsonld_data["skos:hiddenLabel"] = self.hidden_label

        # add skos definition
        if self.definition:
            jsonld_data["skos:definition"] = self.definition

        # add skos example
        if self.examples:
            jsonld_data["skos:example"] = []
            for example in self.examples:
                jsonld_data["skos:example"].append(example)

        # add skos note
        if self.notes:
            jsonld_data["skos:note"] = []
            for note in self.notes:
                jsonld_data["skos:note"].append(note)

        # add skos history note
        if self.history_note:
            jsonld_data["skos:historyNote"] = self.history_note

        # add skos editorial note
        if self.editorial_note:
            jsonld_data["skos:editorialNote"] = self.editorial_note

        # add skos in scheme
        if self.in_scheme:
            jsonld_data["skos:inScheme"] = (
                {"@id": self.in_scheme} if _is_iri(self.in_scheme) else self.in_scheme
            )

        # add dc identifier
        if self.identifier:
            jsonld_data["dc:identifier"] = self.identifier

        # add dc description
        if self.description:
            jsonld_data["dc:description"] = self.description

        # add dc source
        if self.source:
            jsonld_data["dc:source"] = (
                {"@id": self.source} if _is_iri(self.source) else self.source
            )

        # add v1 country
        if self.country:
            jsonld_data["v1:country"] = self.country

        # return the JSON-LD dictionary
        return jsonld_data

    def to_json(self) -> str:
        """
        Convert the OWL class to a JSON string.  This is just a
        wrapper around the pydantic method for consistency.

        Returns:
            str: The JSON string representing the OWL class.
        """
        return self.model_dump_json()

    @classmethod
    def from_json(cls, json_string: str) -> "OWLClass":
        """
        Create an OWL class from a JSON string.  This is just a
        wrapper around the pydantic method for consistency.

        Args:
            json_string (str): The JSON string representing the OWL class.

        Returns:
            OWLClass: The OWL class created from the JSON string.
        """
        return cls.model_validate_json(json_string)
