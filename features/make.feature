Feature: Make a procedure from a description
  aipr make turns a description in natural language into a procedure folder.
  An agent writes the files; aipr validate is the judge. When the files do not
  validate, the diagnostics go back to the agent and it tries again, up to a
  number of attempts. aipr writes the folder only when it validates.

  The prompt starts with the line "Step: make", carries the description, any
  context files, and a reference of the AIP subset aipr supports. The agent
  answers one JSON object: {"files": {"<relative path>": "<content>", ...}}.
  Allowed paths are procedure.aip, aipr.toml and files under assets/,
  references/ and scripts/.

  A valid answer still needs a human review: aipr can tell that a procedure is
  well formed, not that it does what the description meant.

  @MAK-001
  Scenario: A valid answer on the first attempt is written and validates
    Given a test agent that answers step "make" with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the folder "greet" contains "procedure.aip"
    And the output contains "attempt 1: ok"
    And the output contains "wrote greet/procedure.aip"
    And running "aipr validate greet" exits with code 0

  @MAK-002
  Scenario: Scripts the agent writes are written with the procedure
    Given a test agent that answers step "make" with the files of fixture "shout-valid"
    When I run make with the description "Upper-case a name with a script" into "shout"
    Then the exit code is 0
    And the folder "shout" contains "procedure.aip"
    And the folder "shout" contains "scripts/shout.py"

  @MAK-003
  Scenario: Diagnostics go back to the agent with their code and line
    Given a test agent that answers step "make" first with the files of fixture "greet-unknown-key"
    And then with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the test agent was called 2 times for step "make"
    And the output contains "attempt 1: 1 error"
    And the second prompt for step "make" contains "unknown_key"
    And the second prompt for step "make" contains "procedure.aip:9"

  @MAK-004
  Scenario: The prompt carries the description and the language reference
    Given a test agent that answers step "make" with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet"
    Then the prompt the test agent received for step "make" contains "Greet a person by name"
    And that prompt contains "Task_Agent"
    And that prompt contains "Next_Step"
    And that prompt contains "Run_Script"
    And that prompt contains "procedure.aip"

  @MAK-005
  Scenario: Context files are added to the prompt
    Given a file "policy.md" with:
      """
      Refunds are only possible within 30 days.
      """
    And a test agent that answers step "make" with the files of fixture "greet-valid"
    When I run make with "--context policy.md", the description "Answer refund requests" into "refunds"
    Then the prompt the test agent received for step "make" contains "Refunds are only possible within 30 days."

  @MAK-006
  Scenario: When the attempts run out nothing is written and the last diagnostics are shown
    Given a test agent that always answers step "make" with the files of fixture "greet-unknown-key"
    When I run make with "--max-attempts 2", the description "Greet a person by name" into "greet"
    Then the exit code is 2
    And the test agent was called 2 times for step "make"
    And the folder "greet" does not exist
    And the output contains "unknown_key"

  @MAK-007
  Scenario: A file outside the allowed paths rejects the attempt and is never written
    Given a test agent that answers step "make" first with:
      """
      {"files": {"procedure.aip": "Procedure x \"x\"", "../evil.py": "print('owned')"}}
      """
    And then with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the test agent was called 2 times for step "make"
    And the second prompt for step "make" contains "../evil.py"
    And no file "evil.py" exists outside the folder "greet"

  @MAK-008
  Scenario: An existing folder that is not empty is refused before calling the agent
    Given a file "greet/notes.txt" with:
      """
      keep me
      """
    And a test agent that answers step "make" with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 3
    And the test agent was never called
    And the file "greet/notes.txt" still contains "keep me"

  @MAK-009
  Scenario: An output path that is a file is refused before calling the agent
    Given a file "greet" with:
      """
      keep me
      """
    And a test agent that answers step "make" with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 3
    And the test agent was never called
    And the output contains "greet"
    And the file "greet" still contains "keep me"

  @MAK-010
  Scenario: An agent command with an unclosed quote is a usage error
    When I run make with "--agent-cmd python\'x", the description "Greet a person by name" into "greet"
    Then the exit code is 3
    And the output contains "--agent-cmd"
    And the folder "greet" does not exist

  @MAK-011
  Scenario: The language reference tells the agent that a procedure with a script declares Requires
    Given a test agent that answers step "make" with the files of fixture "shout-valid"
    When I run make with the description "Upper-case a name" into "shout"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "A procedure with an Execute step declares Requires python <version> in the header"
    And that prompt does not contain "Task_Agent, Run_Script"

  @MAK-012
  Scenario: A context file that is not UTF-8 is a usage error before calling the agent
    Given a file "policy.md" encoded in Latin-1 with:
      """
      Refunds are only possible within 30 days, in the café too.
      """
    And a test agent that answers step "make" with the files of fixture "greet-valid"
    When I run make with "--context policy.md", the description "Answer refund requests" into "refunds"
    Then the exit code is 3
    And the test agent was never called
    And the folder "refunds" does not exist
    And the output contains "cannot read context file policy.md: expected UTF-8 text, got the byte 0xe9"

  @MAK-013
  Scenario: An output path under a file is refused before calling the agent
    Given a file "greet" with:
      """
      keep me
      """
    And a test agent that answers step "make" with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet/sub"
    Then the exit code is 3
    And the test agent was never called
    And the output contains "greet/sub"
    And the file "greet" still contains "keep me"

  @MAK-014
  Scenario: Every path that is not allowed counts as one error of the attempt
    Given a test agent that always answers step "make" with:
      """
      {"files": {"procedure.aip": "Procedure x \"x\"", "../evil.py": "print('owned')", "/etc/owned": "x", "notes; old.txt": "x"}}
      """
    When I run make with "--max-attempts 1", the description "Greet a person by name" into "greet"
    Then the exit code is 2
    And the output contains "attempt 1: 3 errors: ../evil.py: path must be relative and stay inside the folder; /etc/owned: path must be relative and stay inside the folder; notes; old.txt: path is not allowed"
    And the folder "greet" does not exist

  @MAK-015
  Scenario: An agent command that cannot start is the error of its attempt
    When I run make with "--agent-cmd no-such-agent-command-xyz", the description "Greet a person by name" into "greet"
    Then the exit code is 2
    And the output contains "attempt 1: the agent command did not run"
    And the folder "greet" does not exist
