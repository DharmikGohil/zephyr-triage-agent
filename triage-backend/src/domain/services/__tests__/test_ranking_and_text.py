from tests.fakes import DRIVER, PROFILES, similar

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue
from domain.services.area_ranker import AreaRanker
from domain.services.duplicate_policy import find_duplicate
from domain.services.text import tokenize


def test_can_the_bus_is_kept_and_can_the_verb_is_dropped():
    assert "canbus" in tokenize("CAN driver fails")
    assert "canbus" in tokenize("can: mcan: wrong timing")
    assert "canbus" in tokenize("drivers/can/can_mcan.c")
    assert tokenize("you can stop it") == ["you", "stop"]


def test_identifiers_yield_themselves_and_their_parts():
    assert tokenize("spi_nrfx_spim") == ["spi_nrfx_spim", "spi", "nrfx", "spim"]


def test_similar_issues_and_title_words_agree_on_the_area():
    ranked = AreaRanker(PROFILES).rank(Issue("can: bad timing"), Evidence((similar(),)))
    assert ranked[0].area == "area: CAN"
    assert ranked[0].reasons == ("1 similar fixed issue(s): #100", "title mentions: canbus")


def test_a_named_driver_adds_its_area():
    ranked = AreaRanker(PROFILES).rank(Issue("build broken"), Evidence(hardware=(DRIVER,)))
    assert [s.area for s in ranked] == ["area: SPI"]


def test_no_evidence_gives_no_suggestion():
    assert AreaRanker(PROFILES).rank(Issue("hello there"), Evidence()) == []


def test_similar_issues_without_any_shared_word_do_not_vote():
    assert AreaRanker(PROFILES).rank(Issue("hm"), Evidence((similar(score=0.0),))) == []


def test_only_a_close_match_is_a_duplicate():
    assert find_duplicate((similar(score=0.59),)) is None
    assert find_duplicate((similar(1, score=0.7), similar(2, score=0.9))).number == 2
    assert find_duplicate(()) is None
