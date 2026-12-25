import io

from services.configuration_import import (
    import_configuration,
    template_csv,
    template_excel,
)


class Upload:
    def __init__(self, content: bytes):
        self.content = content

    def getvalue(self):
        return self.content


def test_csv_template_round_trip():
    agent_a, agent_b, conversation = import_configuration(
        Upload(template_csv()), "template.csv"
    )
    assert agent_a.name == "Ayaan"
    assert agent_b.name == "Mira"
    assert conversation.topic == "Kya free will ek illusion hai?"


def test_excel_template_round_trip():
    agent_a, agent_b, conversation = import_configuration(
        Upload(template_excel()), "template.xlsx"
    )
    assert agent_a.age == 40
    assert agent_b.knowledge_level == "Expert"
    assert conversation.auto_generate_opening is False


def test_rejects_unknown_file_type():
    try:
        import_configuration(Upload(b""), "template.xls")
    except ValueError as exc:
        assert "Only .csv and .xlsx" in str(exc)
    else:
        raise AssertionError("Expected invalid file type to fail")
