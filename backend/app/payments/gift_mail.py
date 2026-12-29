"""After a gift is paid: tell the buyer (with the code) and, if they gave one, email the receiver."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.payments import GiftCard, Payment
from app.models.user import User
from app.services.mailer import send_email
from app.services.notices import notify


def gift_paid(db: Session, p: Payment) -> None:
    card = db.get(GiftCard, p.gift_card_id) if p.gift_card_id else None
    buyer = db.get(User, p.payer_user_id) if p.payer_user_id else None
    if card is None:
        return
    amount = f"{card.amount_cents / 100:,.0f}"
    notify(db, buyer, "payment.gift", commit=False, amount=amount, name=card.recipient_name, code=card.code)
    if card.recipient_email:
        sender = (buyer.profile.full_name.split() or ["A friend"])[0] if buyer and buyer.profile else "A friend"
        web = get_settings().web_base_url.rstrip("/")
        text = (f"Hello {card.recipient_name},\n\n{sender} sent you a gift of {amount} Birr for lessons on Lisan AI Tutor."
                + (f"\n\nTheir message: “{card.message}”" if card.message else "")
                + f"\n\nYour gift code: {card.code}\n\nSign in (or create an account) at {web}, open Profile → Gifts and enter the code. "
                  "It pays for lessons and lesson packages for a year.\n\n— Lisan AI Tutor")
        send_email(card.recipient_email, "A Lisan lesson gift for you", text)
