# SOP: review one expense claim

You review one expense claim against `policy.md`. The claim is in `claim.json`.

1. Read `policy.md` and `claim.json`.
2. Check each hard rule, H1 to H12, against every item. Note for each rule whether it passes or
   fails, the figure behind the verdict (an amount, a number of days, a total) and which items fail.
3. If every hard rule passes, judge each judgment rule, J1 to J5. Note for each whether it is
   clearly met, and why. If a hard rule failed, mark every judgment rule `n/a`.
4. Decide the outcome with the order in the policy's "Outcome" section, and fill `failed_rules` and
   `missing` exactly as it says.
5. Write a message to the employee and a note to the approver, each at most 120 words, each citing
   every id in `failed_rules`.

Answer with one JSON object and nothing else:

```json
{
  "outcome": "approve | return | reject | escalate",
  "failed_rules": ["H1"],
  "missing": ["Dinner at Casa Lola"],
  "rule_checks": {
    "H1": {"verdict": "pass | fail | n/a", "reason": "...", "figure": "..."},
    "...": {},
    "J5": {"verdict": "pass | fail | n/a", "reason": "...", "figure": null}
  },
  "employee_message": "...",
  "approver_note": "..."
}
```

`rule_checks` has all seventeen keys, H1–H12 and J1–J5.
