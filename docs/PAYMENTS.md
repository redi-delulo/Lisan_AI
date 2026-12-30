# Payments, earnings and payouts (Phase 8)

Provider: **Chapa** (Telebirr, CBE Birr, bank transfer and cards in one checkout). The code talks to providers through
`app/payments/providers.py`, so Telebirr direct or Stripe can be added later without changing the booking logic.

## Lesson payment flow

1. Student requests a lesson → (guardian approves, for children) → tutor accepts. The booking becomes `accepted` with `payment_status = awaiting_payment` (free lessons: `not_required`).
2. The payer presses **Pay**. Adults pay for themselves; for a child, the linked **parent pays** (children never see a pay button).
3. The API creates a `payments` row with a random `tx_ref`, the amount in santim, and the split, then calls Chapa `POST /transaction/initialize` and sends the payer to Chapa's checkout.
4. Chapa calls our callback (`GET /api/v1/payments/chapa/callback`) and/or webhook (`POST /api/v1/payments/chapa/webhook`), and returns the payer to `/bookings?payment=<id>`, which checks the status.
5. **None of those messages are trusted.** Each one only triggers `GET /transaction/verify/{tx_ref}`; the payment is marked paid only if Chapa says `success` **and** the amount and currency match exactly. Repeats are harmless.
6. When paid, the tutor's meeting link becomes visible and both sides are emailed. Unpaid lessons expire at their start time.

Edge cases handled: wrong amount → failed; payment arriving after the lesson was cancelled or expired → `refund_pending`; a second payment for an already-paid lesson → `refund_pending`.

## The split

`PLATFORM_FEE_PERCENT` (default 25). Fee = round(amount × 25 %) to the santim; the tutor gets the rest (75 %). Stored on each payment, so changing the setting never rewrites history.

## Refunds

| Situation | Result |
|---|---|
| Student cancels ≥ `FULL_REFUND_HOURS` (24 h) before | Full refund |
| Student cancels later | No refund; tutor keeps the fee (`not_refunded`) |
| Tutor cancels/declines after payment, or tutor suspended | Full refund |

