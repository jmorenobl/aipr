Feature: Every run says which version of the procedure it ran
  aipr's own run file names the bundle the run started with: "bundle_id", the
  sha256 the AIP reference compiler gives the folder (procedure.aip, then every
  file under assets/, references/ and scripts/ by sorted path). It is read once,
  before the first step, and written with every save of the run, so a run that
  fails has it too, and so has each run of aipr bench.

  aipr.toml is aipr's own configuration, not the procedure, and does not enter
  the bundle id. The run file names it apart: "config_id", the sha256 of the
  bytes of aipr.toml, or null when the folder has none.

  aipr trace shows both: in --json as the run file has them, and in text as the
  first lines, "bundle <id>" and, when there is one, "config <id>". A run file
  written before runs named their bundle is traced as before.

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

  @VER-001
  Scenario: The run file names the bundle it ran, with the id the reference compiler gives the folder
    Given I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the output is a JSON object whose "status" is "done"
    And its "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @VER-002
  Scenario: A changed file in a resource folder changes the bundle id of the run
    Given a file "billing-support-agent/assets/.notes" with:
      """
      Internal notes.
      """
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "bundle_id" is "c3f9f25c681779d662f58c0c2169d162e1abfa3c85f81b1f36c922f49025cbd6"

  @VER-003
  Scenario: aipr.toml, files outside the resource folders, __pycache__ and .DS_Store do not change the bundle id of the run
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
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @VER-004
  Scenario: A run that fails at its first agent step names the bundle it ran
    Given a test agent that always answers step "triage" with:
      """
      {"billing": "maybe", "tone": "calm"}
      """
    And I have run the procedure "billing-support-agent" with inputs and "--max-attempts 1":
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "failed"
    And its "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @VER-005
  Scenario: With --aip-home the run file and the record name the same bundle
    Given I have run the procedure "billing-support-agent" with inputs and "--aip-home aip":
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"
    When I read the AIP record of that run in "aip"
    Then the value at "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @VER-006
  Scenario: The run file of a bench run names the bundle too
    Given a test agent that always answers the skill prompt with:
      """
      {"message": "I was charged twice", "reply": "Sorry about that, the duplicate charge is refunded."}
      """
    When I bench the procedure "billing-support-agent" with inputs and "--repeat 1":
      """
      {"message": "I was charged twice"}
      """
    Then the exit code is 0
    And the runs folder holds 1 run files
    When I get the JSON trace of that run
    Then the output is a JSON object whose "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @VER-007
  Scenario: The run file names the aipr.toml it ran with, apart from the bundle
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      max_attempts = 2
      """
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "config_id" is "c16dc8ab261fedac3b3d0da42fc039ed44082ad7843c1675b72cdbfa3af27169"
    And its "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"

  @VER-008
  Scenario: Without aipr.toml the config id is null
    Given I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the value at "config_id" is null

  @VER-009
  Scenario: The trace starts with the bundle the run ran
    Given I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I trace that run
    Then the exit code is 0
    And the output starts with "bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"
    And the output contains these lines, one after another:
      """
      bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd
      start start ok attempts=1
      """

  @VER-010
  Scenario: With an aipr.toml the trace names it on its second line
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      max_attempts = 2
      """
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I trace that run
    Then the exit code is 0
    And the output starts with "bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"
    And the output contains these lines, one after another:
      """
      bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd
      config c16dc8ab261fedac3b3d0da42fc039ed44082ad7843c1675b72cdbfa3af27169
      start start ok attempts=1
      """

  @VER-011
  Scenario: The trace of one step starts with the bundle too
    Given I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I trace step "triage" of that run
    Then the exit code is 0
    And the output starts with "bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"
    And the output contains these lines, one after another:
      """
      bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd
      triage agent ok attempts=1
      """

  @VER-012
  Scenario: A run file written before runs named their bundle is still traced, with no bundle line
    Given a file ".runs/old.json" with:
      """
      {"run_id": "old", "status": "done", "done": true, "result": {}, "state": {},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1}]}
      """
    When I run "aipr trace old --runs-dir .runs"
    Then the exit code is 0
    And the output starts with "start start ok attempts=1"
    And the output does not contain "bundle"
    And the output does not contain "config"

  @VER-013
  Scenario: The JSON trace of a run file written before runs named their bundle has no ids
    Given a file ".runs/old.json" with:
      """
      {"run_id": "old", "status": "done", "done": true, "result": {}, "state": {},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1}]}
      """
    When I run "aipr trace old --runs-dir .runs --json"
    Then the exit code is 0
    And the output is a JSON object whose "status" is "done"
    And the output is a JSON object without the key "bundle_id"
    And the output is a JSON object without the key "config_id"

  @VER-014
  Scenario: An aipr.toml that is a directory is refused by validate
    Given a directory "billing-support-agent/aipr.toml"
    When I run "aipr validate billing-support-agent"
    Then the exit code is 1
    And the output contains the line "aipr.toml: error missing_file: aipr.toml is not a file"

  @VER-015
  Scenario: An aipr.toml that is a directory stops the run before any step
    Given a directory "billing-support-agent/aipr.toml"
    When I run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the exit code is 1
    And the output contains the line "aipr.toml: error missing_file: aipr.toml is not a file"
    And the test agent was never called
    And the runs folder holds 0 run files

  @VER-016
  Scenario: An aipr.toml that is a link to nothing is refused too
    Given a link "billing-support-agent/aipr.toml" to "billing-support-agent/moved.toml", which does not exist
    When I run "aipr validate billing-support-agent"
    Then the exit code is 1
    And the output contains the line "aipr.toml: error missing_file: aipr.toml is not a file"

  @VER-017
  Scenario: Files in resource folders that are links enter the bundle id of the run
    Given the folder "billing-support-agent/assets" is moved to "shared/assets" and linked from its old place
    And the folder "billing-support-agent/references" is moved to "shared/references" and linked from its old place
    And the folder "billing-support-agent/scripts" is moved to "shared/scripts" and linked from its old place
    And a file "shared/assets/.notes" with:
      """
      Internal notes.
      """
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "bundle_id" is "c3f9f25c681779d662f58c0c2169d162e1abfa3c85f81b1f36c922f49025cbd6"

  @VER-018
  Scenario: A folder linked inside a resource folder does not change the bundle id of the run
    Given a file "shared/notes.md" with:
      """
      Internal notes.
      """
    And a link "billing-support-agent/assets/shared" to the folder "shared"
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "bundle_id" is "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd"
