Feature: Export a run to the format of the AIP reference console
  aip_record turns the run file of a finished run into the record "aipr run --aip-home"
  writes. That format has no cancelled run, so a run that is neither done nor failed is
  refused, never exported as a failure it did not have.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a library agent that gives these answers:
      | step   | answer                                         |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": "The duplicate charge is refunded."} |

  @EXP-001
  Scenario: A finished run is exported
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I export the run "case-1" through the library
    Then the AIP record has "run.status" with "done"
    And the AIP record has the bundle id of the loaded procedure
    And the AIP record has "workdir" with "/work"

  @EXP-002
  Scenario: A cancelled run is refused
    Given the run is cancelled while step "triage" runs
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I export the run "case-1" through the library
    Then the library raises UsageError containing "run case-1 is cancelled"

  @EXP-003
  Scenario: A run of another version of the procedure is refused
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I add the line "Answer in English." to "billing-support-agent/assets/reply.md"
    And I export the run "case-1" through the library
    Then the library raises UsageError containing "run case-1 ran another bundle"

  @EXP-004
  Scenario: A run that never finished is refused
    Given the library agent raises RuntimeError "socket closed" at step "reply"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I export the run "case-1" through the library
    Then the library raises UsageError containing "run case-1 is running"