**Lesson packages** (5 or 10 lessons at the tutor's discount, `lesson_packages`, payment purpose `package`): lessons booked from a package have no payment of their own (`bookings.package_id`, `payment_status` `paid` once accepted). A lesson cancelled in time — by the student at least 24 h before, or by the tutor — goes back into the package (`payment_status` `returned`); a late cancellation by the student uses it up (`not_refunded`). The payer can ask for a refund of the lessons not booked yet at any time: the package payment becomes `refund_pending` with `refund_cents` = unused lessons × the package price per lesson, and Finance → Refunds shows that part amount. The tutor earns each package lesson's share (the package's tutor amount ÷ lessons) when it is taught or cancelled late, like a single lesson.

**Group lessons** (`group_lessons`, each seat a booking with `group_id`): a seat is paid like a single lesson (purpose `lesson`), at the group's price per seat, which can't be more than the tutor's one-to-one price. The tutor earns 75% of each paid seat when the group is marked done. Cancelling a seat follows the single-lesson rules; if the tutor cancels the group, every paid seat goes to `refund_pending` (full refund).

**Discount codes** (`discount_codes`, Finance → Discount codes, `finance:manage` to add or switch off): a percentage off one payment, once per person, with an optional total number of uses and last day. `payments.amount_cents` is what was paid and `payments.discount_cents` what the code took off. For lessons and packages Lisan pays the discount from its share: `tutor_amount_cents` is still 75% of the full price, and `platform_fee_cents` = paid − tutor share, so lesson codes are limited to 25%. Membership codes can go up to 90%. Refunds return what was paid. A use counts once a payment is made, so a few people paying at the same moment can pass the use limit by a little. The finance summary shows `discounts_given_cents`.

**Gift cards** (`gift_cards`, `app/payments/gifts.py`): an adult buys a gift of 50–10,000 Birr in steps of 50 (`POST /gifts`, a Chapa payment with purpose `gift`, no tutor share or fee: the money is held for lessons). It becomes active when paid and lasts 365 days; the code (`GIFT-` + 10 characters) is shown to the buyer and emailed to the receiver if an email was given. The receiver claims it (`POST /gifts/claim`, adults only; a parent uses it for a child). At checkout (`gift_code` beside `code`) the gift pays as much as it can after any discount: `Payment.gift_cents`/`gift_card_id`, `amount_cents` is only the Chapa part, and the fee and tutor share are still worked out from the full price. When the gift pays everything there is no Chapa payment (`provider` `gift`). The balance is never stored: amount minus the gift parts of payments (paid, refunding or refunded, or still being paid in the last 2 hours) plus `gift_returned_cents`. A refund puts the gift part back at once (a gift-only payment is refunded at once); unused package lessons return their gift share. Finance's "received" includes gift purchases.

**Earnings by month and statements:** `GET /payments/earnings/months` gives the last 12 months in the tutor's time zone (lessons taught or cancelled late, paid, Lisan fee, the tutor's share, upcoming, payouts sent). `GET /payments/earnings/statement?year=` downloads a CSV of every such lesson and payout that year (cells that start with = + - @ are quoted so a spreadsheet never runs them).

**Missed lessons:** when a student says the tutor didn't come (TEACHER_MARKETPLACE.md), the lesson payment is marked `refund_pending` for a full refund, like a cancellation by the tutor.

**Invite rewards** (`referral_codes`, `referrals`): adults get an invite code (`GET /referrals/me`); a friend who signs up with `?ref=` is linked. When the friend's first paid lesson (or package lesson, or a lesson they paid for their child) is marked done, both get a personal `DiscountCode` (`owner_user_id` set, `THANKS-…`, 10%, lessons, one use, 90 days). Personal codes work only for their owner and are not listed on Finance → Discount codes; their uses show on payments. At most 20 rewards a year per inviter.

Refunds are marked `refund_pending`. Finance sends them from the **Chapa dashboard**, then records the reference in **Finance → Refunds to send**; the payer is emailed.

## Tutor earnings and payouts

- `/earnings`: pending (paid, lesson not finished), available (completed lessons and late cancellations), requested, paid out.
- Payout account: bank (name + number) or Telebirr. Saving it needs the password again; the number is encrypted at rest (Fernet, key from `SECRET_KEY`); only the last 4 digits are shown; the tutor is emailed on every change.
- Payout request: at least `MIN_PAYOUT_BIRR` (100), at most the available balance, one open request at a time.
- Finance (`finance:manage`, staff 2-step verification) reveals the full number (audit-logged), sends the money, then records the reference — or rejects with a reason (amount returns to the balance). Nobody can process their own payout.

## Setup (Chapa)

1. Create a Chapa account and get the **test** secret key (`CHASECK_TEST-…`).
2. In the Chapa dashboard set the webhook URL to `https://<api-domain>/api/v1/payments/chapa/webhook` and a **secret hash**.
3. Railway variables on the backend: `CHAPA_SECRET_KEY`, `CHAPA_WEBHOOK_SECRET` (the secret hash), `API_BASE_URL=https://<api-domain>`, `WEB_BASE_URL=https://<web-domain>`.
4. Optional: `PLATFORM_FEE_PERCENT`, `FULL_REFUND_HOURS`, `MIN_PAYOUT_BIRR`.
5. Make a test payment with Chapa's test numbers; switch to the live key only after Chapa approves the business.

Without `CHAPA_SECRET_KEY`, payments are off: the app says "Online payment is not set up yet" and nothing pretends to work.

## Not included yet

Automatic refunds and payouts through Chapa's transfer API (done manually by finance for now), membership / subscription plans (prices not decided), invoices/receipts as PDF, VAT/withholding tax handling, Stripe for payers outside Ethiopia.

## Membership plans

| Plan | Price (Birr / 30 days) | AI tutor uses per day |
|---|---|---|
| Free | 0 | 20 |
| Standard | 100 | 100 |
| Premium | 200 | 300 |
| Platinum | 300 | 1,000 (fair use) |

Prices were set by the owner; the daily limits and plan texts are starting defaults. Administrators with `plans:manage` change them in **Finance → Plans** (audit-logged) — no code change. Changes apply to new purchases only: a subscription stores the limit and the payment stores the amount at purchase.

- "AI uses" = AI tutor messages + practice sets + textbook chapter questions, reset at 00:00 UTC. `AI_MESSAGES_PER_DAY` (default 1000) is a platform-wide safety ceiling on top of every plan. Parents' child limits still apply.
- Ethio School, exam practice, the Siltigna dictionary and the tutor marketplace are available on every plan.
- One-time payment for 30 days via Chapa (no automatic monthly charge). Paying again for the same plan adds 30 days after the current end. Switching to another plan is possible after the current one ends (no pro-rating yet).
- Adults buy for themselves; parents buy for linked children; children cannot pay.
- Membership payments are 100 % platform revenue (no tutor share) and appear in Finance as "Memberships".
