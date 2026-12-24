import io
import unittest

from app.core.text_extract import ExtractionError, extract_text, ocr_available


class TestExtraction(unittest.TestCase):
    def test_txt_and_type_checks(self):
        d = extract_text(b"Skills\nPython", "cv.txt")
        self.assertEqual(d.method, "plain-text")
        with self.assertRaises(ExtractionError):
            extract_text(b"not a pdf", "cv.pdf")
        with self.assertRaises(ExtractionError):
            extract_text(b"x", "cv.exe")
        with self.assertRaises(ExtractionError):
            extract_text(b"", "cv.txt")
        with self.assertRaises(ExtractionError):
            extract_text(b"a" * 2000, "cv.txt", max_bytes=1000)

    def test_docx(self):
        import docx
        doc = docx.Document()
        doc.add_paragraph("Skills")
        doc.add_paragraph("Python and Docker")
        buf = io.BytesIO()
        doc.save(buf)
        d = extract_text(buf.getvalue(), "cv.docx")
        self.assertIn("Python and Docker", d.text)

    def test_text_pdf(self):
        # Minimal valid single-page PDF so the test does not rely on undeclared reportlab
        stream = b"BT /F1 12 Tf 72 720 Td (Skills: Python, PostgreSQL) Tj ET"
        objs = [
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
            b"4 0 obj << /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream endobj\n",
            b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        ]
        pdf = bytearray(b"%PDF-1.4\n")
        offsets = []
        for obj in objs:
            offsets.append(len(pdf))
            pdf.extend(obj)
        xref = len(pdf)
        pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
        for off in offsets:
            pdf.extend(f"{off:010d} 00000 n \n".encode())
        pdf.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
        d = extract_text(bytes(pdf), "cv.pdf")
        self.assertEqual(d.method, "pypdf")
        self.assertIn("PostgreSQL", d.text)
        self.assertEqual(d.pages[0]["page"], 1)

    @unittest.skipUnless(ocr_available(), "tesseract not installed")
    def test_scanned_pdf_ocr(self):
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (1700, 400), "white")
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 64)
        except OSError:
            font = ImageFont.load_default()
        draw.text((60, 120), "Skills Python Kubernetes", fill="black", font=font)
        buf = io.BytesIO()
        img.save(buf, format="PDF", resolution=200)
        d = extract_text(buf.getvalue(), "scan.pdf")
        self.assertEqual(d.method, "tesseract-ocr")
        self.assertIn("Kubernetes", d.text)
