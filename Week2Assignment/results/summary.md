| Metric (mean, min-max over runs) | prompt | grammar |
|---|---|---|
| Valid JSON rate | 100.0% (100.0%-100.0%) | 100.0% (100.0%-100.0%) |
| Schema-valid rate | 52.0% (52.0%-52.0%) | 100.0% (100.0%-100.0%) |
| Invalid rate | 48.0% (48.0%-48.0%) | 0.0% (0.0%-0.0%) |
| Field accuracy (invalid = 0) | 42.1% (41.4%-42.9%) | 72.7% (72.0%-73.7%) |
| Notional cost / run, no cache | $0.0803 (0.0802-0.0804) | $0.0805 (0.0804-0.0805) |
| Notional cost / run, with measured cache hits | $0.0803 (0.0802-0.0804) | $0.0805 (0.0804-0.0805) |
| Seconds / run | 1198 | 1139 |
|   field: domain | 44.7% | 85.3% |
|   field: notice_type | 38.7% | 63.3% |
|   field: expires_on | 42.7% | 70.0% |
|   field: registrar | 28.7% | 46.7% |
|   field: amount_due | 48.0% | 82.7% |
|   field: currency | 48.0% | 74.7% |
|   field: action_required | 44.0% | 86.0% |
|   type: expiry | 22.1% | 63.3% |
|   type: other | 52.4% | 64.0% |
|   type: payment | 14.3% | 71.4% |
|   type: renewal | 40.8% | 76.2% |
|   type: suspension | 69.0% | 85.7% |
|   type: transfer | 74.8% | 89.1% |
