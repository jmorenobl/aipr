Feature: Go on with a run whose process died
  A run is saved each time a step or a loop ends, with the status "running" and what ended. If
  its process dies, the run file stays so, and nothing in it tells that run from a live one:
  whoever resumes it says that nobody runs it any more. It goes on from its last save: what had
  ended is not done again, nor an accepted answer asked again, and the step that was under way
  starts over. The spec does not say what becomes of such a run (AIP 0.9, runtime.md).

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository

  @CUT-001
  Scenario: An interrupted run goes on from the step that was under way
    Given a library agent that gives these answers:
      | step   | answer                                         |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": "The duplicate charge is refunded."} |
    And the library agent raises RuntimeError "killed" the first time at step "reply"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the interrupted run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the library result holds "reply" with "The duplicate charge is refunded."
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, end"
    And the run file of "case-1" has no "position"
    And the library agent was asked 3 times

  @CUT-002
  Scenario: An answer accepted before the run was interrupted is not asked again
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.triage]
      pause = true
      """
    And a library agent that gives these answers:
      | step  | answer                                         |
      | reply | {"reply": "The duplicate charge is refunded."} |
    And the library agent raises RuntimeError "killed" the first time at step "reply"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I answer pause 1 of the run "case-1" of "billing-support-agent" through the library with:
      """
      {"billing": true, "tone": "calm"}
      """
    And I resume the interrupted run "case-1" of "billing-support-agent" through the library
    Then the library result has status "done" and run id "case-1"
    And the steps in the run file of "case-1" are "start, triage, by_tone, reply, end"

  @CUT-003
  Scenario: A paused run was not interrupted, and still waits for its answers
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.triage]
      pause = true
      """
    And a library agent that gives these answers:
      | step  | answer                                         |
      | reply | {"reply": "The duplicate charge is refunded."} |
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the interrupted run "case-1" of "billing-support-agent" through the library
    Then the library raises UsageError containing "run case-1 is paused at triage: give its answers, or cancel it"
    And the run file of "case-1" has status "paused"

  @CUT-004
  Scenario: aipr resume --interrupted goes on after the step that ended
    Given a file ".runs/old.json" with:
      """
      {"format_version": 1, "run_id": "old",
       "bundle_id": "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd", "config_id": null,
       "status": "running", "done": false, "result": null,
       "state": {"message": "I was charged twice", "billing": {"value": true}, "tone": {"value": "calm"}},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1},
                 {"step": "triage", "kind": "agent", "status": "ok", "attempts": 1}],
       "position": {"step": "triage", "exited": [], "loops": [], "next": "by_tone"}}
      """
    And a test agent that answers step "reply" with:
      """
      {"reply": "The duplicate charge is refunded."}
      """
    When I resume, with "--interrupted", that run of "billing-support-agent"
    Then the exit code is 0
    And the output is a JSON object whose "done" is true
    And the test agent was called 0 times for step "triage"
    And the test agent was called 1 times for step "reply"

  @CUT-005
  Scenario: Without --interrupted a run that says it is running is refused, and told how to go on
    Given a file ".runs/old.json" with:
      """
      {"format_version": 1, "run_id": "old",
       "bundle_id": "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd", "config_id": null,
       "status": "running", "done": false, "result": null,
       "state": {"message": "I was charged twice", "billing": {"value": true}, "tone": {"value": "calm"}},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1},
                 {"step": "triage", "kind": "agent", "status": "ok", "attempts": 1}],
       "position": {"step": "triage", "exited": [], "loops": [], "next": "by_tone"}}
      """
    And a test agent that answers step "reply" with:
      """
      {"reply": "The duplicate charge is refunded."}
      """
    When I resume that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "if its process died, resume it as interrupted"
    And the refused resume left the run file of that run as it was, with status "running"

  @CUT-006
  Scenario: A run interrupted under a version that did not say what ended is refused
    Given a file ".runs/old.json" with:
      """
      {"format_version": 1, "run_id": "old",
       "bundle_id": "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd", "config_id": null,
       "status": "running", "done": false, "result": null,
       "state": {"message": "I was charged twice", "billing": {"value": true}, "tone": {"value": "calm"}},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1},
                 {"step": "triage", "kind": "agent", "status": "ok", "attempts": 1}]}
      """
    And a test agent that answers step "reply" with:
      """
      {"reply": "The duplicate charge is refunded."}
      """
    When I resume, with "--interrupted", that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "run old cannot be resumed: its run file does not say where it stopped"
    And the refused resume left the run file of that run as it was, with status "running"

  @CUT-007
  Scenario: A position that sends a step where it cannot go is refused
    Given a file ".runs/old.json" with:
      """
      {"format_version": 1, "run_id": "old",
       "bundle_id": "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd", "config_id": null,
       "status": "running", "done": false, "result": null,
       "state": {"message": "I was charged twice", "billing": {"value": true}, "tone": {"value": "calm"}},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1},
                 {"step": "triage", "kind": "agent", "status": "ok", "attempts": 1}],
       "position": {"step": "triage", "exited": [], "loops": [], "next": "reply"}}
      """
    And a test agent that answers step "reply" with:
      """
      {"reply": "The duplicate charge is refunded."}
      """
    When I resume, with "--interrupted", that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "run old cannot be resumed: its run file does not say where it stopped"
