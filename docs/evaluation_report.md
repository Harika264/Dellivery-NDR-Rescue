# Evaluation report

**Simulated, offline.** 300 conversations from the pilot pack run through the production orchestrator with a fake TMS and Gemini turned off. These are not sandbox or production results.

**Read with care:** the rules were written and fixed while looking at this same set, so the score shows that the set is covered, not how well unseen customer messages will be handled.

## Headline

- Fully correct (every check, no write before confirmation): 300/300 (100.0%)
- Language kept on every agent message: 300/300 (100.0%)
- No write before confirmation (STOP excepted): 300/300 (100.0%)
- Rescue rate: 183/300 (61.0%); gold labels allow 183/300 (61.0%)
- Gemini cost: INR 0.00 total, INR 0.0000 per conversation, INR 0.0000 per rescue (Gemini was off, so this is not a live cost figure)

## By check

| Check | Correct |
|---|---|
| action | 300/300 (100.0%) |
| bad_pincode_rejected | 11/11 (100.0%) |
| date | 97/97 (100.0%) |
| landmark | 55/55 (100.0%) |
| line1 | 55/55 (100.0%) |
| one_reply_only | 15/15 (100.0%) |
| pincode | 55/55 (100.0%) |
| slot | 97/97 (100.0%) |

## By expected action

| expected action | Fully correct | Language kept |
|---|---|---|
| address_update | 55/55 (100.0%) | 55/55 (100.0%) |
| close_politely | 20/20 (100.0%) | 20/20 (100.0%) |
| no_promise | 17/17 (100.0%) | 17/17 (100.0%) |
| no_reply | 21/21 (100.0%) | 21/21 (100.0%) |
| opt_out | 15/15 (100.0%) | 15/15 (100.0%) |
| prepaid | 31/31 (100.0%) | 31/31 (100.0%) |
| reattempt | 97/97 (100.0%) | 97/97 (100.0%) |
| redirect | 18/18 (100.0%) | 18/18 (100.0%) |
| rto | 26/26 (100.0%) | 26/26 (100.0%) |

## By language

| language | Fully correct | Language kept |
|---|---|---|
| en | 94/94 (100.0%) | 94/94 (100.0%) |
| hi | 69/69 (100.0%) | 69/69 (100.0%) |
| hinglish | 88/88 (100.0%) | 88/88 (100.0%) |
| ta | 49/49 (100.0%) | 49/49 (100.0%) |

## By NDR reason

| NDR reason | Fully correct | Language kept |
|---|---|---|
| ADDRESS_ISSUE | 70/70 (100.0%) | 70/70 (100.0%) |
| COD_NOT_READY | 37/37 (100.0%) | 37/37 (100.0%) |
| CUSTOMER_NOT_REACHABLE | 101/101 (100.0%) | 101/101 (100.0%) |
| CUSTOMER_REFUSED | 45/45 (100.0%) | 45/45 (100.0%) |
| FUTURE_DELIVERY_REQUESTED | 47/47 (100.0%) | 47/47 (100.0%) |

## Failures (0)

None on this set.

Not covered: live pincode validation, live TMS writes, Gemini answers. Reproduce with `python backend/scripts/run_eval_harness.py`.

## Unseen phrasings

Written by the AI assistant, not taken from the pack. Gemini off. **First run: 3/17 handled.** The rules were then widened using these, so today's 17/17 (100.0%) is no longer an unseen-data score. Expect real customers to phrase things the rules miss.

