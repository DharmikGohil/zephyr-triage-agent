"""Facts and consistency of the shipped ontology, checked against the real file."""

from pathlib import Path

import pytest
from rdflib import Graph

from infrastructure.ontology.rdf_hardware_ontology import PREFIXES, RdfHardwareOntology

PATH = Path(__file__).parents[4] / "data/ontology/zephyr.ttl"


@pytest.fixture(scope="module")
def ontology():
    return RdfHardwareOntology(PATH)


@pytest.fixture(scope="module")
def graph():
    return Graph().parse(PATH)


def test_a_board_leads_to_its_chip_and_platform_label(ontology):
    board = ontology.find("Crash on nrf52840dk")[0]
    assert (board.kind, board.labels) == ("Board", ("platform: nRF",))
    assert "nrf52840" in board.socs


def test_a_board_takes_the_platform_of_its_chip_not_of_its_maker(ontology):
    assert ontology.find("arduino_nano_33_ble")[0].labels == ("platform: nRF",)
    assert ontology.find("nucleo_g474re")[0].labels == ("platform: STM32",)


def test_a_driver_leads_to_its_area(ontology):
    assert ontology.find("spi_nrfx_spim hangs")[0].labels == ("area: SPI",)


def test_plain_words_match_nothing(ontology):
    assert ontology.find("The native shell and kernel do not boot") == []


@pytest.mark.parametrize(
    ("rule", "pattern"),
    [
        ("every board has a chip", "?x a z:Board . FILTER NOT EXISTS { ?x z:hasSoc ?s }"),
        ("every used chip has a maker", "?b z:hasSoc ?x . FILTER NOT EXISTS { ?x z:madeBy ?v }"),
        ("every driver has an area", "?x a z:Driver . FILTER NOT EXISTS { ?x z:areaLabel ?l }"),
        ("nothing is part of itself", "?x z:partOf+ ?x"),
    ],
)
def test_consistency(graph, rule, pattern):
    broken = [str(row[0]) for row in graph.query(f"{PREFIXES} SELECT ?x WHERE {{ {pattern} }}")]
    assert broken == [], rule
