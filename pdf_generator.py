"""
PDF Booking Confirmation Generator
Generates a professional, modern PDF booking confirmation document.
"""

import os
import io
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.lib.colors import HexColor, white, black
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.pdfgen import canvas
from reportlab.lib import colors


# ── Color Palette ──────────────────────────────────────────────
PRIMARY = HexColor("#1B3A4B")       # Dark navy blue
SECONDARY = HexColor("#3D7EA6")     # Medium blue
ACCENT = HexColor("#5BA4CF")        # Light blue accent
LIGHT_BG = HexColor("#F0F5F9")      # Very light blue-gray background
DARK_TEXT = HexColor("#1A1A2E")     # Near-black for text
MEDIUM_TEXT = HexColor("#4A4A6A")   # Medium gray for secondary text
LIGHT_TEXT = HexColor("#7A7A9A")    # Light gray for labels
BORDER_COLOR = HexColor("#D0D8E0")  # Light border
SUCCESS_GREEN = HexColor("#27AE60") # Green for confirmed status
WHITE = white


class BookingPDFGenerator:
    """Generates a professional PDF booking confirmation."""

    def __init__(self):
        self.width, self.height = A4
        self.margin = 15 * mm

    def generate(self, booking_data: dict, output_path: str) -> str:
        """
        Generate a PDF booking confirmation.

        booking_data should contain:
        - hotel_name: str
        - hotel_address: str (optional)
        - hotel_phone: str (optional)
        - hotel_email: str (optional)
        - hotel_website: str (optional)
        - confirmation_number: str (optional)
        - check_in: str
        - check_out: str
        - rooms: list of dicts with keys:
            - room_type: str
            - guests: list of str (guest names)
            - meal_plan: str (optional)
            - rate_per_night: str (optional)
        - guests: list of dicts with keys:
            - name: str
            - passport: str (optional)
            - nationality: str (optional)
        - total_price: str (optional)
        - currency: str (optional)
        - payment_status: str (optional)
        - special_requests: str (optional)
        - notes: str (optional)
        - extra_fields: dict (optional) - any additional fields
        """
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=A4)
        self._draw_page(c, booking_data)
        c.save()
        buf.seek(0)

        with open(output_path, 'wb') as f:
            f.write(buf.read())

        return output_path

    def _draw_page(self, c, data):
        """Draw the full booking confirmation page."""
        w, h = self.width, self.height
        m = self.margin
        y = h  # Start from top

        # ── Background ──
        c.setFillColor(WHITE)
        c.rect(0, 0, w, h, fill=1, stroke=0)

        # ── Top accent line ──
        c.setFillColor(PRIMARY)
        c.rect(0, h - 6 * mm, w, 6 * mm, fill=1, stroke=0)

        # ── Header section ──
        y = h - 10 * mm

        # Header background
        c.setFillColor(LIGHT_BG)
        c.rect(0, y - 42 * mm, w, 42 * mm, fill=1, stroke=0)

        # Hotel name — auto-shrink for long names
        y -= 10 * mm
        c.setFillColor(PRIMARY)
        hotel_name = data.get("hotel_name", "Hotel").upper()
        max_width = w - 2 * m
        font_size = 18
        while font_size > 10:
            c.setFont("Helvetica-Bold", font_size)
            if c.stringWidth(hotel_name, "Helvetica-Bold", font_size) <= max_width:
                break
            font_size -= 0.5
        c.drawString(m, y, hotel_name)

        # Hotel contact info
        y -= 6 * mm
        c.setFont("Helvetica", 8.5)
        c.setFillColor(MEDIUM_TEXT)
        contact_parts = []
        if data.get("hotel_address"):
            contact_parts.append(data["hotel_address"])
        if data.get("hotel_phone"):
            contact_parts.append(f"Tel: {data['hotel_phone']}")
        if data.get("hotel_email"):
            contact_parts.append(f"Email: {data['hotel_email']}")
        if data.get("hotel_website"):
            contact_parts.append(data["hotel_website"])

        contact_line = "  |  ".join(contact_parts) if contact_parts else ""
        # Split long contact into multiple lines
        if len(contact_line) > 95:
            mid = len(contact_parts) // 2
            line1 = "  |  ".join(contact_parts[:mid])
            line2 = "  |  ".join(contact_parts[mid:])
            c.drawString(m, y, line1)
            y -= 4 * mm
            c.drawString(m, y, line2)
        else:
            c.drawString(m, y, contact_line)

        # "BOOKING CONFIRMATION" title
        y -= 12 * mm
        c.setFont("Helvetica-Bold", 14)
        c.setFillColor(SECONDARY)
        c.drawString(m, y, "BOOKING CONFIRMATION")

        # Confirmation number on the right
        conf_num = data.get("confirmation_number", "")
        if conf_num:
            c.setFont("Helvetica-Bold", 10)
            c.setFillColor(PRIMARY)
            c.drawRightString(w - m, y, f"Ref: {conf_num}")

        # Status badge
        y -= 7 * mm
        status = data.get("payment_status", "Confirmed")
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(SUCCESS_GREEN)
        c.drawString(m, y, f"● {status.upper()}")

        # (Removed "Generated" date — not needed)

        # ── Separator ──
        y -= 6 * mm
        c.setStrokeColor(BORDER_COLOR)
        c.setLineWidth(0.5)
        c.line(m, y, w - m, y)

        # ── Stay Details Section ──
        y -= 12 * mm
        y = self._draw_section_title(c, "STAY DETAILS", m, y)
        y -= 10 * mm

        # Check-in / Check-out / Nights — aligned in a clean row
        check_in = data.get("check_in", "N/A")
        check_out = data.get("check_out", "N/A")
        nights = data.get("nights", "")
        if not nights:
            nights = self._calc_nights(check_in, check_out)

        content_width = w - 2 * m
        col_width = content_width / 3
        col_x = [m, m + col_width, m + 2 * col_width]

        # Labels row
        c.setFont("Helvetica", 8)
        c.setFillColor(LIGHT_TEXT)
        c.drawString(col_x[0], y, "Check-in")
        c.drawString(col_x[1], y, "Check-out")
        if nights:
            c.drawString(col_x[2], y, "Nights")

        # Values row
        y -= 6 * mm
        c.setFont("Helvetica-Bold", 11)
        c.setFillColor(DARK_TEXT)
        c.drawString(col_x[0], y, check_in)
        c.drawString(col_x[1], y, check_out)
        if nights:
            c.drawString(col_x[2], y, str(nights))

        y -= 6 * mm

        # ── Room Details Section ──
        rooms = data.get("rooms", [])
        if rooms:
            y -= 4 * mm
            y = self._draw_section_title(c, "ROOM DETAILS", m, y)
            y -= 3 * mm

            for i, room in enumerate(rooms):
                if y < 60 * mm:
                    c.showPage()
                    y = self.height - self.margin - 10 * mm
                    # Redraw top accent on new page
                    c.setFillColor(PRIMARY)
                    c.rect(0, self.height - 6 * mm, self.width, 6 * mm, fill=1, stroke=0)

                # Room card background
                card_height = 18 * mm
                room_guests = room.get("guests", [])
                if room_guests:
                    card_height += len(room_guests) * 4.5 * mm
                meal = room.get("meal_plan", "")
                rate = room.get("rate_per_night", "")
                if meal:
                    card_height += 5 * mm
                if rate:
                    card_height += 5 * mm

                c.setFillColor(LIGHT_BG)
                c.roundRect(m, y - card_height, w - 2 * m, card_height, 3, fill=1, stroke=0)

                # Room number label
                inner_x = m + 4 * mm
                ry = y - 5 * mm
                c.setFont("Helvetica-Bold", 9)
                c.setFillColor(SECONDARY)
                room_label = room.get("room_type", f"Room {i+1}")
                c.drawString(inner_x, ry, f"Room {i+1}: {room_label}")

                # Guests in this room
                if room_guests:
                    ry -= 5.5 * mm
                    c.setFont("Helvetica", 8)
                    c.setFillColor(LIGHT_TEXT)
                    c.drawString(inner_x, ry, "Guests:")
                    for guest_name in room_guests:
                        ry -= 4.5 * mm
                        c.setFont("Helvetica", 8.5)
                        c.setFillColor(DARK_TEXT)
                        c.drawString(inner_x + 12 * mm, ry, f"• {guest_name}")

                # Meal plan
                if meal:
                    ry -= 5.5 * mm
                    c.setFont("Helvetica", 8)
                    c.setFillColor(LIGHT_TEXT)
                    c.drawString(inner_x, ry, "Meal Plan:")
                    c.setFont("Helvetica", 8.5)
                    c.setFillColor(DARK_TEXT)
                    c.drawString(inner_x + 22 * mm, ry, meal)

                # Rate
                if rate:
                    ry -= 5.5 * mm
                    c.setFont("Helvetica", 8)
                    c.setFillColor(LIGHT_TEXT)
                    c.drawString(inner_x, ry, "Rate:")
                    c.setFont("Helvetica-Bold", 8.5)
                    c.setFillColor(DARK_TEXT)
                    c.drawString(inner_x + 22 * mm, ry, rate)

                y -= card_height + 3 * mm

        # ── Guest Information Section ──
        # Only show if guests have passport/nationality/DOB details (avoid duplicating room guest list)
        guests = data.get("guests", [])
        guests_with_details = [g for g in guests if g.get("passport") or g.get("nationality") or g.get("date_of_birth")]
        if guests_with_details:
            if y < 50 * mm:
                c.showPage()
                y = self.height - self.margin - 10 * mm
                c.setFillColor(PRIMARY)
                c.rect(0, self.height - 6 * mm, self.width, 6 * mm, fill=1, stroke=0)

            y -= 4 * mm
            y = self._draw_section_title(c, "GUEST INFORMATION", m, y)
            y -= 8 * mm

            for guest in guests_with_details:
                if y < 30 * mm:
                    c.showPage()
                    y = self.height - self.margin - 10 * mm
                    c.setFillColor(PRIMARY)
                    c.rect(0, self.height - 6 * mm, self.width, 6 * mm, fill=1, stroke=0)

                c.setFont("Helvetica-Bold", 9)
                c.setFillColor(DARK_TEXT)
                c.drawString(m + 4 * mm, y, guest.get("name", "Guest"))

                details = []
                if guest.get("passport"):
                    details.append(f"Passport: {guest['passport']}")
                if guest.get("nationality"):
                    details.append(f"Nationality: {guest['nationality']}")
                if guest.get("date_of_birth"):
                    details.append(f"DOB: {guest['date_of_birth']}")

                if details:
                    y -= 4.5 * mm
                    c.setFont("Helvetica", 8)
                    c.setFillColor(MEDIUM_TEXT)
                    c.drawString(m + 4 * mm, y, "  |  ".join(details))

                y -= 6 * mm

        # ── Pricing Section ──
        total = data.get("total_price", "")
        currency = data.get("currency", "")
        if total:
            if y < 40 * mm:
                c.showPage()
                y = self.height - self.margin - 10 * mm
                c.setFillColor(PRIMARY)
                c.rect(0, self.height - 6 * mm, self.width, 6 * mm, fill=1, stroke=0)

            y -= 4 * mm
            c.setStrokeColor(BORDER_COLOR)
            c.setLineWidth(0.5)
            c.line(m, y, w - m, y)
            y -= 8 * mm

            # Total price box
            c.setFillColor(PRIMARY)
            c.roundRect(w - m - 60 * mm, y - 10 * mm, 60 * mm, 14 * mm, 3, fill=1, stroke=0)
            c.setFont("Helvetica", 8)
            c.setFillColor(HexColor("#B0C4DE"))
            c.drawString(w - m - 56 * mm, y, "TOTAL AMOUNT")
            c.setFont("Helvetica-Bold", 13)
            c.setFillColor(WHITE)
            price_text = f"{currency} {total}" if currency else total
            c.drawString(w - m - 56 * mm, y - 7 * mm, price_text)

            y -= 16 * mm

        # ── Special Requests / Notes ──
        special = data.get("special_requests", "")
        notes = data.get("notes", "")
        combined_notes = ""
        if special:
            combined_notes += special
        if notes:
            if combined_notes:
                combined_notes += "\n"
            combined_notes += notes

        if combined_notes:
            if y < 40 * mm:
                c.showPage()
                y = self.height - self.margin - 10 * mm
                c.setFillColor(PRIMARY)
                c.rect(0, self.height - 6 * mm, self.width, 6 * mm, fill=1, stroke=0)

            y -= 2 * mm
            y = self._draw_section_title(c, "NOTES & SPECIAL REQUESTS", m, y)
            y -= 3 * mm

            c.setFillColor(HexColor("#FFF8E7"))
            c.roundRect(m, y - 14 * mm, w - 2 * m, 14 * mm, 3, fill=1, stroke=0)
            c.setStrokeColor(HexColor("#F0D060"))
            c.setLineWidth(0.5)
            c.roundRect(m, y - 14 * mm, w - 2 * m, 14 * mm, 3, fill=0, stroke=1)

            c.setFont("Helvetica", 8.5)
            c.setFillColor(DARK_TEXT)
            # Split notes into lines
            lines = combined_notes.split("\n")
            ny = y - 4 * mm
            for line in lines[:4]:
                if len(line) > 100:
                    line = line[:97] + "..."
                c.drawString(m + 4 * mm, ny, line)
                ny -= 4 * mm

            y -= 18 * mm

        # ── Extra Fields ──
        extra = data.get("extra_fields", {})
        if extra:
            if y < 40 * mm:
                c.showPage()
                y = self.height - self.margin - 10 * mm
                c.setFillColor(PRIMARY)
                c.rect(0, self.height - 6 * mm, self.width, 6 * mm, fill=1, stroke=0)

            y -= 4 * mm
            y = self._draw_section_title(c, "ADDITIONAL INFORMATION", m, y)
            y -= 8 * mm

            for key, value in extra.items():
                if y < 20 * mm:
                    c.showPage()
                    y = self.height - self.margin - 10 * mm
                    c.setFillColor(PRIMARY)
                    c.rect(0, self.height - 6 * mm, self.width, 6 * mm, fill=1, stroke=0)

                c.setFont("Helvetica", 8)
                c.setFillColor(LIGHT_TEXT)
                c.drawString(m + 4 * mm, y, f"{key}:")
                c.setFont("Helvetica", 8.5)
                c.setFillColor(DARK_TEXT)
                val_str = str(value)
                if len(val_str) > 80:
                    val_str = val_str[:77] + "..."
                c.drawString(m + 40 * mm, y, val_str)
                y -= 5 * mm

        # ── Footer ──
        # Bottom accent line
        c.setFillColor(PRIMARY)
        c.rect(0, 0, w, 4 * mm, fill=1, stroke=0)

        # Footer text
        c.setFont("Helvetica", 7)
        c.setFillColor(LIGHT_TEXT)
        c.drawCentredString(w / 2, 7 * mm,
            "This document serves as confirmation of your reservation. Please present it upon check-in.")
        c.drawCentredString(w / 2, 12 * mm,
            f"© {datetime.now().year} {data.get('hotel_name', 'Hotel')} — All rights reserved")

    def _draw_section_title(self, c, title, x, y):
        """Draw a section title with an accent line."""
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(PRIMARY)
        c.drawString(x, y, title)
        # Accent underline
        text_width = c.stringWidth(title, "Helvetica-Bold", 9)
        c.setStrokeColor(ACCENT)
        c.setLineWidth(1.5)
        c.line(x, y - 2, x + text_width, y - 2)
        return y

    def _draw_info_pair(self, c, label, value, x, y):
        """Draw a label-value pair."""
        c.setFont("Helvetica", 8)
        c.setFillColor(LIGHT_TEXT)
        c.drawString(x, y, label)
        y -= 5 * mm
        c.setFont("Helvetica-Bold", 10)
        c.setFillColor(DARK_TEXT)
        c.drawString(x, y, value)
        return y

    def _calc_nights(self, check_in, check_out):
        """Try to calculate number of nights from date strings."""
        formats = [
            "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d %B %Y", "%d %b %Y",
            "%B %d, %Y", "%b %d, %Y", "%d-%m-%Y"
        ]
        d_in = d_out = None
        for fmt in formats:
            try:
                d_in = datetime.strptime(check_in.strip(), fmt)
                break
            except ValueError:
                continue
        for fmt in formats:
            try:
                d_out = datetime.strptime(check_out.strip(), fmt)
                break
            except ValueError:
                continue
        if d_in and d_out:
            delta = (d_out - d_in).days
            if delta > 0:
                return delta
        return ""


