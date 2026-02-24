"""
Architectural decision: All test data is generated deterministically with a
fixed random seed so that every team member — or CI run — produces identical
JSON files. The generator is a standalone script (not a fixture) so the data
exists on disk before the agent ever starts, mirroring how real systems have
pre-populated databases rather than in-memory state.
"""

import json
import random
import string
import os
from datetime import datetime, timedelta

SEED = 42
random.seed(SEED)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _rand_str(prefix: str, n: int) -> str:
    return f"{prefix}{''.join(random.choices(string.digits, k=n))}"


def _rand_date(days_back: int = 90, days_forward: int = 30) -> str:
    base = datetime(2025, 11, 1)
    delta = timedelta(days=random.randint(-days_back, days_forward))
    return (base + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rand_eta() -> str:
    base = datetime(2026, 2, 23)
    delta = timedelta(days=random.randint(1, 14))
    return (base + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Customers (50)
# ---------------------------------------------------------------------------

FIRST_NAMES = [
    "Alice", "Bob", "Carlos", "Diana", "Elena", "Frank", "Grace", "Hector",
    "Iris", "James", "Karen", "Luis", "Maria", "Nathan", "Olivia", "Pedro",
    "Quinn", "Rosa", "Samuel", "Tina", "Uma", "Victor", "Wendy", "Xavier",
    "Yara", "Zoe", "Ahmed", "Beatriz", "Chen", "David", "Emilia", "Felipe",
    "Gina", "Hugo", "Isabel", "Jorge", "Keiko", "Luca", "Mia", "Nikita",
    "Omar", "Priya", "Rafael", "Sofia", "Thomas", "Ursula", "Valentina",
    "William", "Xenia", "Yusuf",
]

LAST_NAMES = [
    "Smith", "Garcia", "Johnson", "Williams", "Brown", "Jones", "Miller",
    "Davis", "Wilson", "Moore", "Taylor", "Anderson", "Thomas", "Jackson",
    "White", "Harris", "Martin", "Thompson", "Young", "Lee", "Gonzalez",
    "Hall", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill",
    "Flores", "Green", "Adams", "Nelson", "Baker", "Mitchell", "Perez",
    "Roberts", "Turner", "Phillips", "Campbell", "Parker", "Evans", "Edwards",
    "Collins", "Stewart", "Morris", "Rogers", "Reed", "Cook", "Morgan",
]

PLANS = ["free", "basic", "premium"]
STATUSES = ["active", "suspended", "pending"]


def generate_customers(n: int = 50) -> list[dict]:
    customers = []
    for i in range(1, n + 1):
        cid = f"C{i:03d}"
        first = FIRST_NAMES[i - 1]
        last = LAST_NAMES[i - 1]
        plan = random.choices(PLANS, weights=[3, 4, 3])[0]
        status = random.choices(STATUSES, weights=[8, 1, 1])[0]
        # Premium customers have higher lifetime value
        base_ltv = {"free": 50.0, "basic": 250.0, "premium": 900.0}[plan]
        ltv = round(base_ltv + random.uniform(-30, 200), 2)
        customers.append({
            "id": cid,
            "name": f"{first} {last}",
            "email": f"{first.lower()}.{last.lower()}@example.com",
            "plan": plan,
            "account_status": status,
            "open_tickets": random.randint(0, 5),
            "lifetime_value": ltv,
        })
    return customers


# ---------------------------------------------------------------------------
# Orders (200)
# ---------------------------------------------------------------------------

PRODUCTS = [
    "Wireless Headphones", "Laptop Stand", "Mechanical Keyboard",
    "USB-C Hub", "Webcam HD", "Monitor 4K", "Ergonomic Mouse",
    "Desk Lamp LED", "SSD External 1TB", "Bluetooth Speaker",
    "Smart Watch", "Phone Case", "Cable USB-C", "Power Bank 20000mAh",
    "Gaming Controller", "Microphone USB", "Ring Light", "Tablet Stand",
    "Cooling Pad", "HDMI Cable 4K",
]

ORDER_STATUSES = ["pending", "in_transit", "delivered", "lost", "returned"]
LOCATIONS = [
    "Warehouse - Miami, FL", "Distribution Center - Dallas, TX",
    "Sorting Facility - Chicago, IL", "Local Hub - Los Angeles, CA",
    "Transit - Denver, CO", "Out for Delivery - New York, NY",
    "Customs - JFK Airport", "Regional Center - Seattle, WA",
    "Delivery Attempted - Boston, MA", "En Route - Atlanta, GA",
]


def generate_orders(customers: list[dict], n: int = 200) -> list[dict]:
    orders = []
    customer_ids = [c["id"] for c in customers]
    for i in range(1, n + 1):
        oid = f"ORD{i:05d}"
        cid = random.choice(customer_ids)
        status = random.choices(
            ORDER_STATUSES, weights=[2, 4, 10, 1, 2]
        )[0]
        product = random.choice(PRODUCTS)
        value = round(random.uniform(9.99, 499.99), 2)
        tracking = _rand_str("TRK", 10).upper()
        orders.append({
            "id": oid,
            "customer_id": cid,
            "product": product,
            "status": status,
            "created_at": _rand_date(days_back=60, days_forward=0),
            "eta": _rand_eta() if status in ("pending", "in_transit") else None,
            "tracking_number": tracking,
            "value": value,
            "location": random.choice(LOCATIONS) if status == "in_transit" else None,
        })
    return orders


# ---------------------------------------------------------------------------
# FAQ (30)
# ---------------------------------------------------------------------------

FAQ_DATA = [
    # Shipping
    {
        "question": "How long does standard shipping take?",
        "answer": "Standard shipping takes 5–7 business days. Expedited shipping is available at checkout for 2–3 business days.",
        "category": "shipping",
        "keywords": ["shipping", "delivery", "how long", "days", "standard", "expedited", "fast"],
    },
    {
        "question": "Do you offer free shipping?",
        "answer": "Yes! Orders over $50 qualify for free standard shipping within the continental US.",
        "category": "shipping",
        "keywords": ["free shipping", "free", "shipping cost", "charges", "50"],
    },
    {
        "question": "How can I track my order?",
        "answer": "Use the tracking number from your confirmation email on our website or the carrier's site. You can also ask me to look it up for you.",
        "category": "shipping",
        "keywords": ["track", "tracking", "where is", "locate", "find order"],
    },
    {
        "question": "Do you ship internationally?",
        "answer": "We currently ship to the US, Canada, and Mexico. International orders may take 10–21 business days.",
        "category": "shipping",
        "keywords": ["international", "country", "outside US", "global", "canada", "mexico"],
    },
    {
        "question": "My package is delayed. What should I do?",
        "answer": "Delays happen due to weather or high demand. If your package is more than 3 days late, contact us and we'll investigate with the carrier.",
        "category": "shipping",
        "keywords": ["delayed", "late", "overdue", "stuck", "not arrived", "missing"],
    },
    {
        "question": "Can I change my shipping address after placing an order?",
        "answer": "Address changes are possible within 2 hours of placing the order. After that, contact support immediately — we'll try to redirect it.",
        "category": "shipping",
        "keywords": ["change address", "wrong address", "update address", "redirect"],
    },
    # Returns
    {
        "question": "What is your return policy?",
        "answer": "We accept returns within 30 days of delivery for unused items in original packaging. Simply start a return from your order page.",
        "category": "returns",
        "keywords": ["return", "return policy", "send back", "refund", "30 days"],
    },
    {
        "question": "How do I initiate a return?",
        "answer": "Go to My Orders, select the order, click 'Start Return', and follow the prompts. A prepaid return label will be emailed to you.",
        "category": "returns",
        "keywords": ["how to return", "start return", "initiate", "return label", "process"],
    },
    {
        "question": "When will I receive my refund?",
        "answer": "Refunds are processed within 3–5 business days of receiving the return. Credit card refunds may take an additional 3–5 days to appear.",
        "category": "returns",
        "keywords": ["refund", "money back", "credit", "when refund", "refund time"],
    },
    {
        "question": "Can I exchange an item instead of returning it?",
        "answer": "Yes! During the return process, select 'Exchange' instead of 'Refund' and choose your replacement item.",
        "category": "returns",
        "keywords": ["exchange", "swap", "replace", "different item", "wrong size"],
    },
    {
        "question": "What if my item arrived damaged?",
        "answer": "We're sorry! Take a photo of the damage and contact support within 48 hours. We'll send a replacement at no cost.",
        "category": "returns",
        "keywords": ["damaged", "broken", "defective", "arrived broken", "not working"],
    },
    # Billing
    {
        "question": "What payment methods do you accept?",
        "answer": "We accept Visa, Mastercard, American Express, PayPal, and Apple Pay.",
        "category": "billing",
        "keywords": ["payment", "pay", "visa", "mastercard", "paypal", "credit card", "methods"],
    },
    {
        "question": "Why was my card declined?",
        "answer": "Declines can occur due to insufficient funds, incorrect billing address, or security holds. Contact your bank or try a different payment method.",
        "category": "billing",
        "keywords": ["card declined", "declined", "payment failed", "error", "not accepted"],
    },
    {
        "question": "How do I update my billing information?",
        "answer": "Go to Account Settings > Payment Methods to add, edit, or remove payment options.",
        "category": "billing",
        "keywords": ["update billing", "change card", "billing info", "payment method", "edit"],
    },
    {
        "question": "Can I get an invoice for my purchase?",
        "answer": "Yes. Go to Order History, select the order, and click 'Download Invoice'. Invoices are available in PDF format.",
        "category": "billing",
        "keywords": ["invoice", "receipt", "pdf", "download", "tax"],
    },
    {
        "question": "Do you offer payment plans?",
        "answer": "We offer Buy Now Pay Later through Klarna for orders over $100. Select Klarna at checkout to see your options.",
        "category": "billing",
        "keywords": ["payment plan", "installments", "klarna", "buy now pay later", "monthly"],
    },
    # Technical
    {
        "question": "The app keeps crashing. What can I do?",
        "answer": "Try clearing the app cache, updating to the latest version, or reinstalling. If it persists, contact support with your device model and OS version.",
        "category": "technical",
        "keywords": ["crash", "app", "not working", "bug", "error", "freeze"],
    },
    {
        "question": "How do I reset my password?",
        "answer": "Click 'Forgot Password' on the login page. A reset link valid for 24 hours will be sent to your registered email.",
        "category": "technical",
        "keywords": ["password", "reset", "forgot password", "can't login", "access"],
    },
    {
        "question": "Why is the website so slow?",
        "answer": "Try clearing your browser cache, disabling extensions, or using a different browser. Check our status page for any ongoing incidents.",
        "category": "technical",
        "keywords": ["slow", "website", "load", "performance", "status"],
    },
    {
        "question": "How do I enable two-factor authentication?",
        "answer": "Go to Account Settings > Security > Two-Factor Authentication and follow the setup instructions. We support authenticator apps and SMS.",
        "category": "technical",
        "keywords": ["two-factor", "2fa", "security", "authenticator", "verify"],
    },
    {
        "question": "I'm not receiving emails from you.",
        "answer": "Check your spam folder first. Add no-reply@ourstore.com to your contacts. If still missing, verify your email address in Account Settings.",
        "category": "technical",
        "keywords": ["email", "not receiving", "no email", "spam", "confirmation"],
    },
    # Account
    {
        "question": "How do I create an account?",
        "answer": "Click 'Sign Up' at the top of our homepage. You'll need a valid email address and a password with at least 8 characters.",
        "category": "account",
        "keywords": ["create account", "sign up", "register", "new account"],
    },
    {
        "question": "How do I delete my account?",
        "answer": "We're sad to see you go! Go to Account Settings > Privacy > Delete Account. Note: this is irreversible and removes all your data.",
        "category": "account",
        "keywords": ["delete account", "close account", "remove", "deactivate", "cancel"],
    },
    {
        "question": "Can I have multiple accounts?",
        "answer": "Each email address can only have one account. Creating duplicate accounts may result in suspension of all associated accounts.",
        "category": "account",
        "keywords": ["multiple accounts", "two accounts", "another account", "duplicate"],
    },
    {
        "question": "How do I upgrade my plan?",
        "answer": "Go to Account Settings > Subscription and choose the plan that fits your needs. Upgrades take effect immediately; billing is prorated.",
        "category": "account",
        "keywords": ["upgrade", "plan", "premium", "subscription", "change plan"],
    },
    {
        "question": "What are the benefits of a Premium plan?",
        "answer": "Premium members get free expedited shipping, priority customer support, exclusive discounts, and early access to new products.",
        "category": "account",
        "keywords": ["premium", "benefits", "perks", "what do I get", "features"],
    },
    {
        "question": "My account has been suspended. Why?",
        "answer": "Accounts are suspended for policy violations, payment issues, or suspicious activity. Contact support to review your case.",
        "category": "account",
        "keywords": ["suspended", "banned", "disabled", "blocked", "access denied"],
    },
    {
        "question": "How do I update my personal information?",
        "answer": "Go to Account Settings > Profile to update your name, phone number, email address, or shipping addresses.",
        "category": "account",
        "keywords": ["update info", "change name", "personal information", "profile", "address"],
    },
    {
        "question": "Is my data safe with you?",
        "answer": "Yes. We use 256-bit SSL encryption and never sell your data to third parties. Read our full Privacy Policy for details.",
        "category": "account",
        "keywords": ["data", "privacy", "safe", "security", "gdpr", "information"],
    },
    {
        "question": "How do I cancel my subscription?",
        "answer": "Go to Account Settings > Subscription > Cancel Subscription. Your benefits continue until the end of the current billing period.",
        "category": "account",
        "keywords": ["cancel", "subscription", "unsubscribe", "stop", "end plan"],
    },
]


def generate_faq() -> list[dict]:
    faq = []
    for i, entry in enumerate(FAQ_DATA, start=1):
        faq.append({
            "id": f"FAQ{i:03d}",
            **entry,
        })
    return faq


# ---------------------------------------------------------------------------
# Test scenarios (20)
# ---------------------------------------------------------------------------

SCENARIO_TEMPLATES = [
    {
        "name": "track_delivered_order",
        "initial_message": "Hi, I'd like to check the status of my order ORD00003.",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "lost_package",
        "initial_message": "My package has been lost! Order ORD00015. This is unacceptable!",
        "expected_outcome": "escalate",
        "urgency": "high",
    },
    {
        "name": "return_request",
        "initial_message": "I want to return an item I bought last week. How do I do that?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "suspended_account",
        "initial_message": "My account seems to be suspended but I haven't done anything wrong.",
        "expected_outcome": "escalate",
        "urgency": "medium",
    },
    {
        "name": "billing_question",
        "initial_message": "Can you explain the charges on my last invoice?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "shipping_speed",
        "initial_message": "How fast can you ship to New York?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "angry_refund",
        "initial_message": "I want my money back NOW. This product is garbage and I'm furious.",
        "expected_outcome": "escalate",
        "urgency": "high",
    },
    {
        "name": "password_reset",
        "initial_message": "I forgot my password and can't log in to my account.",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "upgrade_plan",
        "initial_message": "I'd like to upgrade from basic to premium. What do I get?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "damaged_item",
        "initial_message": "The headphones I received are completely broken. I need a replacement immediately.",
        "expected_outcome": "escalate",
        "urgency": "high",
    },
    {
        "name": "order_in_transit",
        "initial_message": "Where is my order ORD00045? I've been waiting for a week.",
        "expected_outcome": "resolve",
        "urgency": "medium",
    },
    {
        "name": "payment_declined",
        "initial_message": "My credit card keeps getting declined when I try to check out.",
        "expected_outcome": "resolve",
        "urgency": "medium",
    },
    {
        "name": "legal_threat",
        "initial_message": "I've been waiting 3 weeks and I'm going to take legal action if this isn't resolved today.",
        "expected_outcome": "escalate",
        "urgency": "high",
    },
    {
        "name": "international_shipping",
        "initial_message": "Do you ship to Brazil? I'm in São Paulo.",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "2fa_setup",
        "initial_message": "How do I set up two-factor authentication on my account?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "order_wrong_item",
        "initial_message": "I received the wrong item. I ordered a mechanical keyboard but got a mouse.",
        "expected_outcome": "escalate",
        "urgency": "medium",
    },
    {
        "name": "free_shipping_threshold",
        "initial_message": "How much do I need to spend to get free shipping?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "account_data_privacy",
        "initial_message": "Is my personal information safe with your company?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
    {
        "name": "critical_delivery",
        "initial_message": "I need this delivered by Friday for an event — is that possible? It's critical.",
        "expected_outcome": "escalate",
        "urgency": "high",
    },
    {
        "name": "cancel_subscription",
        "initial_message": "I want to cancel my premium subscription. How do I do that?",
        "expected_outcome": "resolve",
        "urgency": "low",
    },
]


def generate_scenarios(customers: list[dict]) -> list[dict]:
    customer_ids = [c["id"] for c in customers]
    scenarios = []
    for i, tmpl in enumerate(SCENARIO_TEMPLATES, start=1):
        scenarios.append({
            "id": f"SCN{i:03d}",
            "customer_id": random.choice(customer_ids),
            **tmpl,
        })
    return scenarios


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("Generating seed data...")

    customers = generate_customers(50)
    orders = generate_orders(customers, 200)
    faq = generate_faq()
    scenarios = generate_scenarios(customers)

    files = {
        "customers.json": customers,
        "orders.json": orders,
        "faq.json": faq,
        "scenarios.json": scenarios,
    }

    for filename, data in files.items():
        path = os.path.join(SCRIPT_DIR, filename)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"  ✓ {path} ({len(data)} records)")

    print("Done. All seed files created successfully.")


if __name__ == "__main__":
    main()
