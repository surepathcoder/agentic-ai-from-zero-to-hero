"""Offline tests for Chapter 24's file loaders. No API key needed."""

from load_files import (
    FILES_DIR,
    load_csv,
    load_excel,
    load_folder,
    load_html,
    load_pdf,
    load_word,
)


# region tests
def test_pdf_has_one_document_per_page(tmp_path):
    from fpdf import FPDF

    path = tmp_path / "care-guide.pdf"
    pdf = FPDF()
    for text in (
        "Use alcohol wipes to clean the cushions.",
        "Let them dry fully.",
    ):
        pdf.add_page()
        pdf.set_font("Helvetica", size=12)
        pdf.multi_cell(0, 8, text)
    pdf.output(str(path))

    docs = load_pdf(path)
    assert [d.metadata["page"] for d in docs] == [1, 2]
    assert "alcohol" in docs[0].page_content


def test_word_includes_table_rows():
    (doc,) = load_word(FILES_DIR / "holiday-support-hours.docx")
    assert "December 25 | Closed" in doc.page_content


def test_excel_rows_keep_headers_and_sheet():
    docs = load_excel(FILES_DIR / "business-discounts.xlsx")
    tier = next(d for d in docs if "50-199" in d.page_content)
    assert "Discount: 10%" in tier.page_content
    assert tier.metadata["sheet"] == "Discount tiers"
    assert {d.metadata["sheet"] for d in docs} == {
        "Discount tiers",
        "Contacts",
    }


def test_csv_rows_become_documents():
    docs = load_csv(FILES_DIR / "gift-card-faq.csv")
    assert len(docs) == 3
    assert docs[0].page_content.startswith(
        "question: Do gift cards expire?"
    )


def test_html_drops_scripts_menus_and_footer():
    (doc,) = load_html(FILES_DIR / "recycling.html")
    assert "recycle it for free" in doc.page_content
    for noise in ("analytics", "Home | Shop", "fictional company"):
        assert noise not in doc.page_content


def test_folder_ids_are_unique():
    docs = load_folder()
    ids = [d.id for d in docs]
    assert len(ids) == len(set(ids))


# endregion
