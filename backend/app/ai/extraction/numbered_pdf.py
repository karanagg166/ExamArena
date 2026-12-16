"""Request-scoped, text-only PDF extraction for deployments without an ARQ worker."""

import asyncio
import io
import re

import pdfplumber

from app.ai.extraction.document import (
    DocumentExtractionError,
    DocumentSourceType,
    ExtractedDocument,
)
from app.ai.schemas.answer_key import ExtractedAnswer, ExtractedAnswerKey
from app.ai.schemas.question_paper import (
    ExtractedOption,
    ExtractedQuestion,
    ExtractedQuestionPaper,
    ExtractedQuestionType,
)

MAX_MB = 3
MAX_PAGES = 12
MAX_ITEMS = 100
NUMBER = re.compile(r"^(?:Q(?:uestion)?\s*)?(\d{1,3})[.):]\s+(.+)$", re.I)
OPTION = re.compile(r"^\(?([A-H])[.)]\s+(.+)$", re.I)
MARKS = re.compile(r"\s*[\[(](\d{1,4})\s*marks?[\])]\s*$", re.I)
KEY = re.compile(r"(?:Option\s+)?([A-H](?:\s*,\s*[A-H])*)(?:\s+\([^)]*\))?", re.I)


def _read(content: bytes) -> ExtractedDocument:
    if len(content) > MAX_MB * 1024 * 1024:
        raise DocumentExtractionError("Choose a PDF up to 3 MB.")
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            if not 1 <= len(pdf.pages) <= MAX_PAGES:
                raise DocumentExtractionError("Use a PDF with 1 to 12 pages.")
            pages = []
            for page in pdf.pages:
                text = page.extract_text().strip()
                if not text:
                    raise DocumentExtractionError(
                        "Every page needs selectable text. Remove blank pages or scans."
                    )
                if len(text) > 12000:
                    raise DocumentExtractionError(
                        "Please split this dense PDF into smaller files."
                    )
                pages.append(text)
    except DocumentExtractionError:
        raise
    except Exception as exc:
        raise DocumentExtractionError(
            "Unable to read PDF. Use an unlocked text PDF."
        ) from exc
    return ExtractedDocument(
        source_type=DocumentSourceType.PDF_TEXT,
        text="\n".join(pages),
        page_count=len(pages),
    )


async def read_pdf(content: bytes, mime: str) -> ExtractedDocument:
    if mime != "application/pdf":
        raise DocumentExtractionError("Upload a numbered PDF with selectable text.")
    try:
        return await asyncio.wait_for(asyncio.to_thread(_read, content), timeout=15)
    except TimeoutError as exc:
        raise DocumentExtractionError(
            "PDF took too long to read. Split it into smaller files."
        ) from exc


def _items(text: str):
    rows: list[tuple[str, str | None, list[str]]] = []
    section = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or re.fullmatch(r"Page \d+(?: of \d+)?", line, re.I):
            continue
        if re.match(r"^Section\s+\w+\b", line, re.I):
            section = line
            continue
        match = NUMBER.match(line)
        if match:
            if int(match[1]) != len(rows) + 1 or len(rows) >= MAX_ITEMS:
                raise DocumentExtractionError(
                    "Number items consecutively from 1, up to 100."
                )
            rows.append((str(int(match[1])), section, [match[2]]))
        elif re.match(r"^(?:Q(?:uestion)?\s*)?\d+\s*\(", line, re.I):
            raise DocumentExtractionError(
                "Use separate numbers for subquestions, such as 1. and 2."
            )
        elif rows:
            rows[-1][2].append(line)
    if not rows:
        raise DocumentExtractionError(
            "Start each question or answer on a new line, like 1. Paris."
        )
    return rows


def parse_paper(text: str) -> ExtractedQuestionPaper:
    questions = []
    for number, section, lines in _items(text):
        prompt: list[str] = []
        options: list[ExtractedOption] = []
        for line in lines:
            option = OPTION.match(line)
            if option:
                if option[1].upper() != chr(ord("A") + len(options)):
                    raise DocumentExtractionError(
                        f"Question {number} needs consecutive options from A."
                    )
                options.append(ExtractedOption(label=option[1].upper(), text=option[2]))
            elif options:
                options[-1].text += " " + line
            else:
                prompt.append(line)
        body = " ".join(prompt)
        marks = MARKS.search(body)
        body = MARKS.sub("", body).strip()
        if not body or len(options) == 1 or (marks and int(marks[1]) == 0):
            raise DocumentExtractionError(
                f"Check the wording, marks and options of question {number}."
            )
        kind = ExtractedQuestionType.SHORT_ANSWER
        if options:
            kind = ExtractedQuestionType.MULTIPLE_CHOICE
            if {o.text.lower() for o in options} == {"true", "false"} and len(
                options
            ) == 2:
                kind = ExtractedQuestionType.TRUE_FALSE
        questions.append(
            ExtractedQuestion(
                question_number=number,
                question_type=kind,
                text=body,
                section=section,
                marks=int(marks[1]) if marks else 1,
                options=options,
                warnings=[]
                if marks
                else ["No marks specified. Review the one-mark default."],
            )
        )
    return ExtractedQuestionPaper(questions=questions)


def parse_key(text: str) -> ExtractedAnswerKey:
    answers = []
    for number, _, lines in _items(text):
        parts = re.split(
            r"\s+-\s+Explanation:\s*", " ".join(lines), maxsplit=1, flags=re.I
        )
        value = parts[0].strip()
        choice = KEY.fullmatch(value)
        labels = [s.strip().upper() for s in choice[1].split(",")] if choice else []
        if not value or len(labels) != len(set(labels)):
            raise DocumentExtractionError(
                f"Check answer {number} for missing or duplicate choices."
            )
        answers.append(
            ExtractedAnswer(
                question_reference=number,
                selected_options=labels,
                reference_answer=None if labels else value,
                explanation=parts[1] if len(parts) > 1 else None,
            )
        )
    return ExtractedAnswerKey(answers=answers)
