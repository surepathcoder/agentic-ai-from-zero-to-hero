"""Chapter 24 - Load PDF, Word, Excel, CSV, and HTML files as Documents.

Each loader turns one file format into LangChain Documents with useful
metadata (file name, page, sheet, row), ready for any vector store.
"""

import csv
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document as WordDocument
from langchain_core.documents import Document
from openpyxl import load_workbook
from pypdf import PdfReader

FILES_DIR = Path(__file__).resolve().parents[2] / "data" / "northwind_files"


# region pdf
def load_pdf(path: Path) -> list[Document]:
    """One Document per page, so answers can cite the page number."""
    docs = []
    for number, page in enumerate(PdfReader(path).pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:  # Scanned pages have no text layer (they need OCR).
            docs.append(
                Document(
                    page_content=text,
                    metadata={"source": path.name, "page": number},
                    id=f"{path.stem}#p{number}",
                )
            )
    return docs


# endregion


# region word
def load_word(path: Path) -> list[Document]:
    """Paragraphs and tables, in one Document."""
    doc = WordDocument(str(path))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return [
        Document(
            page_content="\n".join(parts),
            metadata={"source": path.name},
            id=path.stem,
        )
    ]


# endregion


# region excel
def load_excel(path: Path) -> list[Document]:
    """One Document per row, written as 'column: value' pairs."""
    docs = []
    workbook = load_workbook(path, read_only=True, data_only=True)
    for sheet in workbook.worksheets:
        rows = sheet.iter_rows(values_only=True)
        headers = [str(h) for h in next(rows)]
        for number, row in enumerate(rows, start=2):
            pairs = [
                f"{h}: {v}" for h, v in zip(headers, row) if v is not None
            ]
            docs.append(
                Document(
                    page_content=f"{sheet.title}. " + "; ".join(pairs),
                    metadata={
                        "source": path.name,
                        "sheet": sheet.title,
                        "row": number,
                    },
                    id=f"{path.stem}#{sheet.title}!{number}",
                )
            )
    return docs


# endregion


# region csv
def load_csv(path: Path) -> list[Document]:
    """One Document per row, like Excel."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [
        Document(
            page_content="; ".join(f"{k}: {v}" for k, v in row.items()),
            metadata={"source": path.name, "row": number},
            id=f"{path.stem}#{number}",
        )
        for number, row in enumerate(rows, start=2)
    ]


# endregion


# region html
def load_html(path: Path) -> list[Document]:
    """The page's main text, without scripts, menus, and footers."""
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    body = soup.find("main") or soup.body
    text = body.get_text(" ", strip=True)
    title = soup.title.string if soup.title else path.stem
    return [
        Document(
            page_content=text,
            metadata={"source": path.name, "title": title},
            id=path.stem,
        )
    ]


# endregion


# region dispatch
LOADERS = {
    ".pdf": load_pdf,
    ".docx": load_word,
    ".xlsx": load_excel,
    ".csv": load_csv,
    ".html": load_html,
}


def load_folder(folder: Path = FILES_DIR) -> list[Document]:
    """Load every supported file. Skip the rest, and say so."""
    docs = []
    for path in sorted(folder.iterdir()):
        loader = LOADERS.get(path.suffix.lower())
        if loader is None:
            print(f"skipped {path.name}: no loader for {path.suffix}")
            continue
        docs.extend(loader(path))
    return docs


# endregion


# region main
if __name__ == "__main__":
    for doc in load_folder():
        where = {k: v for k, v in doc.metadata.items() if k != "source"}
        print(f"{doc.metadata['source']} {where}")
        print("   ", doc.page_content[:70].replace("\n", " "), "...")
# endregion
