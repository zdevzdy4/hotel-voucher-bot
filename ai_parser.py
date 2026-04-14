"""
AI-powered booking text parser.
Uses OpenAI-compatible API to extract structured booking data from free-form text.
"""

import os
import json
from openai import OpenAI

SYSTEM_PROMPT = """You are a hotel booking data extraction assistant. 
Your task is to read the user's message (which may be in ANY language) and extract all booking information into a structured JSON format.

You MUST return ONLY valid JSON with no extra text, no markdown, no code blocks.

The JSON structure should be:
{
  "hotel_name": "string - name of the hotel",
  "hotel_address": "string or null - full address of the hotel",
  "hotel_phone": "string or null - contact phone number",
  "hotel_email": "string or null - contact email",
  "hotel_website": "string or null - website URL",
  "confirmation_number": "string or null - booking/reservation reference number",
  "check_in": "string - check-in date in DD/MM/YYYY format",
  "check_out": "string - check-out date in DD/MM/YYYY format",
  "rooms": [
    {
      "room_type": "string - type/category of room",
      "guests": ["string - guest names assigned to this room"],
      "meal_plan": "string or null - meal plan (e.g., All Inclusive, Half Board, Bed & Breakfast, Room Only, Full Board, Ultra All Inclusive)",
      "rate_per_night": "string or null - price per night with currency"
    }
  ],
  "guests": [
    {
      "name": "string - full name of guest",
      "passport": "string or null - passport number",
      "nationality": "string or null - nationality",
      "date_of_birth": "string or null - date of birth"
    }
  ],
  "total_price": "string or null - total price amount",
  "currency": "string or null - currency code or symbol",
  "payment_status": "string - payment/booking status, default to 'Confirmed'",
  "special_requests": "string or null - any special requests",
  "notes": "string or null - any additional notes or information",
  "extra_fields": {} 
}

IMPORTANT RULES:
1. Extract ALL information mentioned in the text, even if it doesn't fit standard fields - put extra info in "extra_fields"
2. If guests are not explicitly assigned to rooms, distribute them logically
3. If only one room is mentioned, assign all guests to it
4. Dates should be converted to DD/MM/YYYY format regardless of input format
5. If meal plan is mentioned in any language, translate it to English (e.g., "все включено" → "All Inclusive")
6. All output text must be in English
7. If information is not provided, use null (not empty string)
8. For room_type, use the exact category mentioned (e.g., "Deluxe Double", "Standard Twin", "Suite", "Superior Sea View")
9. If number of nights is mentioned but not dates, try to infer dates or put nights count in extra_fields
10. Always include the number of adults and children if mentioned, in extra_fields if not fitting elsewhere
11. "payment_status" should default to "Confirmed" unless explicitly stated otherwise
12. Return ONLY the JSON object, nothing else
"""


class BookingParser:
    """Parse free-form booking text into structured data using AI."""

    def __init__(self, api_key: str = None):
        self.client = OpenAI(
            api_key=api_key or os.environ.get("OPENAI_API_KEY"),
            base_url="https://api.openai.com/v1"
        )
        self.model = "gpt-4.1-mini"

    def parse(self, text: str) -> dict:
        """
        Parse booking text and return structured booking data.
        
        Args:
            text: Free-form text describing a booking (any language)
            
        Returns:
            dict: Structured booking data
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text}
                ],
                temperature=0.1,
                max_tokens=2000
            )

            content = response.choices[0].message.content.strip()

            # Remove potential markdown code blocks
            if content.startswith("```"):
                content = content.split("\n", 1)[1]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()
            
            if content.startswith("json"):
                content = content[4:].strip()

            booking_data = json.loads(content)
            
            # Validate and clean the data
            booking_data = self._validate(booking_data)
            
            return booking_data

        except json.JSONDecodeError as e:
            raise ValueError(f"AI returned invalid JSON: {e}\nRaw response: {content}")
        except Exception as e:
            raise ValueError(f"Error parsing booking text: {e}")

    def _validate(self, data: dict) -> dict:
        """Validate and clean the parsed booking data."""
        # Ensure required fields exist
        if not data.get("hotel_name"):
            data["hotel_name"] = "Hotel"
        
        if not data.get("check_in"):
            data["check_in"] = "N/A"
        
        if not data.get("check_out"):
            data["check_out"] = "N/A"

        # Ensure rooms is a list
        if not isinstance(data.get("rooms"), list):
            data["rooms"] = []

        # Ensure guests is a list
        if not isinstance(data.get("guests"), list):
            data["guests"] = []

        # Ensure each room has required fields
        for room in data["rooms"]:
            if not room.get("room_type"):
                room["room_type"] = "Standard Room"
            if not isinstance(room.get("guests"), list):
                room["guests"] = []

        # Ensure each guest has a name
        for guest in data["guests"]:
            if not guest.get("name"):
                guest["name"] = "Guest"

        # Default payment status
        if not data.get("payment_status"):
            data["payment_status"] = "Confirmed"

        # Clean null values for optional fields
        for key in ["hotel_address", "hotel_phone", "hotel_email", "hotel_website",
                     "confirmation_number", "total_price", "currency",
                     "special_requests", "notes"]:
            if data.get(key) is None:
                data[key] = ""

        # Clean extra_fields
        if not isinstance(data.get("extra_fields"), dict):
            data["extra_fields"] = {}
        
        # Remove empty extra_fields entries
        data["extra_fields"] = {k: v for k, v in data.get("extra_fields", {}).items() if v}

        return data


# ── Test ──
if __name__ == "__main__":
    parser = BookingParser()
    
    test_text = """
    Забронируйте пожалуйста отель Rixos Premium Belek
    Адрес: Ileribasi Mevkii, Belek, Antalya, Turkey
    Телефон: +90 242 710 2000
    
    Заезд 15 мая 2026, выезд 22 мая 2026
    
    Нужно 2 номера:
    1. Deluxe Room - для Иванова Петра Сергеевича (паспорт 1234567890, Россия) 
       и Ивановой Марии Александровны (паспорт 0987654321, Россия)
       Питание: Ультра все включено
       Цена: 250$ за ночь
    
    2. Standard Room - для Смирнова Алексея (паспорт 5555555555, Россия)
       Питание: Все включено
       Цена: 180$ за ночь
    
    Общая стоимость: $3,010
    Просьба: поздний выезд, номера рядом друг с другом
    Номер бронирования: RXS-2026-7891
    """
    
    result = parser.parse(test_text)
    print(json.dumps(result, indent=2, ensure_ascii=False))
