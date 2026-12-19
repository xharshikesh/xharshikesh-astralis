"""Saved bakery run, used only if the AI is unavailable during a demo."""
from .models import Extraction

MESSAGE = (
    "Hi! I need a website for my bakery. Should look modern and clean, and customers should "
    "be able to order online. I need it live before my shop's anniversary sale. Budget is around 20k."
)

EXTRACTION = Extraction.model_validate(
    {
        "requirements": [
            {"text": "A website for a bakery", "quote": "website for my bakery", "covers": ["goal"],
             "done_when": "The bakery website is live"},
            {"text": "Modern and clean look", "quote": "modern and clean", "covers": ["design"],
             "done_when": "The client approves the design as modern and clean"},
            {"text": "Customers can order online", "quote": "order online", "covers": ["features"],
             "done_when": "A customer can place an order on the site"},
            {"text": "Live before the anniversary sale (no date given)",
             "quote": "before my shop's anniversary sale", "covers": [],
             "done_when": "The site is live before the sale starts"},
            {"text": "Budget around 20k (currency not stated)", "quote": "Budget is around 20k",
             "covers": [], "done_when": "The work is delivered within the agreed budget"},
        ],
        "assumptions": [
            {"text": "The site should work well on mobile phones"},
            {"text": "Website text is in English"},
            {"text": "A product menu with prices is shown"},
        ],
    }
)

# One-click examples for the home screen. They work with or without an AI key.
EXAMPLES = [
    {"id": "bakery", "label": "Bakery website", "type": "website", "messages": [MESSAGE]},
    {"id": "kirana", "label": "Kirana shop (Hinglish)", "type": "website",
     "messages": ["website chahiye for my kirana shop, customers can send order on WhatsApp. Budget abhi decide nahi hai. Payment nahi chahiye."]},
    {"id": "changed", "label": "Client changes their mind", "type": "website",
     "messages": ["Hi, I need a website for my dental clinic so patients can book appointments online. Budget is 20000 rupees. Launch by 10 January.",
                  "Update: actually budget is 30000 rupees, and maybe a blog later. We don't need online payments."]},
    {"id": "salon", "label": "Salon booking app", "type": "webapp",
     "messages": ["App for my salon: bookings, reminders, and staff schedule. Customers should log in with phone OTP. Budget not decided."]},
]
