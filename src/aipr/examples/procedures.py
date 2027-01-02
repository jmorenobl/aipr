"""The example procedures: aipr's own, each with its answers and how its run has to end."""

from aipr.examples.example import Example

ORDER = """\
Procedure file_order "Price an order and file it."
  Requires python 3.10

Start "The order." {
  customer: string "Who orders."
  units: list "The units of each line."
  Next_Step price
}

Execute price "Price the order with the rates." {
  Read customer, units
  Run_Script scripts/price.py
  Command "python scripts/price.py --currency EUR assets/rates.json"
  Use assets/rates.json
  Produce total: float "The price.",
          large: true_or_false "Whether it is a large order.",
          label: string "For the box."
  Next_Step by_size
}

Route by_size "Large orders are checked by hand." {
  Read large
  true -> by_hand
  false -> end
}

Task_Agent by_hand "Say what to check of this order of {customer}: {total}" {
  Read customer, total
  Produce note: string "What to check."
  Next_Step end
}

End "The price." { Read total, label, note }
"""

ORDER_SCRIPT = """\
import json
import sys
from pathlib import Path

payload = json.loads(sys.stdin.buffer.read())
state = payload["state"]
rates = json.loads(payload["assets"]["rates"])
same = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
if sys.argv[1:3] != ["--currency", "EUR"] or same != rates:
    sys.exit("the arguments of the Command did not arrive")
total = sum(state["units"]) * rates["unit"]
print("priced", file=sys.stderr)
sys.stdout.reconfigure(encoding="utf-8")
answer = {"total": total, "large": total > 100, "label": f"{state['customer']} → {total}"}
print(json.dumps(answer, ensure_ascii=False))
"""

REPLY = """\
Procedure reply "Answer a message within the rules."

Start "The message." {
  message: string "What the customer says."
  Next_Step answer
}

Task_Agent answer "Answer: {message}" {
  Read message
  Use references/faq.md
  Produce reply: string "The answer."
  Next_Step end
}

End "The answer." { Read reply }
"""

REPLY_CHECK = """\
import json
import sys

reply = json.load(sys.stdin)["output"]["reply"]
if "refund" not in reply:
    print("say what happens with the refund")
    sys.exit(1)
"""

REPLY_CONFIG = """\
[steps.answer]
max_attempts = 3
checks = ["scripts/check.py"]
judge = "example"
criteria = "It promises no date."
"""

APPROVAL = """\
Procedure approve "Ask a person, then go on."

Start "The request." {
  request: string "What is asked."
  Next_Step draft
}

Task_Agent draft "Draft an answer: {request}" {
  Read request
  Produce draft: string "The draft."
  Next_Step approve
}

Task_Agent approve "May this be sent? {draft}" {
  Read draft
  Produce approved: true_or_false "Whether it may be sent.", why: string "The reason."
  Next_Step by_answer
}

Route by_answer "Only what is approved is sent." {
  Read approved
  true -> send
  false -> end
}

Task_Agent send "Write the last version: {draft}" {
  Read draft
  Produce sent: string "What was sent."
  Next_Step end
}

End "What was sent." { Read approved, why, sent }
"""

APPROVAL_CONFIG = """\
[steps.approve]
pause = true
"""

BROKEN = """\
Procedure broken "Run a script that fails."
  Requires python 3.10

Start "A number." {
  number: integer "Any."
  Next_Step check
}

Execute check "Check it." {
  Read number
  Run_Script scripts/check.py
  Produce passed: true_or_false "Whether it passes."
  Next_Step end
}

End "The answer." { Read passed }
"""

BROKEN_SCRIPT = """\
import sys

print('{"passed": true}')
sys.exit("out of order")
"""

NOTES = """\
Procedure notes "Judge each note and improve the summary until it is clear."

Start "The notes." {
  notes: list "The text of each note."
  Next_Step each_note
}

For each_note Over notes As note, At_Most 9, Collect verdict Into verdicts {
  Decide judge "Judge the note." {
    Read note
    Answer_Questions { urgent: true_or_false "Is it urgent?" }
    Produce verdict
    Continue
  }

  Next_Step all_notes
}

Aggregate all_notes "Whether any is urgent." {
  Read verdicts
  Aggregations { any_urgent: Any verdicts.urgent }
  Produce review
  Next_Step improve
}

Loop improve Until clear, At_Most 3 {
  Task_Agent write "Write a clear summary of {notes}" {
    Read notes
    Produce summary: string "The summary.", clear: true_or_false "Whether it is clear."
    Continue
  }

  Next_Step end
}

End "The summary." { Read review, summary, improve.iterations }
"""

NOTES_CONFIG = """\
decision_model = {url = "http://127.0.0.1:9/example", model = "example"}
"""

EXAMPLES = (
    Example(
        name="order",
        shows="a script with arguments and an asset, a Route, and text that is not ASCII",
        files={
            "procedure.aip": ORDER,
            "scripts/price.py": ORDER_SCRIPT,
            "assets/rates.json": '{"unit": 2.5}',
        },
        inputs={"customer": "Añil & Söhne", "units": [10, 40]},
        replies={"by_hand": ({"note": "Count them."},)},
        result={"total": 125.0, "label": "Añil & Söhne → 125.0", "note": "Count them."},
    ),
    Example(
        name="reply",
        shows="an answer that a check rejects, one that the judge rejects and one that passes",
        files={
            "procedure.aip": REPLY,
            "aipr.toml": REPLY_CONFIG,
            "scripts/check.py": REPLY_CHECK,
            "references/faq.md": "Refunds take three days.\n",
        },
        inputs={"message": "Where is my money?"},
        replies={
            "answer": (
                {"reply": "Soon."},
                {"reply": "Your refund comes on Monday."},
                {"reply": "Your refund is on its way."},
            )
        },
        verdicts={
            "answer": (
                {"pass": False, "reason": "It promises a date."},
                {"pass": True, "reason": ""},
            )
        },
        result={"reply": "Your refund is on its way."},
    ),
    Example(
        name="approval",
        shows="a run that pauses for a person and goes on with the answer",
        files={"procedure.aip": APPROVAL, "aipr.toml": APPROVAL_CONFIG},
        inputs={"request": "A discount"},
        replies={
            "draft": ({"draft": "Ten per cent."},),
            "send": ({"sent": "Ten per cent, until Friday."},),
        },
        pause_answers={"approved": True, "why": "Fair."},
        result={
            "approved": {"value": True},
            "why": "Fair.",
            "sent": "Ten per cent, until Friday.",
        },
    ),
    Example(
        name="broken",
        shows="a run that fails because its script does",
        files={"procedure.aip": BROKEN, "scripts/check.py": BROKEN_SCRIPT},
        inputs={"number": 1},
        failure_message="scripts/check.py exited with code 1: out of order",
    ),
    Example(
        name="notes",
        shows="a For with a Decide, an Aggregate and a Loop Until",
        files={"procedure.aip": NOTES, "aipr.toml": NOTES_CONFIG},
        inputs={"notes": ["Later", "Now!"]},
        replies={
            "write": (
                {"summary": "One.", "clear": False},
                {"summary": "Two notes, one urgent.", "clear": True},
            )
        },
        decision_answers=(
            {"urgent": {"type": "noul", "noul": 0.1}},
            {"urgent": {"type": "noul", "noul": 0.9}},
        ),
        result={
            "review": {"any_urgent": {"value": True}},
            "summary": "Two notes, one urgent.",
            "iterations": 2,
        },
    ),
)
