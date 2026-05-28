from feishu_knowledge_rag.feishu import parse_bitable_record


def test_parse_bitable_record_extracts_plain_fields_and_attachment_tokens():
    raw = {
        "record_id": "rec123",
        "fields": {
            "文档标题": [{"text": "员工手册"}],
            "分类": "制度",
            "更新时间": 1716710400000,
            "附件": [
                {"file_token": "file_1", "name": "handbook.pdf"},
                {"file_token": "file_2", "name": "faq.docx"},
            ],
            "文档链接": {"link": "https://example.feishu.cn/docx/demo", "text": "在线文档"},
            "文档内容": "报销需要提交发票和审批单。",
        },
    }

    record = parse_bitable_record(raw)

    assert record.record_id == "rec123"
    assert record.title == "员工手册"
    assert record.category == "制度"
    assert record.updated_at_ms == 1716710400000
    assert [item.file_token for item in record.attachments] == ["file_1", "file_2"]
    assert record.doc_url == "https://example.feishu.cn/docx/demo"
    assert record.content == "报销需要提交发票和审批单。"


def test_parse_bitable_record_uses_record_id_when_title_is_missing():
    raw = {"record_id": "rec456", "fields": {"分类": "FAQ"}}

    record = parse_bitable_record(raw)

    assert record.title == "rec456"
    assert record.category == "FAQ"
    assert record.attachments == []
