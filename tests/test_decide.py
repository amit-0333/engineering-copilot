from src.triage.decide import parse_choice


def test_valid_choice():
    assert parse_choice('{"duplicate_of": 2}', 5) == (1, True)
    assert parse_choice('{"duplicate_of": null}', 5) == (None, True)


def test_bad_choice_is_not_a_duplicate():
    assert parse_choice('{"duplicate_of": 9}', 5) == (None, False)
    assert parse_choice("no json", 5) == (None, False)