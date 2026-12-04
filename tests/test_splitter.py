from core.splitter import _size, split_message


def test_short_text_is_not_split():
    assert split_message("Salom") == ["Salom"]


def test_splits_on_lines_without_losing_text():
    text = "\n".join(["satr " * 20] * 100)
    parts = split_message(text, limit=500)
    assert len(parts) > 1
    assert all(_size(p) <= 500 for p in parts)
    assert "".join(parts) == text


def test_long_line_splits_on_spaces_not_inside_words():
    text = " ".join(["so‘z"] * 2000)
    parts = split_message(text, limit=300)
    assert all(_size(p) <= 300 for p in parts)
    assert all(set(p.split()) <= {"so‘z"} for p in parts)
    assert "".join(parts) == text


def test_text_without_spaces_is_hard_split():
    text = "Sh" * 5000
    parts = split_message(text)
    assert [len(p) for p in parts] == [4096, 4096, 1808]
    assert "".join(parts) == text


def test_emoji_count_as_two_units():
    text = "😀" * 3000
    parts = split_message(text)
    assert all(_size(p) <= 4096 for p in parts)
    assert "".join(parts) == text
