"""Format-checker tests for the Day 7 fixes."""
from statute.checks import DISCLAIMER, check_answer, normalize, split_sentences


def test_no_split_after_etc_or_no():
    # Day 7 Q0038: "Land Register Rules etc. (Scotland) Regulations 2014" was cut in two.
    s = "It amends the Land Register Rules etc. (Scotland) Regulations 2014 and the Order (No. 2) 2020 [P1]."
    assert split_sentences(s) == [s]


def test_label_on_its_own_line_joins_the_paragraph_above():
    # Day 7 Q0054: the model put "[P1]" on a separate line after four sentences.
    assert normalize("One thing. Another thing.\n[P1]\n" + DISCLAIMER) == f"One thing. Another thing. [P1]\n{DISCLAIMER}"


def test_closing_citation_covers_its_paragraph():
    assert check_answer(f"One thing. Another thing [P1].\n{DISCLAIMER}", 1)["uncited_sentences"] == []


def test_sentence_after_the_last_citation_is_still_uncited():
    assert check_answer(f"A thing [P1]. Trailing claim.\n{DISCLAIMER}", 1)["uncited_sentences"] == ["Trailing claim."]