# ── Convenience function ──
def generate_booking_pdf(booking_data: dict, output_path: str) -> str:
    """Generate a booking confirmation PDF and return the file path."""
    gen = BookingPDFGenerator()
    return gen.generate(booking_data, output_path)


# ── Test ──
if __name__ == "__main__":
    test_data = {
        "hotel_name": "Grand Azure Resort & Spa",
        "hotel_address": "123 Seaside Boulevard, Antalya, Turkey",
        "hotel_phone": "+90 242 555 0100",
        "hotel_email": "reservations@grandazure.com",
        "hotel_website": "www.grandazure.com",
        "confirmation_number": "GAR-2026-04587",
        "check_in": "20/04/2026",
        "check_out": "27/04/2026",
        "rooms": [
            {
                "room_type": "Deluxe Sea View Double",
                "guests": ["John Smith", "Jane Smith"],
                "meal_plan": "All Inclusive",
                "rate_per_night": "$180 per night"
            },
            {
                "room_type": "Standard Twin Room",
                "guests": ["Robert Johnson"],
                "meal_plan": "Bed & Breakfast",
                "rate_per_night": "$120 per night"
            }
        ],
        "guests": [
            {"name": "John Smith", "passport": "AB1234567", "nationality": "British"},
            {"name": "Jane Smith", "passport": "AB1234568", "nationality": "British"},
            {"name": "Robert Johnson", "passport": "CD9876543", "nationality": "American"}
        ],
        "total_price": "2,340",
        "currency": "USD",
        "payment_status": "Confirmed — Fully Paid",
        "special_requests": "Late check-in requested (approx. 23:00). Extra pillows for Room 1.",
        "notes": "Airport transfer included."
    }

    path = generate_booking_pdf(test_data, "/home/ubuntu/hotel-voucher-bot/test_voucher.pdf")
    print(f"Test PDF generated: {path}")
