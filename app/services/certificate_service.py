from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfgen import canvas


def generate_certificate_pdf(certificate) -> BytesIO:
    """Render a polished landscape A4 PDF certificate using ReportLab."""
    buffer = BytesIO()
    width, height = landscape(A4)
    c = canvas.Canvas(buffer, pagesize=landscape(A4))
    c.setTitle(f"{certificate.title} - {certificate.recipient_name}")

    # Soft off-white background
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.rect(0, 0, width, height, fill=1, stroke=0)

    # Top accent bar (Indigo -> Violet feel)
    c.setFillColor(colors.HexColor("#4F46E5"))
    c.rect(0, height - 18, width, 18, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#7C3AED"))
    c.rect(0, 0, width, 12, fill=1, stroke=0)

    # Outer & inner decorative borders
    c.setStrokeColor(colors.HexColor("#4F46E5"))
    c.setLineWidth(2.5)
    c.rect(32, 32, width - 64, height - 64, fill=0, stroke=1)

    c.setStrokeColor(colors.HexColor("#C7D2FE"))
    c.setLineWidth(1)
    c.rect(42, 42, width - 84, height - 84, fill=0, stroke=1)

    # Brand header
    c.setFillColor(colors.HexColor("#4F46E5"))
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width / 2, height - 85, "CAMPUSSYNC")

    c.setFillColor(colors.HexColor("#64748B"))
    c.setFont("Helvetica", 9)
    c.drawCentredString(width / 2, height - 102, "ONE CAMPUS. EVERY OPPORTUNITY.  |  VERIFIED DIGITAL CREDENTIAL")

    # Certificate Title
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 34)
    c.drawCentredString(width / 2, height - 160, certificate.title.upper())

    # Subtitle
    c.setFillColor(colors.HexColor("#475569"))
    c.setFont("Helvetica", 13)
    c.drawCentredString(width / 2, height - 195, "This certificate is proudly presented to")

    # Recipient Name
    c.setFillColor(colors.HexColor("#312E81"))
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(width / 2, height - 245, certificate.recipient_name)

    # Divider under name
    c.setStrokeColor(colors.HexColor("#818CF8"))
    c.setLineWidth(1.5)
    c.line(width / 2 - 190, height - 258, width / 2 + 190, height - 258)

    # Event description
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica", 13)
    c.drawCentredString(
        width / 2,
        height - 295,
        "for active participation and verified attendance in the campus event",
    )

    c.setFillColor(colors.HexColor("#4F46E5"))
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(width / 2, height - 330, certificate.event_name)

    c.setFillColor(colors.HexColor("#475569"))
    c.setFont("Helvetica", 12)
    c.drawCentredString(width / 2, height - 358, f"Organized by {certificate.organization_name}")

    # Footer Signature & Metadata
    y_sig = 115
    # Left: Issue Date
    c.setStrokeColor(colors.HexColor("#94A3B8"))
    c.setLineWidth(1)
    c.line(95, y_sig, 275, y_sig)
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(185, y_sig + 10, certificate.issue_date.strftime("%B %d, %Y"))
    c.setFillColor(colors.HexColor("#64748B"))
    c.setFont("Helvetica", 9)
    c.drawCentredString(185, y_sig - 15, "DATE OF ISSUE")

    # Center: Seal / Certificate ID
    c.setFillColor(colors.HexColor("#EEF2FF"))
    c.setStrokeColor(colors.HexColor("#4F46E5"))
    c.setLineWidth(1.5)
    c.circle(width / 2, y_sig + 12, 34, fill=1, stroke=1)
    c.setFillColor(colors.HexColor("#4F46E5"))
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(width / 2, y_sig + 16, "VERIFIED")
    c.setFont("Helvetica", 7)
    c.drawCentredString(width / 2, y_sig + 5, "CAMPUSSYNC")

    c.setFillColor(colors.HexColor("#475569"))
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(width / 2, y_sig - 36, f"Certificate ID: {certificate.certificate_code}")

    # Right: Authorized Signatory
    c.setStrokeColor(colors.HexColor("#94A3B8"))
    c.setLineWidth(1)
    c.line(width - 275, y_sig, width - 95, y_sig)
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(width - 185, y_sig + 10, certificate.authorized_signatory)
    c.setFillColor(colors.HexColor("#64748B"))
    c.setFont("Helvetica", 9)
    c.drawCentredString(width - 185, y_sig - 15, "AUTHORIZED SIGNATORY")

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer
