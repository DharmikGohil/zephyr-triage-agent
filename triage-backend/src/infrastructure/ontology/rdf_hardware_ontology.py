"""Answers "what hardware is this about?" from facts, with SPARQL over Zephyr's own metadata."""

import re
from pathlib import Path

from rdflib import Graph, Literal
from rdflib.plugins.sparql import prepareQuery

from domain.entities.evidence_entity import HardwareMatch
from domain.interfaces.services.knowledge_services import IHardwareOntology

PREFIXES = """
PREFIX z: <https://github.com/DharmikGohil/zephyr-triage-agent/ontology#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
# Names worth looking for in an issue. Families and series are too short to match safely.
NAMES = prepareQuery(
    PREFIXES + "SELECT ?name ?kind WHERE { ?x a ?kind ; rdfs:label ?name . "
    "VALUES ?kind { z:Board z:Soc z:Driver } }"
)
FACTS = prepareQuery(
    PREFIXES
    + """
SELECT ?vendorName ?socName ?label WHERE {
  ?x rdfs:label ?name ; a ?kind .
  OPTIONAL { ?x z:hasSoc ?soc . ?soc rdfs:label ?socName }
  OPTIONAL { ?x z:areaLabel/rdfs:label ?area }
  OPTIONAL { ?x z:hasSoc?/z:madeBy/rdfs:label ?vendorName }
  # A board's platform is its chip's: an Arduino board with an nRF chip is labelled nRF.
  OPTIONAL { ?x z:hasSoc?/z:platformLabel/rdfs:label ?platform }
  BIND(COALESCE(?area, ?platform) AS ?label)
}"""
)
WORD = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
MIN_NAME_LENGTH = 5
LIMIT = 8
KIND_ORDER = {"Driver": 0, "Board": 1, "Soc": 2}


class RdfHardwareOntology(IHardwareOntology):
    def __init__(self, path: Path) -> None:
        self._graph = Graph().parse(path, format="turtle")
        self._names: dict[str, list[tuple[str, str]]] = {}
        for name, kind in self._graph.query(NAMES):  # type: ignore[misc]
            key = str(name).lower()
            # A name needs a digit or underscore, or plain words like "native" would match.
            if len(key) >= MIN_NAME_LENGTH and re.search(r"[0-9_]", key):
                self._names.setdefault(key, []).append((str(name), str(kind).rsplit("#", 1)[-1]))

    def find(self, text: str) -> list[HardwareMatch]:
        words = dict.fromkeys(WORD.findall(text.lower()))
        found = [entry for word in words for entry in self._names.get(word, [])]
        found.sort(key=lambda entry: KIND_ORDER[entry[1]])
        return [self._describe(name, kind) for name, kind in found[:LIMIT]]

    def _describe(self, name: str, kind: str) -> HardwareMatch:
        namespace = dict(self._graph.namespaces())["z"]
        bindings = {"name": Literal(name), "kind": namespace + kind}
        rows = [r.asdict() for r in self._graph.query(FACTS, initBindings=bindings)]  # type: ignore[union-attr]

        def values(key: str) -> tuple[str, ...]:
            return tuple(sorted({str(r[key]) for r in rows if r.get(key) is not None}))

        return HardwareMatch(
            name=name,
            kind=kind,
            vendors=values("vendorName"),
            socs=values("socName"),
            labels=values("label"),
        )
