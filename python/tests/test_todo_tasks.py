from receipt_todo.tasks import parse_tasks


def test_sections_and_checked_state():
    sections = parse_tasks("## A\n- [ ] one\n- [x] two\n### B\n- [ ] three\n")
    assert [s.name for s in sections] == ["A", "B"]
    assert [(t.text, t.done) for t in sections[0].tasks] == [("one", False), ("two", True)]
    assert [(t.text, t.done) for t in sections[1].tasks] == [("three", False)]


def test_bullet_variants_and_nesting_are_flattened():
    sections = parse_tasks("* [ ] a\n+ [X] b\n- [x] c\n    - [ ] nested\n\t- [ ] tabbed\n")
    assert [(t.text, t.done) for t in sections[0].tasks] == [
        ("a", False), ("b", True), ("c", True), ("nested", False), ("tabbed", False),
    ]


def test_other_lines_are_ignored():
    text = "Intro\n- plain bullet\n1. numbered\n- [] bad\n- [ ]\n-[ ] bad\n```\n- [ ] kept?\n```\n"
    tasks = [t.text for s in parse_tasks(text) for t in s.tasks]
    assert "plain bullet" not in tasks and "bad" not in tasks
    assert tasks == ["kept?"]  # fences are not special; only the line shape matters


def test_tasks_before_any_heading_go_in_unnamed_section():
    sections = parse_tasks("- [ ] first\n# Later\n- [ ] second\n")
    assert [s.name for s in sections] == ["", "Later"]


def test_heading_levels_and_closing_hashes():
    assert [s.name for s in parse_tasks("# A\n###### B ##\n")] == ["A", "B"]


def test_empty_text():
    assert parse_tasks("") == []
