import pytest

from domain.entities.issue_entity import DocPage, PastIssue
from infrastructure.search.chunker import split_page
from infrastructure.search.hybrid_index import HybridIndex, SearchMode
from infrastructure.search.knowledge_search import DocSearch, IssueSearch

TEXTS = [
    "can bus timing is wrong on stm32",
    "shell tab completion crashes",
    "bluetooth mesh provisioning fails",
    "spi transfer hangs with dma",
]


@pytest.mark.parametrize("mode", list(SearchMode))
def test_every_mode_finds_the_matching_text_first(mode):
    assert HybridIndex(TEXTS, mode).search("shell completion", 2)[0] == 1


@pytest.mark.parametrize("mode", list(SearchMode))
def test_unknown_words_find_nothing(mode):
    assert HybridIndex(TEXTS, mode).search("qwertyuiop", 5) == []


def test_issue_scores_run_from_zero_to_one():
    issues = [PastIssue(i, t, ("area: X",), (), "c", "fix") for i, t in enumerate(TEXTS)]
    best = IssueSearch(issues).search(TEXTS[1], 1)[0]
    assert (best.number, best.score) == (1, 1.0)


def test_pages_split_at_headings_and_long_sections_overlap():
    page = "Title\n#####\n\nIntro text.\n\nUsage\n*****\n\n" + " ".join(f"w{i}" for i in range(25))
    chunks = split_page("Title", page, max_words=10, overlap=4)
    assert [c.heading for c in chunks][:3] == ["Title", "Usage", "Usage"]
    usage = [c.text.split() for c in chunks if c.heading == "Usage"]
    assert usage[0][-4:] == usage[1][:4]
    assert usage[-1][-1] == "w24"


def test_markup_is_removed():
    text = ".. _anchor:\n\nSee :ref:`the guide <guide>` and ``k_sleep``."
    assert split_page("T", text)[0].text == "See the guide and k_sleep."


def test_overlap_must_be_smaller_than_the_chunk():
    with pytest.raises(ValueError, match="overlap"):
        split_page("T", "text", max_words=10, overlap=10)


def test_doc_results_carry_page_and_heading():
    page = DocPage("p", "Shell", "https://x", "Intro\n\nUsage\n*****\n\ntab completion", ())
    other = DocPage("q", "SPI", "https://y", "transfer with dma", ())
    assert DocSearch([page, other]).search("tab completion", 1)[0].title == "Shell: Usage"
