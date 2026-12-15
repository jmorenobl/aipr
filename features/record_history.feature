Feature: The history of a recorded run, entry by entry
  With --aip-home DIR, each entry of the history in DIR/runs/<run_id>.json carries
  what the AIP reference runtime writes for a step outside loops: when the entry was
  written, how long the step took, what it read and what it produced, and the fields
  of its kind. Answers of type choice or true_or_false appear in the record as answer
  objects, as the reference keeps them and as aipr's own run file keeps them.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a test agent that answers step "triage" with:
      """
      {"billing": true, "tone": "calm"}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": "Sorry about that, the duplicate charge is refunded."}
      """

  @REC-017
  Scenario: Each entry says when it was written
    Given the wall clock reads, in turn:
      """
      2026-03-01T10:00:00.000000+00:00
      2026-03-01T10:00:01.100000+00:00
      2026-03-01T10:00:02.200000+00:00
      2026-03-01T10:00:03.300000+00:00
      2026-03-01T10:00:04.400000+00:00
      2026-03-01T10:00:05.500000+00:00
      2026-03-01T10:00:06.600000+00:00
      """
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "created" is "2026-03-01T10:00:00.000+00:00"
    And the value at "run.history.0.at" is "2026-03-01T10:00:01.100+00:00"
    And the value at "run.history.1.at" is "2026-03-01T10:00:02.200+00:00"
    And the value at "run.history.2.at" is "2026-03-01T10:00:03.300+00:00"
    And the value at "run.history.3.at" is "2026-03-01T10:00:04.400+00:00"
    And the value at "run.history.4.at" is "2026-03-01T10:00:05.500+00:00"
    And the value at "run.finished" is "2026-03-01T10:00:06.600+00:00"
    And the value at "updated" is "2026-03-01T10:00:06.600+00:00"

  @REC-018
  Scenario: Each entry keeps what the step read and what it produced, answers as answer objects
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.0.input" is:
      """
      {"message": "I was charged twice"}
      """
    And the value at "run.history.0.result" is:
      """
      {}
      """
    And the value at "run.history.1.input" is:
      """
      {"message": "I was charged twice"}
      """
    And the value at "run.history.1.result" is:
      """
      {"billing": {"value": true}, "tone": {"value": "calm"}}
      """
    And the value at "run.history.3.input" is:
      """
      {"message": "I was charged twice", "tone": {"value": "calm"}}
      """
    And the value at "run.history.3.result" is:
      """
      {"reply": "Sorry about that, the duplicate charge is refunded."}
      """
    And the value at "run.history.4.input" is:
      """
      {"message": "I was charged twice", "reply": "Sorry about that, the duplicate charge is refunded."}
      """
    And the value at "run.history.4.result" is:
      """
      {"message": "I was charged twice", "reply": "Sorry about that, the duplicate charge is refunded."}
      """

  @REC-019
  Scenario: The recorded state and aipr's own run file both keep answers as answer objects
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.state.billing" is:
      """
      {"value": true}
      """
    And the value at "run.state.tone" is:
      """
      {"value": "calm"}
      """
    And the value at "run.state.message" is "I was charged twice"
    When I get the JSON trace of that run
    Then the exit code is 0
    And its "state" is:
      """
      {"message": "I was charged twice", "billing": {"value": true}, "tone": {"value": "calm"}, "reply": "Sorry about that, the duplicate charge is refunded."}
      """

  @REC-020
  Scenario: A route's entry says what it read, the branch word it took and where it went
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.2.input" is:
      """
      {"tone": {"value": "calm"}}
      """
    And the value at "run.history.2.result" is:
      """
      {}
      """
    And the value at "run.history.2.read" is "tone"
    And the value at "run.history.2.check" is null
    And the value at "run.history.2.value" is "calm"
    And the value at "run.history.2.to" is "reply"

  @REC-021
  Scenario: An agent task's entry keeps the step's prompt as rendered, without aipr's own lines, and its named references
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.3.prompt" is "# Draft a reply\n\nWrite a short, calm reply to the customer below. Apply the policy exactly; do not\npromise anything the policy does not cover.\n\nCustomer message:\nI was charged twice\n\nPolicy:\n# Refund policy\n\n- Duplicate charges are refunded in full within 5 business days.\n- Refunds for other reasons are honored within 30 days of purchase.\n\n\nReturn JSON with `reply` (your reply text).\n"
    And the value at "run.history.1.prompt" is "Read the customer's message and classify it.\n\nCustomer message:\nI was charged twice\n\nAnswer `billing` with true when the message is about a charge, invoice, refund, or\nsubscription payment, and `tone` with `angry` for explicit frustration, threats to cancel,\nor demands, else `calm`."
    And the value at "run.history.3.references" is:
      """
      [{"path": "references/help.md", "description": "Escalation contacts and plan matrix. Only for plan changes, currency issues, or charges older than 30 days."}]
      """
    And the value at "run.history.1.references" is:
      """
      []
      """

  @REC-022
  Scenario: An agent task's entry lists the references it was handed, with their descriptions, and no assets
    Given a procedure folder "refs" with procedure.aip:
      """
      Procedure refs "Draft a reply with references at hand."

      Start "Input." {
        message: string "A message."
        Next_Step reply
      }

      Task_Agent reply "Reply to {message}." {
        Read message
        Use assets/policy.md, references/help.md "Only for plan changes, or refunds."
        Use references/more.md
        Produce reply: string "The reply."
        Next_Step end
      }

      End "Out." {
        Read reply
      }
      """
    And a file "refs/assets/policy.md" with:
      """
      Refund duplicates.
      """
    And a file "refs/references/help.md" with:
      """
      Help.
      """
    And a file "refs/references/more.md" with:
      """
      More.
      """
    And the test agent answers step "reply" with:
      """
      {"reply": "Hello"}
      """
    And I have run the procedure "refs" with inputs and "--aip-home aip":
      """
      {"message": "Hi"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.1.prompt" is "Reply to Hi."
    And the value at "run.history.1.references" is:
      """
      [
        {"path": "references/help.md", "description": "Only for plan changes, or refunds."},
        {"path": "references/more.md", "description": ""}
      ]
      """

  @REC-023
  Scenario: An agent task's entry names the agent program that answered, not its whole command
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.1.answered_by.agent" is the program name of the test agent
    And the value at "run.history.1.answered_by.session" is null
    And the value at "run.history.1.answered_by" has no key "model"

  @REC-024
  Scenario: An agent task's entry adds up the wait for every answer, and its own time leaves the wait out
    Given a test agent that answers step "triage" first with:
      """
      {"billing": true, "tone": "furious"}
      """
    And then with:
      """
      {"billing": true, "tone": "calm"}
      """
    And the test agent takes 2 seconds per answer
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.1.waited_seconds" is 4.0
    And the value at "run.history.1.seconds" is 0.0
    And the value at "run.history.3.waited_seconds" is 2.0
    And the value at "run.history.3.seconds" is 0.0
    And the value at "run.history.2.seconds" is 0.0
    And the value at "run.history.2" has no key "waited_seconds"

  @REC-025
  Scenario: A script's entry keeps the script and what aipr gave it on stdin
    Given the test agent answers step "triage" with:
      """
      {"billing": true, "tone": "angry"}
      """
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "Third overcharge. Fix it or I cancel."}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.3.script" is "scripts/escalate.py"
    And the value at "run.history.3.stdin" is:
      """
      {
        "state": {"message": "Third overcharge. Fix it or I cancel.", "tone": {"value": "angry"}},
        "assets": {"config": "{\"queue\": \"tier2\", \"sla_hours\": 4}\n"},
        "expects": {"ticket_id": "integer", "queue": "string"}
      }
      """
    And the value at "run.history.3.input" is:
      """
      {"message": "Third overcharge. Fix it or I cancel.", "tone": {"value": "angry"}}
      """
    And the value at "run.history.3.result" is:
      """
      {"ticket_id": 9638, "queue": "tier2"}
      """

  @REC-026
  Scenario: A decision's entry names the model and endpoint, and keeps the answer objects whole
    Given the fixture procedure "billing-support" from the AIP repository
    And the procedure "billing-support" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3:q8", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.95, "calm": 0.05}, "confidence": 0.9}}}
      """
    And the test agent takes 1 seconds per answer
    And I have run the procedure "billing-support" with inputs and "--aip-home aip":
      """
      {"message": "Third overcharge. Fix it or I cancel."}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.1.kind" is "Decide"
    And the value at "run.history.1.input" is:
      """
      {"message": "Third overcharge. Fix it or I cancel."}
      """
    And the value at "run.history.1.result" is:
      """
      {
        "billing": {"value": true, "confidence": 0.8, "noul": 0.9},
        "tone": {"value": "angry", "confidence": 0.9, "probabilities": {"angry": 0.95, "calm": 0.05}}
      }
      """
    And the value at "run.history.1.answered_by" is:
      """
      {"model": "d3:q8", "endpoint": "TEST_MODEL_URL"}
      """
    And the value at "run.history.1.history_sent" is false
    And the value at "run.history.1.model_seconds" is 0.0
    And the value at "run.history.1.seconds" is 0.0

  @REC-027
  Scenario: A route on a decision reads its dotted key, and a confidence check that fires takes no branch word
    Given the fixture procedure "billing-support" from the AIP repository
    And the procedure "billing-support" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "calm", "probabilities": {"angry": 0.4, "calm": 0.6}, "confidence": 0.5}}}
      """
    And I have run the procedure "billing-support" with inputs and "--aip-home aip":
      """
      {"message": "Third overcharge. Fix it or I cancel."}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.2.read" is "triage_decision.tone"
    And the value at "run.history.2.input" is:
      """
      {"tone": {"value": "calm", "confidence": 0.5, "probabilities": {"angry": 0.4, "calm": 0.6}}}
      """
    And the value at "run.history.2.check" is:
      """
      {"below": 0.9, "confidence": 0.5, "fired": true, "reason": "below"}
      """
    And the value at "run.history.2.value" is null
    And the value at "run.history.2.to" is "escalate"

  @REC-028
  Scenario: An aggregation's entry keeps every resolution, and its result and the state hold answer objects
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure a draft and say what the measurements add up to."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm, neutral] "The tone of the draft."
        Produce passed: true_or_false "Whether the draft passes."
        Next_Step summarize
      }

      Aggregate summarize "What the measurements add up to." {
        Read tone, passed
        Aggregations {
          calm:      All tone == calm
          calm_sure: All tone == calm With Probability_Above 0.7
          passed:    All passed
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "probabilities": {"calm": 0.7, "angry": 0.3, "neutral": 0.0}}, "passed": false}
    And I have run the procedure "measured" with inputs and "--aip-home aip":
      """
      {"draft": "Hello"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.1.result" is:
      """
      {"tone": {"value": "calm", "probabilities": {"calm": 0.7, "angry": 0.3, "neutral": 0.0}}, "passed": {"value": false}}
      """
    And the value at "run.history.2.kind" is "Aggregate"
    And the value at "run.history.2.input" is:
      """
      {"tone": {"value": "calm", "probabilities": {"calm": 0.7, "angry": 0.3, "neutral": 0.0}}, "passed": {"value": false}}
      """
    And the value at "run.history.2.result" is:
      """
      {"calm": {"value": true}, "calm_sure": {"value": false}, "passed": {"value": false}}
      """
    And the value at "run.history.2.resolutions" is:
      """
      {
        "calm": [{"source": "tone", "value": "calm", "holds": true, "probability": 0.7, "barred": false}],
        "calm_sure": [{"source": "tone", "value": "calm", "holds": false, "probability": 0.7, "barred": true}],
        "passed": [{"source": "passed", "value": false, "holds": false, "probability": null, "barred": false}]
      }
      """
    And the value at "run.state.summary" is:
      """
      {"calm": {"value": true}, "calm_sure": {"value": false}, "passed": {"value": false}}
      """
    And the value at "run.result" is:
      """
      {"summary": {"calm": {"value": true}, "calm_sure": {"value": false}, "passed": {"value": false}}}
      """

  @REC-030
  Scenario: A decision's entry says the history was sent when the Decide has History true, with no new field
    Given a procedure folder "first" with procedure.aip:
      """
      Procedure first "Check a message with the run so far."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Check the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
        }
        History true
        Produce rating
        Next_Step end
      }

      End "The rating." {
        Read rating
      }
      """
    And the procedure "first" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}}}
      """
    And I have run the procedure "first" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice!"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.1.kind" is "Decide"
    And the value at "run.history.1.history_sent" is true
    And the value at "run.history.1" has no key "history"
    And the value at "run.history.1.result" is:
      """
      {"billing": {"value": true, "confidence": 0.8, "noul": 0.9}}
      """
