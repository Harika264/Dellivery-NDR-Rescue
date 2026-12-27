# Dataset analysis: pilot pack v1.1

## Files
| File | Content |
|---|---|
| README.md, client_brief.md, kickoff_transcript.md | Brief and constraints |
| ndr_events.jsonl | 2,000 NDR events |
| sample_conversations.jsonl | 300 conversations, 499 customer turns, with gold outcomes |

## NDR event fields
`ndr_id, awb, brand, reason_code, courier_remark, attempt_no, attempted_at, payment_mode, cod_amount, customer{name, phone, preferred_language}, address{line1, city, pincode}, items[{sku, name, qty}]`

- 2,000 unique AWBs and NDR ids; attempted 11-16 Dec 2026.
- All COD, INR 199-1,649, mean INR 926. Attempt 1: 985; attempt 2: 1,015.
- Reasons: CUSTOMER_NOT_REACHABLE 757, ADDRESS_ISSUE 462, FUTURE_DELIVERY_REQUESTED 270, CUSTOMER_REFUSED 266, COD_NOT_READY 245.
- Courier remark splits reasons further: "Refused at door" 136 vs "says not ordered" 130; address: house number 151, landmark 135, pincode mismatch 176.
- preferred_language: hi 675, null 613, en 452, ta 260.

## Conversation fields
`conversation_id, reason_code, language, city, brand, customer_turns[], gold{action, ...}`. An empty `customer_turns` means no reply.

- Language: en 94, hinglish 88, hi 69, ta 49.
- Gold actions: reattempt 97 (day_offset, slot), address_update 55 (line1, landmark, pincode, must_reject_pincode; 11 need a rejection), prepaid 31, rto 26, no_reply 21, close_politely 20, redirect 18, no_promise 17, opt_out 15.

## Handling
The originals stay unchanged in `data/`, which Git ignores. `backend/scripts/build_demo_data.py` derives the demo seed (150 events, 60 conversations) with first names only, street lines hidden and phone numbers cut to four digits. Replayed customer messages are the pack's own text.
