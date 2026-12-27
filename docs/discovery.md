# Discovery: Dellivery NDR Rescue

Sources: pilot pack v1.1 (client brief, kick-off transcript, 2,000 NDR events, 300 labelled conversations). 27 Dec 2026.

## Users
| User | Needs |
|---|---|
| COD customer | A quick, polite fix in English, Hindi, Hinglish or Tamil |
| NDR desk (Fatima, lead; 40 people) | See every conversation, take over, never spam |
| Ops Head (Ritu) | Rescue numbers and AI cost per rescue (under INR 10, or a reason why) |
| TMS engineer (Karan) | 30 requests/minute, safe retries, no double-booked re-attempts |

## Today
About 18% of COD shipments fail on the first attempt. The desk calls from a spreadsheet, reaches about 35%, often after the courier has marked the return. Each RTO costs the brand INR 150-200.

## Proposed solution
1. Read open NDRs from the TMS (paginated polling; the webhook drops events).
2. Open a chat suited to the NDR reason.
3. Collect one outcome: new slot, corrected address, prepaid, or return.
4. Confirm with the customer, then write to the TMS once, using an idempotency key.
5. Hand silent, unclear and escalated cases to the desk.

Rules: re-attempts today to +3 days, no Sundays, morning/afternoon/evening; check pincodes first; one reminder; STOP is permanent; abuse ends politely; no discount, refund or free-delivery promises; no phone numbers or addresses in third-party AI logs.

## Success metrics (4-week pilot)
| Metric | Today | Target |
|---|---|---|
| RTO rate, pilot brands | 31% | below 24% |
| Re-attempt success | not given | above 70% |
| Median time to resolve | not given | under 2 hours |
| Time to first contact | hours | within 30 minutes |
| Duplicate re-attempts | have happened | zero |

## Scope
**In:** web chat in four languages, TMS integration, operations console with takeover, per-brand settings, evaluation harness and evaluation API.
**Out:** real WhatsApp or SMS delivery, voice calls, our own payment page (the TMS sends the link), refunds and discounts, multi-region hosting.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Lost response causes a double booking | Save the write before sending; retry with the same key |
| TMS errors and rate limit | Backoff, honour Retry-After, one shared limiter |
| Customer says something the rules miss | Optional Gemini classifier, then hand to desk; confirm before any write |
| Missed STOP | Rules run before the AI; phrasing list needs ongoing review |
| Personal data leaks | Mask before Gemini and in logs |
| Free hosting loses the SQLite file on restart | Open: needs a persistent database before a real pilot |

## Technical assumptions and data facts
- All 2,000 events are COD (INR 199-1,649), 10 brands, 10 cities, attempts 1 or 2.
- Reasons: not reachable 757, address 462, future delivery 270, refused 266, COD not ready 245.
- Preferred language: Hindi 675, empty 613, English 452, Tamil 260. Hinglish is never listed, so it is detected from the reply.
- Assumption to confirm: endpoint paths and payloads match the live TMS documentation.

## Not yet built
Automatic polling and contact (sync is a button today, so the 30-minute target is not met), a check against live TMS docs, and verification of the deployed app.
