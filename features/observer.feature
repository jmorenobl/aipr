Feature: Follow a run while it runs
  An observer gets an event when a step starts, one for each attempt a gate accepts or
  rejects, one when the step ends and one when the run ends. "step_finished" is sent
  after the run file is saved. A rejected attempt names its gate, in the event and in
  the run file: "type" (the answer is no JSON object or has the wrong shape), "check" or
  "judge". An agent or judge that did not run rejected nothing: its attempt has no gate
  and no event of its own.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a library agent that gives these answers:
      | step   | answer                                         |
      | triage | {"billing": true, "tone": "furious"}           |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": "The duplicate charge is refunded."} |

  @OBS-001
  Scenario: The events tell the run in order
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the observer got these events, in order:
      | event            | step    | detail  |
      | step_started     | start   | start   |
      | step_finished    | start   | ok      |
      | step_started     | triage  | agent   |
      | attempt_rejected | triage  | 1, type |
      | attempt_accepted | triage  | 2       |
      | step_finished    | triage  | ok      |
      | step_started     | by_tone | route   |
      | step_finished    | by_tone | ok      |
      | step_started     | reply   | agent   |
      | attempt_accepted | reply   | 1       |
      | step_finished    | reply   | ok      |
      | step_started     | end     | end     |
      | step_finished    | end     | ok      |
      | run_finished     |         | done    |

  @OBS-002
  Scenario: When a step is told as finished, the run file already has it
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then at each "step_finished" event the run file already held that step
    And at the "run_finished" event the run file already had status "done"

  @OBS-003
  Scenario: An answer that is not JSON is rejected by the type gate
    Given a library agent that gives these answers:
      | step   | answer                                         |
      | triage | Sorry, I cannot                                |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": "The duplicate charge is refunded."} |
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then attempt 1 of step "triage" in the run file of "case-1" has "gate" with "type"
    And attempt 2 of step "triage" in the run file of "case-1" has no "gate"

  @OBS-004
  Scenario: A check that rejects is named
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      checks = ["scripts/polite.py"]
      """
    And a file "billing-support-agent/scripts/polite.py" with:
      """
      print("too curt")
      """
    And the library script "scripts/polite.py" rejects the first answer with "too curt" and accepts the next
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then attempt 1 of step "reply" in the run file of "case-1" has "gate" with "check"

  @OBS-005
  Scenario: A judge that rejects is named
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    And a library judge that rejects the first answer with "too curt" and accepts the next
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then attempt 1 of step "reply" in the run file of "case-1" has "gate" with "judge"

  @OBS-006
  Scenario: An agent that does not run fails the step without an attempt event
    Given the library agent is unavailable at step "triage"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the observer got these events, in order:
      | event         | step   | detail |
      | step_started  | start  | start  |
      | step_finished | start  | ok     |
      | step_started  | triage | agent  |
      | step_finished | triage | failed |
      | run_finished  |        | failed |
    And attempt 1 of step "triage" in the run file of "case-1" has no "gate"

  @OBS-007
  Scenario: The events of a step in a loop say the pass
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Improve a text twice."

      Start "Input." {
        text: string "A text."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent improve "Improve this text: {text}" {
          Read text
          Produce better: string "The better text."
          Continue
        }

        Next_Step end
      }

      End "The output." {
        Read text
      }
      """
    And a library agent that gives these answers:
      | step    | answer                    |
      | improve | {"better": "Hello there"} |
    When I run "polish" through the library as run "case-1" with inputs:
      """
      {"text": "Hello"}
      """
    Then the "step_started" events of step "improve" had these passes, in order:
      | passes   |
      | rounds 1 |
      | rounds 2 |
    And the observer got no event of step "rounds"

  @OBS-008
  Scenario: An observer that raises stops the run
    Given the library observer raises RuntimeError "queue full" at "step_started" of step "reply"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises RuntimeError containing "queue full"
    And the run file of "case-1" has status "running"

  @OBS-009
  Scenario: The trace of a run does not change with the gate the run file names
    Given a test agent that answers step "triage" first with:
      """
      {"billing": true, "tone": "furious"}
      """
    And then with:
      """
      {"billing": true, "tone": "calm"}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": "The duplicate charge is refunded."}
      """
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then attempt 1 of step "triage" in the run file of that run has "gate" with "type"
    And the trace entry of step "triage" has "log":
      """
      [{"answer": {"billing": true, "tone": "furious"}, "rejection": "tone: 'furious' is not one of the labels ['angry', 'calm']"}, {"answer": {"billing": true, "tone": "calm"}, "rejection": null}]
      """
