Feature: The shape of a procedure and of its steps is checked as soon as the file is read
  A procedure has one Start, written at top level, and the order of the steps in
  the file carries no meaning (AIP 0.9 spec, section 2.1, "Flow" and "Steps").
  Every step is a card: what it reads, the lines of its kind, what it produces
  and where it goes (section 2.1, "The shape of a card"). The spec names the
  diagnostic of each broken card (section 2.2, table of codes): missing_start,
  start_in_loop, missing_type, missing_next_step, missing_clause, unknown_step,
  route_reads_one and duplicate_branch. A flow that does not resolve is reported
  alone, without the unreachable_step it would cause (section 2.2, "One mistake,
  one error"). Types are lowercase names, never keywords (section 6, "Types").

  @STR-001
  Scenario: A procedure without Start is missing_start
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Say hello."

      Task_Agent greet "Say hello." {
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains "error missing_start: the procedure has no Start"

  @STR-002
  Scenario: A Start written after the other steps is still where the procedure begins
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      End "The greeting." {
        Read greeting
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @STR-003
  Scenario: A Start written inside a loop body is start_in_loop at its line
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice."

      Loop polish 2 Times {
        Start "Input." {
          draft: string "The draft."
          Next_Step improve
        }

        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:4: error start_in_loop: Start is inside Loop polish"

  @STR-004
  Scenario: A second Start inside a For body is start_in_loop, not duplicate_step
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Answer every ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each_ticket
      }

      For each_ticket Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Start "One ticket." {
          note: string "A note."
          Next_Step draft
        }

        Task_Agent draft "Answer this ticket: {ticket}" {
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
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error start_in_loop: Start is inside For each_ticket"
    And the output does not contain "duplicate_step"

  @STR-005
  Scenario: A Produce of a Task_Agent without a type is missing_type at the line of the Produce
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_type: greeting is produced in hello without a type; write greeting: <type>"

  @STR-006
  Scenario: A Produce of an Execute without a type, with the next clause right after it, is missing_type
    Given a procedure folder "ship" with procedure.aip:
      """
      Procedure ship "Publish a draft."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft
        Run_Script scripts/publish.py
        Produce url
        Next_Step end
      }

      End "Where it was published." {
        Read url
      }
      """
    And the procedure "ship" has a script "scripts/publish.py" that prints {"url": "https://example.com/p"}
    When I run "aipr validate ship"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error missing_type: url is produced in publish without a type; write url: <type>"

  @STR-007
  Scenario: A Task_Agent that does not say where it goes is missing_next_step, reported alone
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error missing_next_step: Task_Agent hello does not say where it goes; add Next_Step <step>, or Continue in a loop body"
    And the output does not contain "unreachable_step"

  @STR-008
  Scenario: A Start that does not say where it goes is missing_next_step
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
      }

      Task_Agent hello "Greet {name}." {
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
    And the output contains the line "procedure.aip:3: error missing_next_step: Start does not say where it goes; add Next_Step <step>"
    And the output does not contain "unreachable_step"

  @STR-009
  Scenario: A step in a loop body with neither Next_Step nor Continue is missing_next_step
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Execute improve "Improve the draft." {
          Read draft
          Run_Script scripts/improve.py
          Produce draft: string "The improved draft."
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And the procedure "tidy" has a script "scripts/improve.py" that prints {"draft": "better draft"}
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_next_step: Execute improve does not say where it goes; add Next_Step <step>, or Continue in a loop body"

  @STR-010
  Scenario: An Execute without Run_Script is missing_clause at the line of the step
    Given a procedure folder "ship" with procedure.aip:
      """
      Procedure ship "Publish a draft."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step publish
      }

      Execute publish "Publish the draft." {
        Read draft
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "Where it was published." {
        Read url
      }
      """
    When I run "aipr validate ship"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error missing_clause: Execute publish has no Run_Script"

  @STR-011
  Scenario: A Next_Step to start is unknown_step: nothing goes back to Start
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step start
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error unknown_step: start is the Start step, and no flow goes to it"
    And the output does not contain "cycle_without_loop"

  @STR-012
  Scenario: A branch to a step that does not exist is unknown_step at the line of the branch
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Answer calm messages."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route by_tone "Branch on tone." {
        Read tone
        angry -> end
        calm  -> repli
      }

      Task_Agent reply "Draft a calm reply." {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:17: error unknown_step: repli"

  @STR-013
  Scenario: A loop that exits to a step that does not exist is unknown_step at the line of its exit
    Given a procedure folder "tidy" with procedure.aip:
      """
      Procedure tidy "Improve a draft twice, then publish it."

      Start "Input." {
        draft: string "The draft."
        Next_Step polish
      }

      Loop polish 2 Times {
        Task_Agent improve "Improve the draft." {
          Read draft
          Produce draft: string "The improved draft."
          Continue
        }

        Next_Step publsh
      }

      Task_Agent publish "Publish the draft." {
        Read draft
        Produce url: string "Where it was published."
        Next_Step end
      }

      End "The published draft." {
        Read url
      }
      """
    When I run "aipr validate tidy"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error unknown_step: publsh"

  @STR-022
  Scenario: A Confidence_Below to a step that does not exist is unknown_step at its line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and escalate a doubtful answer."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step by_tone
      }

      Route by_tone "Branch on tone." {
        Read classification.tone
        Confidence_Below 0.8 -> revew
        angry -> end
        calm  -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error unknown_step: revew"

  @STR-014
  Scenario: A type written in capitals is a syntax_error: types are lowercase names, not keywords
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: STRING "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a type after 'greeting:', got 'STRING'"

  @STR-015
  Scenario: A question type written in capitals is a syntax_error
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
          tone: CHOICE [angry, calm] "How does the customer sound?"
        }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error syntax_error: expected a type after 'tone:', got 'CHOICE'"

  @STR-016
  Scenario: A Produce whose colon is followed by the next clause is a syntax_error that expects a type
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting:
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a type after 'greeting:', got 'Next_Step'"

  @STR-021
  Scenario: A word that is no type of the language is a syntax_error
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet a person by name."

      Start "Who to greet." {
        name: string "The person's name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: text "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a type after 'greeting:', got 'text'"

  @STR-017
  Scenario: A Route without a Read is route_reads_one at the line of the Route
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route by_tone "Branch on tone." {
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:14: error route_reads_one: Route by_tone reads no key, and a Route reads one answer"

  @STR-018
  Scenario: A Route that reads two keys is route_reads_one at the line of the Route
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Produce urgent: true_or_false "Whether it is urgent."
        Next_Step by_tone
      }

      Route by_tone "Branch on tone." {
        Read tone, urgent
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error route_reads_one: Route by_tone reads 2 keys, and a Route reads one answer"

  @STR-019
  Scenario: A second branch for one value is duplicate_branch at its line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Answer calm messages."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route by_tone "Branch on tone." {
        Read tone
        angry -> end
        calm  -> reply
        calm  -> end
      }

      Task_Agent reply "Draft a calm reply." {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The reply." {
        Read reply
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error duplicate_branch: calm already has a branch in by_tone"

  @STR-020
  Scenario: A Route with a repeated branch and a value without one is reported as duplicate_branch
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route by_tone "Branch on tone." {
        Read tone
        angry -> end
        angry -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:17: error duplicate_branch: angry already has a branch in by_tone"
    And the output does not contain "missing_branch"

  @STR-023
  Scenario: A branch to start is unknown_step, as a Next_Step to it is
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route by_tone "Branch on tone." {
        Read tone
        angry -> end
        calm  -> start
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:17: error unknown_step: start is the Start step, and no flow goes to it"
    And the output does not contain "cycle_without_loop"
