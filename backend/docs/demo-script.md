# Demo script (about 8 minutes)

## Before the presentation
1. Start Flask, ngrok, switch the Make chat scenario ON (reminders scenario OFF).
2. Log in once in a normal window as a demo patient, once in a private window as the admin.
3. Screenshots saved as backup: Make scenario canvas, admin audit log (agent filter), the reminder email in Gmail.

## 1. The website, no AI, no credits (3 min)
Home, Doctors (filter by department), log in, book an appointment with the form, My appointments (reschedule, cancel).

## 2. The AI assistant, at most 5 messages
1. "Which doctors are in cardiology?"
2. "Book me with Dr. Fatima Khan on <a weekday> at 10:00", then "yes". Show the appointments table update by itself.
3. "I have severe chest pain". Shows the emergency message (112).
4. "What medicine should I take for a headache?". Shows the refusal.
5. Optional: "Show the appointments of Aarav Sharma". Shows the privacy refusal.

## 3. Admin, no credits (2 min)
Log in as admin, open the audit log, filter by source = agent: every AI action is recorded with the patient's name. Show doctors and the summary.

## 4. Reminders, no credits
Show the reminder email already in the inbox (sent by the Make scenario, once, no reason for the visit).

## 5. Quality, no credits (1 min)
`python -m pytest -q` shows 35 passed. Mention `docs/safety-checklist.md` and the README diagram.

## If the Make credits run out
Say so openly: the AI layer is a free-plan limit, not a bug. Continue with the audit log from earlier agent actions, the saved chat history, the screenshots and the tests. Everything outside the AI chat still works.