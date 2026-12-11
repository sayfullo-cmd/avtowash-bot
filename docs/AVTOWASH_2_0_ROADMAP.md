# AvtoWash 2.0 — roadmap

## Product goals
- Give every order a unique, customer-visible tracking number.
- Make service status and payment status separate, auditable records.
- Show the agreed price before confirmation and require customer approval for extras.
- Keep a timestamped history of status changes and admin actions.
- Collect a 1–5 customer rating and optional feedback.
- Produce daily, monthly, and service-level reports in Google Sheets.

## Reliability goals
- Keep an order-sync outbox in the database; retry failed Google Sheets writes.
- Do not lose pending Telegram updates intentionally during a restart.
- Persist incomplete order conversations so a restart does not erase a customer's progress.
- Prevent two customers from taking the last slot at the same time.
- Add a real readiness endpoint and useful error logging.
- Use a persistent database in production; local SQLite is for development only.

## Privacy and security
- Never commit bot tokens, webhook secrets, customer databases, or backups.
- Keep customer phone numbers and exact locations restricted to authorized staff.
- Validate every admin callback against the configured admin IDs.
- Use environment variables for secrets and rotate any secret that may have been exposed.
- Keep a clear privacy notice and explain how customer data is used.

## Delivery order
1. Repository hygiene and secret/data safety.
2. Database schema migrations, status history, payment records, and atomic booking.
3. Durable Google Sheets sync queue and reporting tabs.
4. Customer tracking, transparent pricing, and feedback.
5. Admin dashboard, monitoring, backups, and deployment configuration.
6. Automated tests and deployment verification.

## Free-hosting reality
Free hosting can be useful for demos and early testing, but it cannot guarantee uninterrupted 24/7 availability or durable local files. The production design must store important data in a persistent external database and must tolerate the bot process sleeping or restarting.
