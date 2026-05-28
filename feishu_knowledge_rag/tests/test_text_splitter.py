from feishu_knowledge_rag.text_processing import split_text


def test_split_text_keeps_short_text_as_single_chunk():
    chunks = split_text("hello world", chunk_size=20, overlap=5)

    assert chunks == ["hello world"]


def test_split_text_uses_overlap_between_chunks():
    text = "abcdefghijklmnopqrstuvwxyz"

    chunks = split_text(text, chunk_size=10, overlap=3)

    assert chunks == [
        "abcdefghij",
        "hijklmnopq",
        "opqrstuvwx",
        "vwxyz",
    ]


def test_split_text_removes_empty_whitespace():
    chunks = split_text("  alpha\n\n beta   gamma  ", chunk_size=50, overlap=5)

    assert chunks == ["alpha beta gamma"]
