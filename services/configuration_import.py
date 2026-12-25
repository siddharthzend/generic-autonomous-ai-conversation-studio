from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import BinaryIO

from openpyxl import Workbook, load_workbook

from agents.personality_builder import AgentConfig, ConversationConfig


AGENT_FIELDS = tuple(AgentConfig.model_fields)
CONVERSATION_FIELDS = tuple(ConversationConfig.model_fields)


def _template_rows() -> list[tuple[str, str, str]]:
    agent_a = AgentConfig(
        name="Ayaan",
        profession="Philosopher and Systems Thinker",
        age=40,
        background="Philosophy, ethics, psychology, and complex-system analysis.",
        personality_traits="Curious, analytical, calm, skeptical, intellectually honest",
        knowledge_level="Expert",
        communication_style="Precise and thoughtful, with reasons and concrete examples",
        language="Hindi",
        attitude="Open-minded but challenges weak assumptions",
        beliefs="Truth matters more than emotional comfort",
        special_instructions=(
            "Go one layer deeper each turn. Identify hidden assumptions, give "
            "counterarguments and examples, and do not merely repeat definitions."
        ),
        model="gemini-3.8-flash",
        voice="Kore",
    )
    agent_b = AgentConfig(
        name="Mira",
        profession="Critical Researcher and Devil's Advocate",
        age=35,
        background="Science, sociology, evidence evaluation, and decision-making research.",
        personality_traits="Independent, perceptive, respectful, constructively challenging",
        knowledge_level="Expert",
        communication_style="Clear and probing; uses counterexamples and thought experiments",
        language="Hindi",
        attitude="Constructively skeptical",
        beliefs="Accept claims only when the reasoning and evidence are strong",
        special_instructions=(
            "Challenge Ayaan's claims. Give counterexamples, practical implications, "
            "and alternative interpretations. Disagree clearly when warranted."
        ),
        model="gemini-3.8-flash",
        voice="Aoede",
    )
    conversation = ConversationConfig(
        topic="Kya free will ek illusion hai?",
        opening_question=(
            "Agar insaan ke choices genetics, environment aur past experiences se "
            "determined hain, toh moral responsibility ka real meaning kya hai?"
        ),
        objective="Conceptually, scientifically, and practically deep exploration",
        scenario="A philosopher and a researcher are conducting an evidence-based discussion",
        additional_instructions=(
            "Responses should be 150-300 words. Address the preceding argument, "
            "raise a fresh question, and avoid repetition."
        ),
        auto_generate_opening=False,
    )

    rows: list[tuple[str, str, str]] = []
    for section, model in (
        ("agent_a", agent_a),
        ("agent_b", agent_b),
        ("conversation", conversation),
    ):
        for field, value in model.model_dump().items():
            if isinstance(value, bool):
                value = "true" if value else "false"
            rows.append((section, field, str(value)))
    return rows


def template_csv() -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("section", "field", "value"))
    writer.writerows(_template_rows())
    return ("\ufeff" + output.getvalue()).encode("utf-8")


def template_excel() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Configuration"
    sheet.append(("section", "field", "value"))
    for row in _template_rows():
        sheet.append(row)
    sheet.freeze_panes = "A2"
    sheet.column_dimensions["A"].width = 18
    sheet.column_dimensions["B"].width = 30
    sheet.column_dimensions["C"].width = 100
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def import_configuration(uploaded_file: BinaryIO, filename: str) -> tuple[AgentConfig, AgentConfig, ConversationConfig]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        rows = _read_csv(uploaded_file)
    elif suffix == ".xlsx":
        rows = _read_excel(uploaded_file)
    else:
        raise ValueError("Only .csv and .xlsx files are supported.")

    values: dict[str, dict[str, object]] = {
        "agent_a": {},
        "agent_b": {},
        "conversation": {},
    }
    for row_number, row in enumerate(rows, start=2):
        if len(row) < 3:
            raise ValueError(f"Row {row_number} must contain section, field, and value.")
        section = str(row[0] or "").strip().lower()
        field = str(row[1] or "").strip().lower()
        value = row[2] if row[2] is not None else ""
        if not section and not field and str(value).strip() == "":
            continue
        if section not in values:
            raise ValueError(
                f"Row {row_number}: section must be agent_a, agent_b, or conversation."
            )
        values[section][field] = value

    agent_a = _validate_model("agent_a", values["agent_a"], AgentConfig)
    agent_b = _validate_model("agent_b", values["agent_b"], AgentConfig)
    conversation = _validate_model(
        "conversation", values["conversation"], ConversationConfig
    )
    return agent_a, agent_b, conversation


def _validate_model(section: str, values: dict[str, object], model_type):
    allowed = set(model_type.model_fields)
    unknown = set(values) - allowed
    if unknown:
        raise ValueError(f"{section} has unknown field(s): {', '.join(sorted(unknown))}")
    try:
        return model_type.model_validate(values)
    except Exception as exc:
        raise ValueError(f"{section} contains invalid values: {exc}") from exc


def _read_csv(uploaded_file: BinaryIO) -> list[list[str]]:
    data = uploaded_file.getvalue().decode("utf-8-sig")
    reader = csv.reader(io.StringIO(data))
    header = next(reader, [])
    if [item.strip().lower() for item in header] != ["section", "field", "value"]:
        raise ValueError("CSV header must be: section, field, value")
    return [list(row) for row in reader]


def _read_excel(uploaded_file: BinaryIO) -> list[list[object]]:
    workbook = load_workbook(
        io.BytesIO(uploaded_file.getvalue()), read_only=True, data_only=True
    )
    sheet = workbook[workbook.sheetnames[0]]
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        raise ValueError("Excel file is empty.")
    header = [str(value or "").strip().lower() for value in rows[0][:3]]
    if header != ["section", "field", "value"]:
        raise ValueError("Excel header must be: section, field, value")
    return [list(row) for row in rows[1:]]
