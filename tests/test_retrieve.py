from statute.retrieve import with_title


def test_with_title_prefixes_title():
    assert with_title("The X Regulations 2021", "3. In regulation 2 ...") == "The X Regulations 2021\n3. In regulation 2 ..."


def test_with_title_no_double_title_or_empty_title():
    assert with_title("Housing Act 1988", "Housing Act 1988\n8\nNotice ...") == "Housing Act 1988\n8\nNotice ..."
    assert with_title(None, "text") == "text"
    assert with_title("  ", "text") == "text"
