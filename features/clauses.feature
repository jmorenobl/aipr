Feature: A step is a card: its clauses come in a fixed order, each kind takes its own, and a clause that names one thing is written once
  Every step is a card in a fixed order: what it reads, the
  lines of its kind, what it produces, then where it goes (AIP 0.9 spec, section
  2.1, "The shape of a card" and "Steps"). A Route is Read, then its check and
  its branches, in any order among themselves; a loop is its header clauses, its
  body and its exit line, which is the last line of the block (section 2.6, "The
  body"). "Three clause orders, and they are checked ... A clause out of order is
  a syntax_error that names the order." Each kind of step takes the clauses
  section 6 lists for it ("Clauses inside a step", the column "Where") and no
  other: a clause of the language written in a kind that does not take it is a
  syntax_error that names the clauses the kind takes. The spec does not say what
  a clause written twice means; aipr refuses a second one of every clause that
  names one thing (the script, the command, the prompt, the questions, the key
  of a decision, the check of a Route, where the step goes, and the cap, the
  Collect and the Else of a loop header), because keeping one of the two would
  hide the other. Read, Use, a typed Produce and the branches of a Route repeat
  by design. Every diagnostic is on the line of the clause at fault.

  # The order of a step's clauses (section 2.1, "The shape of a card": "Three clause orders, and they
  # are checked"; "Steps": "Every block has three parts in a fixed order").

  @CLS-001
  Scenario: A Read after a Produce is a syntax_error that names the order of a step
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Produce greeting: string "The greeting."
        Read name
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: 'Read' is written after 'Produce': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-002
  Scenario: A Produce after the Next_Step is a syntax_error that names the order of a step
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Next_Step end
        Produce greeting: string "The greeting."
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error syntax_error: 'Produce' is written after 'Next_Step': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-003
  Scenario: The line of a kind after the Produce is a syntax_error: Run_Script comes before what the step produces
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Execute hello "Build the greeting." {
        Read name
        Produce greeting: string "The greeting."
        Run_Script scripts/hello.py
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: 'Run_Script' is written after 'Produce': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-004
  Scenario: A Read after a line of the kind is a syntax_error, also when another Read came first
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        language: string "The language to greet in."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Use assets/style.md
        Read language
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: 'Read' is written after 'Use': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-005
  Scenario: The questions of a Decide before its Read are a syntax_error on the line of the Read
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Read message
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        true -> refund
        false -> end
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: 'Read' is written after 'Answer_Questions': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-006
  Scenario: An input of Start after its Next_Step is a syntax_error: the inputs are the lines of its kind
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        Next_Step hello
        name: string "A name."
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:5: error syntax_error: '<key>: <type>' is written after 'Next_Step': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-007
  Scenario: The Read of a Route after a branch is a syntax_error that names the order of a Route
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        true -> refund
        Read classification.billing
        false -> end
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error syntax_error: 'Read' is written after '<value> -> <target>': the order of a Route is Read, then its check and its branches"

  @CLS-008
  Scenario: A Produce after the Continue is a syntax_error: Continue is where the step goes
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Continue
          Produce reply: string "The reply."
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: 'Produce' is written after 'Continue': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-009
  Scenario: The order message writes a clause by its canonical keyword, whatever alias and case the file uses
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        output greeting: string "The greeting."
        reads name
        go_to end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: 'Read' is written after 'Produce': the order of a step is Read, the lines of its kind, Produce, then where it goes"

  @CLS-010
  Scenario: Within one part of the card the clauses come in any order and Read, Use and Produce repeat
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        language: string "The language to greet in."
        Next_Step hello
      }

      Execute hello "Build the greeting." {
        Read name
        Read language
        Use assets/style.md
        Command "python scripts/hello.py --formal"
        Run_Script scripts/hello.py
        Use assets/names.md
        Produce greeting: string "The greeting."
                tone: string "The tone it was written in."
        Produce length: integer "How many words it has."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/scripts/hello.py" with:
      """
      print('{}')
      """
    And a file "greet/assets/style.md" with:
      """
      Be warm.
      """
    And a file "greet/assets/names.md" with:
      """
      Use the first name.
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @CLS-011
  Scenario: History may come before the questions, and the check of a Route between its branches
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        History true
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        true -> refund
        Confidence_Below 0.8 -> end
        false -> end
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 5 steps"

  # Which clauses each kind of step takes (section 6, "Clauses inside a step", the column "Where";
  # section 2.1, "Steps").

  @CLS-012
  Scenario: A Produce in End is a syntax_error that names the clauses End takes
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
        Produce farewell: string "A goodbye."
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:16: error syntax_error: 'Produce' is not a clause of End, which takes Read"

  @CLS-013
  Scenario: A Next_Step in End is a syntax_error, not a cycle
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
        Next_Step end
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:16: error syntax_error: 'Next_Step' is not a clause of End, which takes Read"
    And the output does not contain "cycle_without_loop"

  @CLS-014
  Scenario: A Read in Start is a syntax_error: Start reads nothing
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        Read name
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:4: error syntax_error: 'Read' is not a clause of Start, which takes <key>: <type> and Next_Step"
    And the output does not contain "unavailable_key"

  @CLS-015
  Scenario: A Produce in Start is a syntax_error: its inputs are written without a keyword
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        Produce name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:4: error syntax_error: 'Produce' is not a clause of Start, which takes <key>: <type> and Next_Step"

  @CLS-016
  Scenario: A Run_Script in a Task_Agent is a syntax_error that names the clauses a Task_Agent takes
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Run_Script scripts/hello.py
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: 'Run_Script' is not a clause of Task_Agent, which takes Read, Prompt, Use, Produce, Next_Step and Continue"

  @CLS-017
  Scenario: A Prompt in an Execute is a syntax_error, and the message writes the alias as Prompt
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Execute hello "Build the greeting." {
        Read name
        Run_Script scripts/hello.py
        template assets/hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: 'Prompt' is not a clause of Execute, which takes Read, Run_Script, Command, Use, Produce, Next_Step and Continue"
    And the output does not contain "missing_file"

  @CLS-018
  Scenario: A Use in a Decide is a syntax_error that names the clauses a Decide takes
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Use references/policy.md
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        true -> refund
        false -> end
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: 'Use' is not a clause of Decide, which takes Read, Answer_Questions, History, Produce, Next_Step and Continue"
    And the output does not contain "missing_file"

  @CLS-019
  Scenario: The questions of a Decide in an Aggregate are a syntax_error that names the clauses an Aggregate takes
    Given a procedure folder "audit" with procedure.aip:
      """
      Procedure audit "Check a reply against the policy."

      Start "Input." {
        reply: string "The reply to check."
        Next_Step check
      }

      Decide check "Check the reply." {
        Read reply
        Answer_Questions {
          polite: true_or_false "Is the reply polite?"
          accurate: true_or_false "Is the reply accurate?"
        }
        Produce checks
        Next_Step summary
      }

      Aggregate summary "Sum the checks up." {
        Read checks
        Answer_Questions {
          all_hold: true_or_false "Do all the checks hold?"
        }
        Produce verdict
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    When I run "aipr validate audit"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error syntax_error: 'Answer_Questions' is not a clause of Aggregate, which takes Read, Aggregations, Produce, Next_Step and Continue"

  @CLS-020
  Scenario: A Produce in a Route is a syntax_error that names the clauses a Route takes
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        Produce topic: string "The topic."
        true -> refund
        false -> end
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error syntax_error: 'Produce' is not a clause of Route, which takes Read, Confidence_Below and <value> -> <target>"

  @CLS-021
  Scenario: A Next_Step in a Route is a syntax_error: its branches say where it goes
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        true -> refund
        false -> end
        Next_Step refund
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error syntax_error: 'Next_Step' is not a clause of Route, which takes Read, Confidence_Below and <value> -> <target>"

  @CLS-022
  Scenario: A Continue clause in a Route is a syntax_error: in a Route, Continue is the target of a branch
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Escalate the urgent tickets."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent sort "Say whether this ticket is urgent: {ticket}" {
          Read ticket
          Produce urgent: true_or_false "Whether the ticket is urgent."
          Next_Step by_urgency
        }

        Route by_urgency "Branch on the urgency." {
          Read urgent
          true -> escalate
          Continue
        }

        Task_Agent escalate "Escalate this ticket: {ticket}" {
          Read ticket
          Produce escalation: string "Who was told."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error syntax_error: 'Continue' is not a clause of Route, which takes Read, Confidence_Below and <value> -> <target>"
    And the output does not contain "missing_branch"

  @CLS-023
  Scenario: A Confidence_Below in a Task_Agent is a syntax_error: the check is a clause of Route
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Confidence_Below 0.8 -> end
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: 'Confidence_Below' is not a clause of Task_Agent, which takes Read, Prompt, Use, Produce, Next_Step and Continue"

  @CLS-024
  Scenario: A branch line in a Task_Agent is a syntax_error: branches are a clause of Route
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        formal -> end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error syntax_error: '<value> -> <target>' is not a clause of Task_Agent, which takes Read, Prompt, Use, Produce, Next_Step and Continue"

  @CLS-025
  Scenario: A key with a type in End is a syntax_error: End reads its result and declares nothing
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        greeting: string "The greeting."
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error syntax_error: '<key>: <type>' is not a clause of End, which takes Read"

  @CLS-026
  Scenario: A key with a type and no Produce before it is a syntax_error: it only continues a Produce
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: '<key>: <type>' continues a Produce, and hello has written none"

  # A clause a step takes once (section 6: each names one thing, "the script", "the task template",
  # "the one key the decision writes", "where the run goes"; the spec does not say what a second one means).

  @CLS-027
  Scenario: A second Run_Script in a step is a syntax_error on its line
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Execute hello "Build the greeting." {
        Read name
        Run_Script scripts/hello.py
        Run_Script scripts/goodbye.py
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: 'Run_Script' is written twice in hello, which takes it once"
    And the output does not contain "missing_file"

  @CLS-028
  Scenario: A second Command in a step is a syntax_error: neither the first nor the last wins
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Execute hello "Build the greeting." {
        Read name
        Run_Script scripts/hello.py
        Command "python scripts/hello.py --formal"
        Command "python scripts/hello.py --casual"
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:13: error syntax_error: 'Command' is written twice in hello, which takes it once"

  @CLS-029
  Scenario: A second Next_Step in a step is a syntax_error: a step goes to one place
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step review
        Next_Step end
      }

      Task_Agent review "Review the greeting." {
        Read greeting
        Produce comment: string "A comment on it."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: 'Next_Step' is written twice in hello, which takes it once"
    And the output does not contain "unreachable_step"

  @CLS-030
  Scenario: A Next_Step and a Continue in one step are a syntax_error: a step takes one of the two
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Next_Step check
          Continue
        }

        Task_Agent check "Check the reply to this ticket: {ticket}" {
          Read ticket, reply
          Produce checked: string "What the check found."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:13: error syntax_error: 'Continue' is written after 'Next_Step' in draft, which takes one of the two"

  @CLS-031
  Scenario: A second Produce in a Decide is a syntax_error: a decision writes one key
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Produce classification
        Produce topic
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        true -> refund
        false -> end
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:14: error syntax_error: 'Produce' is written twice in classify, which takes it once"

  @CLS-032
  Scenario: A second Answer_Questions block in a Decide is a syntax_error: the questions go in one block
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Answer_Questions {
          angry: true_or_false "Is the customer angry?"
        }
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        true -> refund
        false -> end
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:13: error syntax_error: 'Answer_Questions' is written twice in classify, which takes it once"

  @CLS-033
  Scenario: A second Confidence_Below in a Route is a syntax_error: a Route has one check
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply when it is about a charge."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is the message about a charge?"
        }
        Produce classification
        Next_Step by_topic
      }

      Route by_topic "Branch on the topic." {
        Read classification.billing
        Confidence_Below 0.8 -> end
        true -> refund
        false -> end
        Confidence_Below 0.5 -> refund
      }

      Task_Agent refund "Write a reply about the charge in this message: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply, when there is one." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:22: error syntax_error: 'Confidence_Below' is written twice in by_topic, which takes it once"

  # The exit line of a loop is its last line (section 2.6, "The body": "The exit line is the last line of
  # the block"; section 2.1: "A loop: the header clauses, the body, the exit line").

  @CLS-034
  Scenario: A step after the exit line of a loop is a syntax_error on the step's line, not an unreachable step
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end

        Task_Agent check "Check the reply to this ticket: {ticket}" {
          Read ticket
          Produce checked: string "What the check found."
          Continue
        }
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:17: error syntax_error: expected '}' after the exit line of For each, got 'Task_Agent'"
    And the output does not contain "unreachable_step"

  @CLS-035
  Scenario: A second exit line is a syntax_error: neither the first nor the last wins
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
        Next_Step each
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:16: error syntax_error: expected '}' after the exit line of For each, got 'Next_Step'"
    And the output does not contain "cycle_without_loop"

  @CLS-036
  Scenario: An exit line written before the steps of the body is a syntax_error on the line of the step after it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Next_Step end

        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
          Continue
        }
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error syntax_error: expected '}' after the exit line of Loop polish, got 'Task_Agent'"

  # An option a loop header takes once (section 2.6, "The forms": `At_Most <n>`, `[, Collect <key> Into
  # <list>]`, `[, Else_Fail | Else_Exit]`; the spec does not say what a second one means).

  @CLS-037
  Scenario: A second At_Most in a loop header is a syntax_error on the header's line
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, At_Most 5 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: 'At_Most' is written twice in the header of For each, which takes it once"

  @CLS-038
  Scenario: Else_Fail and Else_Exit in one header are a syntax_error: an Until takes one of the two
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it reads well."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3, Else_Fail, Else_Exit {
        Task_Agent improve "Improve the draft and say whether it is ready." {
          Read draft
          Produce draft: string "The improved draft."
          Produce ready: true_or_false "Whether it is ready."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: 'Else_Exit' is written after 'Else_Fail' in the header of Loop polish, which takes one of the two"

  @CLS-039
  Scenario: A second Collect in a For header is a syntax_error: a For collects one key
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies, Collect reply Into answers {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: 'Collect' is written twice in the header of For each, which takes it once"

  @CLS-040
  Scenario: The options of a loop header come in any order
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, Collect reply Into replies, At_Most 5 {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 0
    And the output contains "ok batch: 3 steps"
