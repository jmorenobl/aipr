Feature: Write runs in the reference runtime's record format
  With --aip-home DIR, aipr run also writes the run as the AIP reference runtime
  records it, in DIR/runs/<run_id>.json, once the run is done or has failed.
  `aip runs` and the AIP console (`AIP_HOME=DIR npx aip-console <folder>`) read
  that file. aipr's own run file and `aipr trace` stay as they are.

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

  @REC-001
  Scenario: Without --aip-home no record is written
    When I run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the exit code is 0
    And the runs folder holds 1 run files
    And the folder "aip" does not exist

  @REC-002
  Scenario: A finished run is recorded under its own run id
    When I run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    Then the exit code is 0
    When I read the AIP record of that run in "aip"
    Then the value at "run_id" is the id of that run
    And the value at "name" is "billing_support_agent"
    And the value at "origin" is "folder"
    And the value at "revision" is null
    And the value at "server" is null
    And the value at "recorded" is false
    And the value at "scripts" is true

  @REC-003
  Scenario: The record names the folder and the working folder by their real paths
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "target" is the real path of "billing-support-agent"
    And the value at "workdir" is the real path of the working folder

  @REC-004
  Scenario: The bundle id is the one the reference compiler gives the same folder
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @REC-005
  Scenario: aipr.toml, files outside the resource folders, __pycache__ and .DS_Store do not change the bundle id
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      max_attempts = 2
      """
    And a file "billing-support-agent/NOTES.md" with:
      """
      Notes.
      """
    And a file "billing-support-agent/scripts/__pycache__/notes.txt" with:
      """
      compiled
      """
    And a file "billing-support-agent/assets/.DS_Store" with:
      """
      x
      """
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @REC-006
  Scenario: A hidden file in a resource folder changes the bundle id
    Given a file "billing-support-agent/assets/.notes" with:
      """
      Internal notes.
      """
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "bundle_id" is "c3f9f25c681779d662f58c0c2169d162e1abfa3c85f81b1f36c922f49025cbd6"

  @REC-007
  Scenario: A file in a folder inside a resource folder enters the bundle id by its path
    Given a file "billing-support-agent/references/more/deep.md" with:
      """
      Deep.
      """
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "bundle_id" is "b8d7995d1448f830b46b60ec9c52044c87a9eb598dc215bf4f721c9976b20452"

  @REC-008
  Scenario: A finished run is recorded as done, with its result and who ran it
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.status" is "done"
    And the value at "run.position" is null
    And the value at "run.error" is null
    And the value at "run.pause" is null
    And the value at "run.state.reply" is "Sorry about that, the duplicate charge is refunded."
    And the value at "run.state.message" is "I was charged twice"
    And the value at "run.result" is:
      """
      {"message": "I was charged twice", "reply": "Sorry about that, the duplicate charge is refunded."}
      """
    And the value at "run.identity" is:
      """
      {"agent": "aipr", "session": null, "user": null}
      """

  @REC-009
  Scenario: A finished run has no loop bookkeeping left and ran its passes one at a time
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.loops" is:
      """
      {}
      """
    And the value at "run.frames" is:
      """
      []
      """
    And the value at "run.passes" is:
      """
      []
      """
    And the value at "run.requires_checked" is false
    And the value at "run.batch" is 1

  @REC-010
  Scenario: Times are UTC with milliseconds, as the reference writes them
    Given the wall clock reads "2026-03-01T10:00:00.250999+00:00", then "2026-03-01T10:00:07.500000+00:00"
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.started" is "2026-03-01T10:00:00.250+00:00"
    And the value at "created" is "2026-03-01T10:00:00.250+00:00"
    And the value at "run.finished" is "2026-03-01T10:00:07.500+00:00"
    And the value at "updated" is "2026-03-01T10:00:07.500+00:00"

  @REC-011
  Scenario: The history lists each step that ran, in order, under the reference's kind names
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history" has 5 items
    And the value at "run.history.0.step" is "start"
    And the value at "run.history.0.kind" is "Start"
    And the value at "run.history.1.step" is "triage"
    And the value at "run.history.1.kind" is "Task_Agent"
    And the value at "run.history.2.step" is "by_tone"
    And the value at "run.history.2.kind" is "Route"
    And the value at "run.history.3.step" is "reply"
    And the value at "run.history.3.kind" is "Task_Agent"
    And the value at "run.history.4.step" is "end"
    And the value at "run.history.4.kind" is "End"
    And the value at "run.history.4.pass" is null
    And the value at "run.history.4.passes" is:
      """
      []
      """

  @REC-012
  Scenario: A script runs under the reference's kind name Execute
    Given the test agent answers step "triage" with:
      """
      {"billing": true, "tone": "angry"}
      """
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "Third overcharge. Fix it or I cancel."}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.history.3.step" is "escalate"
    And the value at "run.history.3.kind" is "Execute"

  @REC-013
  Scenario: A failed run is recorded too, stopped at the step that failed
    Given the test agent answers step "triage" with:
      """
      {"billing": true, "tone": "angry"}
      """
    And the procedure "billing-support-agent" has a script "scripts/escalate.py" that exits with code 1
    When I run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "Third overcharge. Fix it or I cancel."}
      """
    Then the exit code is 2
    When I read the AIP record of that run in "aip"
    Then the value at "run.status" is "failed"
    And the value at "run.position" is "step:escalate"
    And the value at "run.result" is null
    And the value at "run.pause" is null
    And the value at "run.error.error" is "script_failed"
    And the value at "run.error.step" is "escalate"
    And the value at "run.error.script" is "scripts/escalate.py"
    And the value at "run.error.exit_code" is 1
    And the value at "run.error.stderr" is ""
    And the value at "run.error.pass" is null
    And the value at "run.error.passes" is:
      """
      []
      """
    And the value at "run.history" has 3 items
    And the value at "run.history.2.step" is "by_tone"

  @REC-014
  Scenario: aipr's own run file and its trace do not change with --aip-home
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I trace that run
    Then the exit code is 0
    And the runs folder holds 1 run files
    And the output contains these lines, one after another:
      """
      start start ok attempts=1
      triage agent ok attempts=1
      by_tone route ok attempts=1
      reply agent ok attempts=1
      end end ok attempts=1
      """

  @REC-015
  Scenario: Inputs that do not fit Start leave no record, as in the reference
    When I run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"msg": "I was charged twice"}
      """
    Then the exit code is 3
    And the output contains "message"
    And the test agent was never called
    And no AIP record exists in "aip"

  @REC-016
  Scenario: An AIP home that cannot hold a runs folder fails before any step runs
    Given a file "taken" with:
      """
      not a folder
      """
    When I run the procedure "billing-support-agent" with inputs and "--aip-home taken":
      """
      {"message": "I was charged twice"}
      """
    Then the exit code is 3
    And the output contains "cannot create runs folder taken/runs"
    And the test agent was never called

  @REC-029
  Scenario: A run that reached a script records that Requires was checked
    Given the test agent answers step "triage" with:
      """
      {"billing": true, "tone": "angry"}
      """
    And I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "Third overcharge. Fix it or I cancel."}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.requires_checked" is true
