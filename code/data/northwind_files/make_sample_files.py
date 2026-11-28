"""Create the sample files used in Chapter 24 (PDF, Word, Excel, CSV, HTML).

The files are already in this folder. Run this only to recreate them:
    uv run python data/northwind_files/make_sample_files.py
All company details are fictional.
"""

import csv
from pathlib import Path

from docx import Document as WordDocument
from fpdf import FPDF
from openpyxl import Workbook

HERE = Path(__file__).resolve().parent


def make_pdf() -> None:
    pdf = FPDF()
    pages = [
        (
            "Care Guide: Aurora ANC Headphones",
            "Wipe the ear cushions with a slightly damp cloth once a week. "
            "Do not use alcohol or cleaning sprays, because they dry out "
            "the cushion leather. Store the headphones in their case, and "
            "keep them out of direct sunlight. Replacement ear cushions "
            "cost $19 per pair.",
        ),
        (
            "Care Guide: VoltMax 65W Charger",
            "Keep the charger's vents uncovered while it is in use. It can "
            "feel warm, which is normal. Unplug it when you are not using "
            "it, and do not wrap the cable tightly around the charger, "
            "because sharp bends damage the cable over time.",
        ),
    ]
    for title, body in pages:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        pdf.multi_cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=11)
        pdf.multi_cell(0, 7, body, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(HERE / "care-guide.pdf"))


def make_docx() -> None:
    doc = WordDocument()
    doc.add_heading("Holiday Support Hours", level=1)
    doc.add_paragraph(
        "During the holidays, support hours change on these days. "
        "Orders can still be placed online at any time."
    )
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Date"
    table.rows[0].cells[1].text = "Support hours (Eastern Time)"
    for date, hours in [
        ("December 24", "8 a.m. to 2 p.m."),
        ("December 25", "Closed"),
        ("December 31", "8 a.m. to 2 p.m."),
        ("January 1", "Closed"),
    ]:
        row = table.add_row().cells
        row[0].text, row[1].text = date, hours
    doc.save(str(HERE / "holiday-support-hours.docx"))


def make_xlsx() -> None:
    wb = Workbook()
    tiers = wb.active
    tiers.title = "Discount tiers"
    tiers.append(["Units per order", "Discount", "How to order"])
    tiers.append(["1-9", "None", "Online store"])
    tiers.append(["10-49", "5%", "Online store, code BULK5"])
    tiers.append(["50-199", "10%", "Business sales team"])
    tiers.append(["200 or more", "Custom quote", "Business sales team"])
    contacts = wb.create_sheet("Contacts")
    contacts.append(["Team", "Email", "Response time"])
    contacts.append(["Business sales", "sales@northwind.example", "1 day"])
    wb.save(str(HERE / "business-discounts.xlsx"))


def make_csv() -> None:
    rows = [
        ("Do gift cards expire?", "No. Northwind gift cards never expire."),
        (
            "Can I exchange a gift card for cash?",
            "No. Gift cards can only be used for purchases.",
        ),
        (
            "How do I check my gift card balance?",
            "Sign in and open Account > Gift cards.",
        ),
    ]
    with open(
        HERE / "gift-card-faq.csv", "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.writer(f)
        writer.writerow(["question", "answer"])
        writer.writerows(rows)


def make_html() -> None:
    (HERE / "recycling.html").write_text(
        """<!doctype html>
<html><head><title>Recycling Program</title>
<script>console.log("analytics");</script></head>
<body>
<nav>Home | Shop | Support</nav>
<main>
<h1>Recycling Program</h1>
<p>Send us any old charger, headphones, or smart bulb, from any brand,
and we recycle it for free. Print a free shipping label from
Account &gt; Recycling. You get a $5 coupon for each package.</p>
</main>
<footer>Northwind Gadgets (fictional company)</footer>
</body></html>
""",
        encoding="utf-8",
    )


if __name__ == "__main__":
    make_pdf()
    make_docx()
    make_xlsx()
    make_csv()
    make_html()
    print("Sample files written to", HERE)
