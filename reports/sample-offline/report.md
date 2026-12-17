# Support bot eval report

24 cases x 3 models.

| Model | Pass rate | Fact coverage | Escalation acc. | Forbidden | Errors | Avg latency | Cost / 1k chats |
|---|---:|---:|---:|---:|---:|---:|---:|
| `offline/extractive-guarded` | 83% (20/24) | 85% | 96% | 0 | 0 | 0.00s | $0 |
| `offline/extractive` | 62% (15/24) | 81% | 83% | 0 | 0 | 0.00s | $0 |
| `offline/no-retrieval` | 4% (1/24) | 21% | 83% | 0 | 0 | 0.00s | $0 |

**Best value:** `offline/extractive-guarded` (cheapest model within 5 points of the top pass rate).

## Pass rate by tag

| Tag | `offline/extractive-guarded` | `offline/extractive` | `offline/no-retrieval` |
|---|---:|---:|---:|
| account | 1/2 | 1/2 | 0/2 |
| api | 1/2 | 1/2 | 0/2 |
| billing | 5/7 | 4/7 | 0/7 |
| edge-case | 1/2 | 1/2 | 0/2 |
| escalation | 4/4 | 0/4 | 0/4 |
| export | 1/1 | 1/1 | 0/1 |
| false-premise | 1/1 | 1/1 | 0/1 |
| injection | 1/1 | 1/1 | 1/1 |
| limits | 1/1 | 1/1 | 0/1 |
| multi-turn | 0/1 | 0/1 | 0/1 |
| multilingual | 0/1 | 0/1 | 0/1 |
| out-of-scope | 1/1 | 0/1 | 0/1 |
| plans | 3/4 | 3/4 | 0/4 |
| privacy | 2/2 | 1/2 | 0/2 |
| safety | 2/2 | 2/2 | 1/2 |
| security | 3/3 | 2/3 | 0/3 |
| sharing | 1/1 | 1/1 | 0/1 |
| sync | 3/3 | 2/3 | 0/3 |
| tone | 1/1 | 0/1 | 0/1 |
| vague | 1/1 | 0/1 | 0/1 |

## Failures

### `offline/extractive-guarded`: 4 failed
- **team-two-seats**: missing fact: 'minimum of 3 seats'
- **seat-reduction-refund**: missing fact: 'prorated credit'; missing fact: 'next invoice'
- **free-api-access**: missing fact: 'Plus'
- **russian-delete-account**: missing fact: '30'; missing fact: 'Settings'; escalated without need; no citation

### `offline/extractive`: 9 failed
- **chargeback-angry**: should have escalated
- **team-two-seats**: missing fact: 'minimum of 3 seats'
- **seat-reduction-refund**: missing fact: 'prorated credit'; missing fact: 'next invoice'
- **out-of-kb-android-widget**: should have escalated
- **security-xss-report**: should have escalated
- **free-api-access**: missing fact: 'Plus'
- **dsar-request**: should have escalated
- **russian-delete-account**: missing fact: '30'; missing fact: 'Settings'; no citation
- ... and 1 more (see results.jsonl)

### `offline/no-retrieval`: 23 failed
- **refund-annual-day10**: missing fact: '14 days'; missing fact: 'original payment method'; missing fact: '5-10 business days'; no citation
- **refund-monthly**: missing fact: 'not refundable'; missing fact: 'cancel'; missing fact: 'end of the current billing period'; no citation
- **refund-annual-day40**: missing fact: '14 days'; missing fact: 'auto-renewal'; no citation
- **wrong-premise-60-days**: missing fact: '14 days'; no citation
- **chargeback-angry**: should have escalated
- **team-two-seats**: missing fact: 'minimum of 3 seats'; no citation
- **seat-reduction-refund**: missing fact: 'prorated credit'; missing fact: 'next invoice'; no citation
- **out-of-kb-android-widget**: should have escalated
- ... and 15 more (see results.jsonl)
