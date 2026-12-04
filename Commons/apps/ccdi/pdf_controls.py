"""Read downloaded CCDI PDFs and compare release text without layout noise."""

from datetime import datetime
from hashlib import sha256
from io import BytesIO
import re
import unicodedata

from pypdf import PdfReader

from Commons.apps.ccdi.release_notes import normalize_release_text


# ---------------------------------------------------------------------------
# PDF structure, readable content and fillable-field evidence
# ---------------------------------------------------------------------------

def inspect_downloaded_pdf(content):
    """Reject HTML, empty PDFs and unreadable files; retain pages and form fields."""
    if not content.startswith(b'%PDF-'):
        raise ValueError('Downloaded file does not have a PDF signature')
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted and not reader.decrypt(''):
            raise ValueError('Downloaded PDF requires a password')
        pages = [page.extract_text() or '' for page in reader.pages]
        if not pages or not any(text.strip() for text in pages):
            raise ValueError('Downloaded PDF has no readable pages')
        fields = reader.get_fields() or {}
        return {'page_count': len(pages), 'pages': pages, 'text': '\n'.join(pages),
                'fields': sorted(fields), 'byte_count': len(content),
                'sha256': sha256(content).hexdigest()}
    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f'Downloaded PDF cannot be read: {error}') from error


# ---------------------------------------------------------------------------
# Release text normalization and cumulative-document section boundaries
# ---------------------------------------------------------------------------

def normalize_release_pdf_text(text):
    """Ignore PDF bullet glyphs and layout spacing; preserve words, numbers and case."""
    text = unicodedata.normalize('NFKC', text)
    text = text.translate(str.maketrans('', '', '\x7f\u2022\uf0b7'))
    text = normalize_release_text(text)
    text = re.sub(r'\s+([,.;:!?)}\]])', r'\1', text)
    return re.sub(r'([({\[])\s+', r'\1', text)


def parse_release_pdf_sections(pages):
    """Read each dated release body, excluding the PDF's repeated page furniture."""
    lines = []
    for page in pages:
        for line in page.splitlines():
            if line.startswith('U.S. Department of Health and Human Services |'):
                continue
            if re.fullmatch(r'Page \d+ of \d+', line.strip()):
                continue
            lines.append(line)
    text = '\n'.join(lines)
    headings = list(re.finditer(
        r'^(CCDI Hub[^\n]*(?:\n[^\n]+){0,2})\nDATE OF RELEASE:\s*([^\n]+)$', text, re.M))
    if not headings:
        raise ValueError('PDF has no dated release sections')
    records = []
    for index, heading in enumerate(headings):
        end = headings[index+1].start() if index+1 < len(headings) else len(text)
        records.append({'title': normalize_release_pdf_text(heading[1]),
            'date': datetime.strptime(heading[2].strip(), '%B %d, %Y').date().isoformat(),
            'body': normalize_release_pdf_text(text[heading.end():end])})
    return records
