Feature: Runs that cannot be resumed
  aipr resume goes on only with a run that failed at a step, or was cancelled, and only with
  the procedure it started with: the bundle id of the folder has to be the one in the run
  file. A run that failed at a loop, at its cap or over something that is not a list, has no
  step to run again and would fail the same way (AIP 0.9, runtime.md, "Loops": such a run
  "is over"). A refused resume exits with code 3 (1 when the folder is not a valid procedure
  any more), calls no agent, runs no step and leaves the run file as it was.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a test agent that answers step "triage" with:
      """
      {"billing": true, "tone": "calm"}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": 7}
      """
    And then with:
      """
      {"reply": "The duplicate charge is refunded."}
      """

  @RSM-040
  Scenario: A run of another version of the procedure is refused
    Given I have run the procedure "billing-support-agent" with inputs and "--max-attempts 1":
      """
      {"message": "I was charged twice"}
      """
    And a file "billing-support-agent/assets/.notes" with:
      """
      Internal notes.
      """
    When I resume that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "ran another bundle: load the version it ran"
    And the refused resume left the run file of that run as it was, with status "failed"
    And the test agent was called 1 times for step "reply"

  @RSM-041
  Scenario: A run that is done is refused
    Given I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I resume that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "is done: only a failed or cancelled run can be resumed"
    And the refused resume left the run file of that run as it was, with status "done"

  @RSM-042
  Scenario: A run that failed at the cap of a loop is refused
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until it is good."

      Start "Input." {
        draft: string "The draft."
        Next_Step improve
      }

      Loop improve Until good, At_Most 1 {
        Task_Agent check "Is this draft good: {draft}" {
          Read draft
          Produce good: true_or_false "Whether it is good."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that always answers step "check" with:
      """
      {"good": false}
      """
    And I have run the procedure "polish" with inputs:
      """
      {"draft": "v0"}
      """
    When I resume that run of "polish"
    Then the exit code is 3
    And the output contains "failed at loop improve, not at a step: there is no step to run again"
    And the refused resume left the run file of that run as it was, with status "failed"
    And the test agent was called 1 times for step "check"

  @RSM-043
  Scenario: A run that failed because a loop goes over something that is not a list is refused
    Given a procedure folder "teams" with procedure.aip:
      """
      Procedure teams "Greet every member of every team."

      Start "Input." {
        teams: list "The teams, each a list of names."
        Next_Step each_team
      }

      For each_team Over teams As team, At_Most 5 {
        For each_member Over team As member, At_Most 5 {
          Task_Agent greet "Greet {member}" {
            Read member
            Produce greeting: string "The greeting."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The teams." {
        Read teams
      }
      """
    And I have run the procedure "teams" with inputs:
      """
      {"teams": ["Ana"]}
      """
    When I resume that run of "teams"
    Then the exit code is 3
    And the output contains "failed at loop each_member, not at a step: there is no step to run again"
    And the refused resume left the run file of that run as it was, with status "failed"

  @RSM-044
  Scenario: A run that does not exist is refused
    When I run "aipr resume billing-support-agent nobody --agent-cmd unused --runs-dir .runs"
    Then the exit code is 3
    And the output contains "cannot read run nobody"
    And the folder ".runs" does not exist

  @RSM-045
  Scenario: A run id that is not a plain name is refused
    When I run "aipr resume billing-support-agent ../nobody --agent-cmd unused --runs-dir .runs"
    Then the exit code is 3
    And the output contains "invalid run id ../nobody: it must be a plain name"

  @RSM-046
  Scenario: A run that may still be running is refused
    Given a file ".runs/old.json" with:
      """
      {"format_version": 1, "run_id": "old",
       "bundle_id": "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd", "config_id": null,
       "status": "running", "done": false, "result": null, "state": {"message": "I was charged twice"},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1}]}
      """
    When I resume that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "run old is running: only a failed or cancelled run can be resumed"
    And the refused resume left the run file of that run as it was, with status "running"

  @RSM-047
  Scenario: A run file written before runs could be resumed is refused
    Given a file ".runs/old.json" with:
      """
      {"format_version": 1, "run_id": "old",
       "bundle_id": "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd", "config_id": null,
       "status": "failed", "done": false, "result": null, "state": {"message": "I was charged twice"},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1},
                 {"step": "triage", "kind": "agent", "status": "failed", "attempts": 1}],
       "failure": {"code": "server", "step": "triage", "message": "gone"}}
      """
    When I resume that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "run old cannot be resumed: its run file does not say where it stopped"
    And the refused resume left the run file of that run as it was, with status "failed"
    And the test agent was never called

  @RSM-048
  Scenario: A run file whose position is not one of the procedure is refused like one that has none
    Given a file ".runs/old.json" with:
      """
      {"format_version": 1, "run_id": "old",
       "bundle_id": "fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd", "config_id": null,
       "status": "failed", "done": false, "result": null, "state": {"message": "I was charged twice"},
       "trace": [{"step": "start", "kind": "start", "status": "ok", "attempts": 1}],
       "failure": {"code": "server", "step": "nowhere", "message": "gone"},
       "position": {"step": "nowhere", "exited": [], "loops": []}}
      """
    When I resume that run of "billing-support-agent"
    Then the exit code is 3
    And the output contains "run old cannot be resumed: its run file does not say where it stopped"
    And the refused resume left the run file of that run as it was, with status "failed"

  @RSM-049
  Scenario: A folder that is not valid any more is refused as an invalid procedure
    Given I have run the procedure "billing-support-agent" with inputs and "--max-attempts 1":
      """
      {"message": "I was charged twice"}
      """
    And a file "billing-support-agent/procedure.aip" with:
      """
      Procedure broken "No steps."
      """
    When I resume that run of "billing-support-agent"
    Then the exit code is 1
    And the output contains "error missing_end: the procedure has no End"
    And the refused resume left the run file of that run as it was, with status "failed"

  @RSM-050
  Scenario: resume needs an agent command
    When I run "aipr resume billing-support-agent old --runs-dir .runs"
    Then the exit code is 3
    And the output contains "--agent-cmd"

  @RSM-051
  Scenario: resume takes no inputs, which the run already has
    When I run "aipr resume billing-support-agent old --agent-cmd unused --inputs {}"
    Then the exit code is 3
    And the output contains "unrecognized arguments: --inputs"

  @RSM-052
  Scenario: resume does not write the record of the AIP console
    When I run "aipr resume billing-support-agent old --agent-cmd unused --aip-home aip"
    Then the exit code is 3
    And the output contains "unrecognized arguments: --aip-home"
