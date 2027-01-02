Feature: Make a procedure from Python through aipr.api
  aipr.api.make asks an agent for a procedure folder until it is valid and gives back
  its files. It writes nothing in the caller's folders and prints nothing. A make that
  fails is a result; a call that could not start raises before the agent is asked.

  "Make through the library" is a call to aipr.api.make with in-memory ports, never the
  CLI. The library agent gives the files of the fixtures in the order of the table, and
  repeats the last ones. A library check remembers every folder it was shown: only
  folders that aipr already takes as valid get to it.

  @MKA-001
  Scenario: A valid first answer gives its files back, and nothing is written or printed
    Given a library agent that makes these fixtures:
      | fixture     |
      | shout-valid |
    When I make "Upper-case a name" through the library
    Then the make has status "made" after 1 attempt
    And the made files are "procedure.aip, scripts/shout.py"
    And attempt 1 of the make has no problems
    And the working folder is empty
    And nothing was printed

  @MKA-002
  Scenario: The diagnostics go back to the agent and its second answer is accepted
    Given a library agent that makes these fixtures:
      | fixture           |
      | greet-unknown-key |
      | greet-valid       |
    When I make "Greet a person by name" through the library as "case-1"
    Then the make has status "made" after 2 attempts
    And attempt 1 of the make has 1 problem, containing "procedure.aip:9: error unknown_key"
    And attempt 2 of the make has no problems
    And the prompt of make attempt 1 does not contain "unknown_key"
    And the prompt of make attempt 2 contains "procedure.aip:9: error unknown_key"
    And the requests of the make were attempts "1, 2" of step "make", role "agent" and run id "case-1"

  @MKA-003
  Scenario: When the attempts run out the make has failed, with no files and the problems of each attempt
    Given a library agent that makes these fixtures:
      | fixture           |
      | greet-unknown-key |
    When I make "Greet a person by name" through the library with at most 2 attempts
    Then the make has status "failed" after 2 attempts
    And there are no made files
    And attempt 1 of the make has 1 problem, containing "unknown_key"
    And attempt 2 of the make has 1 problem, containing "unknown_key"

  @MKA-004
  Scenario: The caller's check refuses a valid folder, and that costs an attempt
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
      | shout-valid |
    And a library check that refuses a folder with no script, saying "a script is needed"
    When I make "Upper-case a name" through the library
    Then the make has status "made" after 2 attempts
    And attempt 1 of the make has 1 problem, containing "a script is needed"
    And the prompt of make attempt 2 contains "a script is needed"
    And the made files are "procedure.aip, scripts/shout.py"
    And the library check saw 2 folders, the last with the graph nodes "start, loud, end"

  @MKA-005
  Scenario: The caller's check is not asked about a folder that is not valid
    Given a library agent that makes these fixtures:
      | fixture           |
      | greet-unknown-key |
    And a library check that refuses a folder with no script, saying "a script is needed"
    When I make "Greet a person by name" through the library with at most 2 attempts
    Then the make has status "failed" after 2 attempts
    And the library check saw 0 folders

  @MKA-006
  Scenario: The given files are in the folder that is checked, in the result and named in the prompt
    Given a library agent that makes the fixture "shout-valid" without "scripts/shout.py"
    And the caller gives the file "scripts/shout.py" of the fixture "shout-valid"
    And a library check that accepts every folder
    When I make "Upper-case a name" through the library
    Then the make has status "made" after 1 attempt
    And the made files are "procedure.aip, scripts/shout.py"
    And the library check saw 1 folder, with the files "procedure.aip, scripts/shout.py"
    And the prompt of make attempt 1 contains "leave them out of your answer: scripts/shout.py"

  @MKA-007
  Scenario: An answer that writes a given file is rejected
    Given a library agent that makes the fixture "shout-valid" with its script as "scripts/shout.py"
    And the caller gives the file "scripts/shout.py" of the fixture "shout-valid"
    And the agent may write only in "scripts"
    And a library check that accepts every folder
    When I make "Upper-case a name" through the library with at most 1 attempt
    Then the make has status "failed" after 1 attempt
    And attempt 1 of the make has 1 problem, containing "scripts/shout.py: this file is given"
    And the library check saw 0 folders
    And the prompt of make attempt 1 contains "Write only here, whatever is said above: procedure.aip, aipr.toml, scripts/"

  @MKA-014
  Scenario: An answer that writes a given file under another spelling is rejected
    Given a library agent that makes the fixture "shout-valid" with its script as "scripts/./shout.py"
    And the caller gives the file "scripts/shout.py" of the fixture "shout-valid"
    And the agent may write only in "scripts"
    And a library check that accepts every folder
    When I make "Upper-case a name" through the library with at most 1 attempt
    Then the make has status "failed" after 1 attempt
    And attempt 1 of the make has 1 problem, containing "scripts/./shout.py: this file is given"
    And the library check saw 0 folders
    And the prompt of make attempt 1 contains "Write only here, whatever is said above: procedure.aip, aipr.toml, scripts/"

  @MKA-015
  Scenario: An answer that writes where it may not is rejected
    Given a library agent that makes the fixture "shout-valid" with its script as "assets/shout.py"
    And the caller gives the file "scripts/shout.py" of the fixture "shout-valid"
    And the agent may write only in "scripts"
    And a library check that accepts every folder
    When I make "Upper-case a name" through the library with at most 1 attempt
    Then the make has status "failed" after 1 attempt
    And attempt 1 of the make has 1 problem, containing "assets/shout.py: path is not allowed"
    And the library check saw 0 folders
    And the prompt of make attempt 1 contains "Write only here, whatever is said above: procedure.aip, aipr.toml, scripts/"

  @MKA-008
  Scenario: Each attempt says what it used, the rejected one too, and nothing when it was not measured
    Given a library agent that makes these fixtures:
      | fixture           | input_tokens | cost_usd |
      | greet-unknown-key | 100          | 0.002    |
      | greet-unknown-key |              |          |
      | greet-valid       | 120          | 0.003    |
    When I make "Greet a person by name" through the library
    Then the make has status "made" after 3 attempts
    And attempt 1 of the make used 100 input tokens and 0.002 USD
    And attempt 2 of the make has no usage
    And attempt 3 of the make used 120 input tokens and 0.003 USD

  @MKA-009
  Scenario: A make cancelled after its first attempt asks the agent no more
    Given a library agent that makes these fixtures:
      | fixture           |
      | greet-unknown-key |
      | greet-valid       |
    And the make is cancelled once the agent has been asked 1 time
    When I make "Greet a person by name" through the library
    Then the make has status "cancelled" after 1 attempt
    And there are no made files
    And the library agent was asked 1 time

  @MKA-010
  Scenario: An agent that cannot answer fails the make at once, with its cause
    Given a library agent that cannot answer a make because "no quota left"
    When I make "Greet a person by name" through the library
    Then the make has status "failed" after 1 attempt
    And there are no made files
    And attempt 1 of the make has 1 problem, containing "no quota left"
    And attempt 1 of the make was not answered and has no usage
    And the library agent was asked 1 time

  @MKA-011
  Scenario: Fewer than one attempt is refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with max_attempts "0"
    Then the library raises UsageError containing "max_attempts must be at least 1"
    And the library agent was not called

  @MKA-016
  Scenario: A given file outside the folder is refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with given "../notes.md"
    Then the library raises UsageError containing "../notes.md: path must be relative and stay inside the folder"
    And the library agent was not called

  @MKA-017
  Scenario: A given file that no procedure folder has is refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with given "notes.md"
    Then the library raises UsageError containing "notes.md: path is not allowed"
    And the library agent was not called

  @MKA-018
  Scenario: A given procedure.aip is refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with given "procedure.aip"
    Then the library raises UsageError containing "procedure.aip: the agent writes it"
    And the library agent was not called

  @MKA-019
  Scenario: A writable directory that no procedure folder has is refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with writable "secrets"
    Then the library raises UsageError containing "writable may only name assets, references and scripts"
    And the library agent was not called

  @MKA-020
  Scenario: A make id that is not a plain name is refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with make_id "../case"
    Then the library raises UsageError containing "invalid make id ../case: it must be a plain name"
    And the library agent was not called

  @MKA-012
  Scenario: The observer is told each attempt, in order, as the result has them
    Given a library agent that makes these fixtures:
      | fixture           | input_tokens | cost_usd |
      | greet-unknown-key | 100          | 0.002    |
      | greet-valid       | 120          | 0.003    |
    When I make "Greet a person by name" through the library
    Then the make observer was told attempts "1, 2", the same as in the result
    And the make observer was told attempt 1 before the agent was asked for attempt 2

  @MKA-013
  Scenario: With nothing given and nothing narrowed, the library asks what the command line asks
    Given a file "policy.md" with:
      """
      Refunds are only possible within 30 days.
      """
    And a test agent that answers step "make" with the files of fixture "greet-valid"
    And a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I run make with "--context policy.md", the description "Answer refund requests" into "refunds"
    And I make "Answer refund requests" through the library with the context file "policy.md"
    Then the prompt of make attempt 1 is the prompt the test agent received for step "make"
    And the prompt of make attempt 1 is this, with the language reference in its place:
      """
      Step: make
      Description: Answer refund requests
      <the language reference>

      Answer with one JSON object: {"files": {"<relative path>": "<content>"}}.
      Context policy.md:
      Refunds are only possible within 30 days.
      """

  @MKA-021
  Scenario: An error of the caller's check comes out as it is
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    And a library check that breaks with "rules not loaded"
    When I make "Greet a person by name" through the library
    Then the library raises that same error, "rules not loaded"
    And the library agent was asked 1 time

  @MKA-022
  Scenario: Given files that cannot be written together are refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with given "assets/a, assets/a/b"
    Then the library raises UsageError containing "the given files cannot be written"
    And the library agent was not called

  @MKA-023
  Scenario: An answer that writes one file under two paths is rejected
    Given a library agent that makes the fixture "shout-valid" with its script also as "scripts/./shout.py"
    And a library check that accepts every folder
    When I make "Upper-case a name" through the library with at most 1 attempt
    Then the make has status "failed" after 1 attempt
    And attempt 1 of the make has 1 problem, containing "scripts/./shout.py: this file is written twice"
    And the library check saw 0 folders

  @MKA-024
  Scenario: The caller's check and the result see each file under its plain path
    Given a library agent that makes the fixture "shout-valid" with its script as "./scripts/shout.py"
    And a library check that accepts every folder
    When I make "Upper-case a name" through the library
    Then the make has status "made" after 1 attempt
    And the made files are "procedure.aip, scripts/shout.py"
    And the library check saw 1 folder, with the files "procedure.aip, scripts/shout.py"

  @MKA-025
  Scenario: An answer with a backslash in a path is rejected
    Given a library agent that makes the fixture "shout-valid" with its script as "scripts/lib\shout.py"
    And a library check that accepts every folder
    When I make "Upper-case a name" through the library with at most 1 attempt
    Then the make has status "failed" after 1 attempt
    And attempt 1 of the make has 1 problem, containing "scripts/lib\shout.py: write the path with /"
    And the library check saw 0 folders

  @MKA-026
  Scenario: The observer is told what an attempt used when the caller's check breaks
    Given a library agent that makes these fixtures:
      | fixture     | input_tokens | cost_usd |
      | greet-valid | 100          | 0.002    |
    And a library check that breaks with "rules not loaded"
    When I make "Greet a person by name" through the library
    Then the library raises that same error, "rules not loaded"
    And the make observer was told 1 attempt, which used 100 input tokens and 0.002 USD
    And the make observer was told the problem "the answer could not be judged: RuntimeError: rules not loaded"

  @MKA-027
  Scenario: A given aipr.toml that cannot be read is refused before the agent is asked
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    When I make "Greet a person by name" through the library with given "aipr.toml"
    Then the library raises UsageError containing "aipr.toml: error syntax_error"
    And the library agent was not called

  @MKA-028
  Scenario: A call the caller stops cancels the make, and is no attempt
    Given a library agent that makes these fixtures:
      | fixture     |
      | greet-valid |
    And the caller stops the agent while it makes
    When I make "Greet a person by name" through the library
    Then the make has status "cancelled" after 0 attempts
    And there are no made files
    And the library agent was asked 1 time
