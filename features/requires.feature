Feature: Requires
  A procedure that runs scripts says what the machine needs in its header:
  Requires <interpreter> <version> (AIP 0.9 spec, section 2, "Header"), keyword
  case-insensitive, the version a dotted number. A procedure with an Execute step
  and no Requires is missing_requires, at the first Execute (spec, table of codes).
  A header line written after the first step is a syntax_error that says it
  belongs in the header. aipr runs Python scripts only, so another interpreter is
  unsupported. Before the first Execute a run reaches, aipr checks that the Python
  that runs the scripts is at least every version Requires names, as a minimum
  (runtime.md, "Steps"); when it is not, the run fails at that Execute with
  requires_unmet, before the script runs. A run that reaches no Execute checks
  nothing.

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry customers and answer calm ones."
        Requires python 99

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route On by_tone "Escalate or answer." {
        Read tone
        angry -> escalate
        calm  -> reply
      }

      Execute escalate "Open a ticket." {
        Read message
        Run_Script scripts/escalate.py
        Produce ticket: string "The ticket."
        Next_Step end
      }

      Task_Agent reply "Answer the customer: {message}" {
        Read message
        Produce answer: string "The reply."
        Next_Step end
      }

      End "The message." {
        Read message
      }
      """
    And a file "triage/scripts/escalate.py" with:
      """
      import json
      import os
      import sys

      json.load(sys.stdin)
      os.makedirs("ran", exist_ok=True)
      open("ran/marker", "w").close()
      print(json.dumps({"ticket": "T-1"}))
      """
    And the test agent answers step "reply" with:
      """
      {"answer": "Sorry about that."}
      """

  @REQ-001
  Scenario: Requires with an interpreter and a version is valid, keywords in any case and more than once
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python 3.10
        requires PYTHON 3

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 0

  @REQ-002
  Scenario: An Execute with no Requires in the header is missing_requires, once, at the first Execute
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step quiet
      }

      Execute quiet "Lower-case the shout." {
        Read shout
        Run_Script scripts/loud.py
        Produce whisper: string "The shout in small letters."
        Next_Step end
      }

      End "The shout." {
        Read whisper
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:8: error missing_requires: Execute loud runs a script, but the header declares no Requires; add Requires <interpreter> <version>, such as Requires python 3.10"
    And the output does not contain "Execute quiet"

  @REQ-003
  Scenario: Requires with nothing after it is a syntax_error
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:2: error syntax_error: expected an interpreter after 'Requires', such as 'python 3.10'"

  @REQ-004
  Scenario: Requires with no version is a syntax_error
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:2: error syntax_error: expected a version after 'Requires python'"

  @REQ-005
  Scenario: Requires with a version that is not a number is a syntax_error
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python abc

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:2: error syntax_error: expected a version after 'Requires python', got 'abc'"

  @REQ-006
  Scenario: Requires with a word after the version is a syntax_error
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python 3.10 extra

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:2: error syntax_error: unexpected 'extra' after 'Requires python 3.10'"

  @REQ-007
  Scenario: Requires with a comparison is a syntax_error
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python>=3.10

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:2: error syntax_error: unexpected character '>'"

  @REQ-008
  Scenario: Requires of an interpreter other than python is unsupported
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires node 20

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:2: error unsupported: Requires node 20: aipr runs python scripts only; write Requires python <version>"

  @REQ-009
  Scenario: Requires python3 is unsupported, and says to write python
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python3 3.10

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:2: error unsupported: Requires python3 3.10: aipr runs python scripts only; write Requires python <version>"

  @REQ-010
  Scenario: A Requires after the first step is a syntax_error that says it belongs in the header
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Requires python 3.11

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error syntax_error: 'Requires' belongs in the header, before the first step"

  @REQ-011
  Scenario: A Use_When inside a step is a syntax_error that says it belongs in the header
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud "Upper-case the name." {
        Read name
        Use_When "A name needs shouting."
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:11: error syntax_error: 'Use_When' belongs in the header, before the first step"

  @REQ-012
  Scenario: An Avoid after the first step is a syntax_error that says it belongs in the header
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      anti_pattern "Names that are already in capitals."

      Execute loud "Upper-case the name." {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA", "whisper": "ada"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains "procedure.aip:9: error syntax_error: 'Avoid' belongs in the header, before the first step"

  @REQ-013
  Scenario: A run that reaches an Execute fails there with requires_unmet before the script runs
    Given a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "escalate"
    And the test agent was called 1 times for step "classify"
    And the output contains "requires_unmet: this machine lacks what the procedure requires: interpreter python>=99 (found "
    And the folder "ran" does not exist

  @REQ-014
  Scenario: A run that reaches no Execute checks nothing and ends
    Given a test agent that answers step "classify" with:
      """
      {"tone": "calm"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the test agent was called 1 times for step "reply"

  @REQ-015
  Scenario: Every Requires python must be met, and the failure names the one that is not
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry customers and answer calm ones."
        Requires python 3.10
        requires PYTHON 99
        Requires python 3
        Requires python 100

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route On by_tone "Escalate or answer." {
        Read tone
        angry -> escalate
        calm  -> reply
      }

      Execute escalate "Open a ticket." {
        Read message
        Run_Script scripts/escalate.py
        Produce ticket: string "The ticket."
        Next_Step end
      }

      Task_Agent reply "Answer the customer: {message}" {
        Read message
        Produce answer: string "The reply."
        Next_Step end
      }

      End "The message." {
        Read message
      }
      """
    And a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 2
    And the output contains "interpreter python>=99 (found "
    And the output contains "); interpreter python>=100 (found "
    And the output does not contain "python>=3.10"

  @REQ-016
  Scenario: A version is a minimum compared number by number, so 3.9 and 3 are met by a newer Python
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry customers and answer calm ones."
        Requires python 3.9
        Requires python 3

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route On by_tone "Escalate or answer." {
        Read tone
        angry -> escalate
        calm  -> reply
      }

      Execute escalate "Open a ticket." {
        Read message
        Run_Script scripts/escalate.py
        Produce ticket: string "The ticket."
        Next_Step end
      }

      Task_Agent reply "Answer the customer: {message}" {
        Read message
        Produce answer: string "The reply."
        Next_Step end
      }

      End "The message." {
        Read message
      }
      """
    And a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the folder "ran" contains "marker"

  @REQ-017
  Scenario: The reference-format record of a run that failed its Requires says requires_unmet
    Given a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And I have run the procedure "triage" with inputs and "--aip-home aip":
      """
      {"message": "Charged twice!"}
      """
    When I read the AIP record of that run in "aip"
    Then the value at "run.error.error" is "requires_unmet"
    And the value at "run.error.step" is "escalate"
    And the value at "run.requires_checked" is false

  @REQ-018
  Scenario: A key or a label named like a header word is still a name
    Given a procedure folder "names" with procedure.aip:
      """
      Procedure names "Keys and labels named like header words."

      Start "Input." {
        avoid: string "A thing to avoid."
        Next_Step classify
      }

      Task_Agent classify "Classify {avoid}." {
        Read avoid
        Produce requires: choice [avoid, use_when] "What it needs."
        Next_Step by_need
      }

      Route On by_need "Go on either way." {
        Read requires
        avoid -> end
        use_when -> end
      }

      End "The thing." {
        Read avoid
      }
      """
    When I run "aipr validate names"
    Then the exit code is 0
