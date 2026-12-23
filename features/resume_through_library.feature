Feature: Resume a run through the library
  resume takes the run file the caller kept, as aip_record does, and does not change it. It
  runs with the ports and the options of the call, saves the run under its id and tells the
  observer only what happens from then on, up to the end of the run. A cancelled run can be
  resumed too, so a resume that is cancelled loses nothing. What run refuses before it starts,
  resume refuses too: no port is called and nothing is saved.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a library agent that gives these answers:
      | step   | answer                                         |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": 7}                                   |
      | reply  | {"reply": "The duplicate charge is refunded."} |

  @RSM-060
  Scenario: A resumed run ends, and the observer is told only what the resume did
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the library result has no failure
    And the library result holds "reply" with "The duplicate charge is refunded."
    And the run file of "case-1" has status "done"
    And the run file of "case-1" has no "failure"
    And the run file of "case-1" has no "position"
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, reply, end"
    And the observer got these events, in order:
      | event            | step  | detail |
      | step_started     | reply | agent  |
      | attempt_accepted | reply | 1      |
      | step_finished    | reply | ok     |
      | step_started     | end   | end    |
      | step_finished    | end   | ok     |
      | run_finished     |       | done   |

  @RSM-061
  Scenario: The run file given to resume is not changed
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the run file given to resume is as it was, with status "failed" and 4 trace entries

  @RSM-062
  Scenario: A cancelled run is resumed at the step it did not start
    Given the run is cancelled while step "triage" runs
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, end"
    And the run file of "case-1" was resumed from:
      """
      [{"entries": 2, "status": "cancelled", "config_id": null}]
      """

  @RSM-063
  Scenario: A step cancelled between two attempts runs again when the run is resumed
    Given a library agent that gives these answers:
      | step   | answer                                         |
      | triage | {"billing": true, "tone": "furious"}           |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": "The duplicate charge is refunded."} |
    And the run is cancelled while step "triage" runs
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the steps in the run file of "case-1" are "start, triage, triage, by_tone, reply, end"

  @RSM-064
  Scenario: A run cancelled before its first step is resumed from its start
    Given the run is cancelled from the start
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, end"
    And the run file of "case-1" was resumed from:
      """
      [{"entries": 0, "status": "cancelled", "config_id": null}]
      """

  @RSM-065
  Scenario: A resume cancelled before its first step can be resumed again
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library, cancelled from the start
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, reply, end"
    And the run file of "case-1" was resumed from:
      """
      [
        {"entries": 4, "status": "failed", "config_id": null,
         "failure": {"code": "invalid_output", "step": "reply", "message": "rejected after 1 attempts: reply: 7 is not of type string"}},
        {"entries": 4, "status": "cancelled", "config_id": null}
      ]
      """

  @RSM-066
  Scenario: A run cancelled inside a For goes on in the pass it had not started
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Answer each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent answer "Answer {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    And a library agent that gives these answers:
      | step   | answer                   |
      | answer | {"reply": "reply one"}   |
      | answer | {"reply": "reply two"}   |
      | answer | {"reply": "reply three"} |
    And the run is cancelled while step "answer" runs
    When I run "batch" through the library as run "case-1" with inputs:
      """
      {"tickets": ["T1", "T2", "T3"]}
      """
    And I resume the run "case-1" of "batch" through the library
    Then the library result has status "done" and run id "case-1"
    And the library result holds "replies":
      """
      ["reply one", "reply two", "reply three"]
      """
    And the requests of step "answer" had these passes, in order:
      | passes |
      | each 1 |
      | each 2 |
      | each 3 |

  @RSM-067
  Scenario: Options that name another run are refused
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library as run "case-2"
    Then the library raises UsageError containing "the run file is of run case-1, not case-2"
    And the run file of "case-1" has status "failed"
    And the library agent was asked 2 times

  @RSM-068
  Scenario: A run that an exception stopped is still running for its run file, and is refused
    Given the library agent raises RuntimeError "socket closed" at step "reply"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library raises UsageError containing "run case-1 is running: only a failed or cancelled run can be resumed"
    And the run file of "case-1" has status "running"

  @RSM-069
  Scenario: A resume without the judge a step needs is refused, as a run is
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    And a library judge that rejects the first answer with "too curt" and accepts the next
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library, without judges
    Then the library raises UsageError containing "step reply has a judge and the run has no judge_for"
    And the run file of "case-1" has status "failed"

  @RSM-070
  Scenario: The AIP record of a resumed run has each step that ended once
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    And I export the run "case-1" through the library
    Then the AIP record has "run.status" with "done"
    And the history of the AIP record has the steps "start, triage, by_tone, reply, end"

  @RSM-071
  Scenario: A resume saves nothing before its first step ends
    Given a library agent that gives these answers:
      | step   | answer                            |
      | triage | {"billing": true, "tone": "calm"} |
      | reply  | {"reply": 7}                      |
    When I run "billing-support-agent" through the library, with at most 1 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "billing-support-agent" through the library
    Then the library result has status "failed" and run id "case-1"
    And at the "step_started" event the run file already had status "failed"
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, reply"
