Feature: Every keyword accepts the aliases the glossary lists
  Some keywords have a short alias, listed in the glossary (AIP 0.9 spec,
  section 2.1, "The source language"), and the compiler accepts every keyword
  in any case and the aliases listed there (section 6, first paragraph). The
  aliases: Agent_Task for Task_Agent (section 6, "Step kinds"); Input for Read
  and before an input of Start, Go_To for Next_Step, Run and Script for
  Run_Script, Template for Prompt, Uses, Asset and Reference for Use, and When
  before a branch (section 6, "Clauses inside a step"); Max for At_Most and
  Next_Pass for Continue (section 6, "Loops"). An alias is the same keyword: it
  means what the canonical word means and gets the same diagnostics. A keyword
  is recognised by its position, so a key, a step or a label may still be
  called like one (section 2.1, second paragraph).

  @ALI-001
  Scenario: Agent_Task opens a Task_Agent
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Agent_Task hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @ALI-002
  Scenario: Input declares an input of Start and reads a key in any other step
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        Input name: string "A name."
        Input formal: true_or_false "Whether to be formal."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Input name, formal
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Input greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @ALI-003
  Scenario: Go_To says where a step goes and where a loop exits
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft."

      Start "Input." {
        draft: string "A draft."
        Go_To refine
      }

      Loop refine 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce better: string "The better draft."
          Continue
        }
        Go_To wrap
      }

      Task_Agent wrap "Wrap up this draft: {draft}" {
        Read draft
        Produce final: string "The final text."
        Go_To end
      }

      End "The final text." {
        Read final
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 4 steps"

  @ALI-004
  Scenario: Run and Script name the script of an Execute
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Shout a name, twice."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step shout
      }

      Execute shout "Upper-case the name." {
        Read name
        Run scripts/shout.py
        Produce loud: string "The name in capitals."
        Next_Step echo
      }

      Execute echo "Repeat the name." {
        Read loud
        Script scripts/echo.py
        Produce twice: string "The name, twice."
        Next_Step end
      }

      End "Result." {
        Read twice
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    And the procedure "shout" has a script "scripts/echo.py" that prints {"twice": "ADA ADA"}
    When I run "aipr validate shout"
    Then the exit code is 0
    And the output contains "ok shout: 4 steps"

  @ALI-005
  Scenario: Uses, Asset and Reference name the files a step uses
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Uses assets/policy.md
        Asset assets/tone.md
        Reference references/help.md "Only for names you cannot pronounce.",
          references/titles.md "Only for a formal greeting."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/policy.md" with:
      """
      Be brief.
      """
    And a file "greet/assets/tone.md" with:
      """
      Be warm.
      """
    And a file "greet/references/help.md" with:
      """
      Help.
      """
    And a file "greet/references/titles.md" with:
      """
      Titles.
      """
    When I run "aipr validate greet"
    Then the exit code is 0
    And the output contains "ok greet: 3 steps"

  @ALI-006
  Scenario: A file named with an alias is checked like any other, and the diagnostic keeps its wording
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet someone." {
        Read name
        Template assets/hello.md
        Reference references/help.md "Only for names you cannot pronounce."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/references/help.md" with:
      """
      Help.
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_file: assets/hello.md is the Prompt of hello but the file does not exist"

  @ALI-007
  Scenario: When may come before a branch, on some lines and not on others
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm, neutral] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        When angry -> end
        When calm -> end
        neutral -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 4 steps"

  @ALI-008
  Scenario: A branch written with When is a branch: a value without one is still missing_branch
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        When angry -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error missing_branch: by_tone has no branch for calm of tone"

  @ALI-009
  Scenario: Next_Pass ends a pass, as the last clause of a step and as the target of a branch
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it is good."

      Start "Input." {
        draft: string "A draft."
        Next_Step refine
      }

      Loop refine 3 Times {
        Task_Agent review "Is this draft good? {draft}" {
          Read draft
          Produce good: true_or_false "Whether the draft is good."
          Next_Step by_good
        }

        Route by_good "Only a draft that is not good is improved." {
          Read good
          true  -> Next_Pass
          false -> improve
        }

        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce better: string "The better draft."
          Next_Pass
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 5 steps"

  @ALI-010
  Scenario: Max is the cap of a loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish each draft until it is good."

      Start "Input." {
        drafts: list "The drafts."
        Next_Step each_draft
      }

      For each_draft Over drafts As draft, Max 5 {
        Loop refine Until good, Max 2, Else_Exit {
          Task_Agent review "Is this draft good? {draft}" {
            Read draft
            Produce good: true_or_false "Whether the draft is good."
            Continue
          }
          Continue
        }
        Next_Step end
      }

      End "The drafts." {
        Read drafts
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 3 steps"

  @ALI-011
  Scenario: An alias is accepted in any case
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Shout a name and greet it."
        Requires python 3.10

      Start "Input." {
        INPUT name: string "A name."
        go_to shout
      }

      Execute shout "Upper-case the name." {
        input name
        RUN scripts/shout.py
        Produce loud: string "The name in capitals."
        GO_TO hello
      }

      agent_task hello "Greet someone." {
        Input loud
        TEMPLATE assets/hello.md
        uses assets/policy.md
        Produce greeting: string "The greeting."
        Go_to end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    And a file "shout/assets/hello.md" with:
      """
      Greet {loud}.
      """
    And a file "shout/assets/policy.md" with:
      """
      Be brief.
      """
    When I run "aipr validate shout"
    Then the exit code is 0
    And the output contains "ok shout: 4 steps"

  @ALI-012
  Scenario: A diagnostic names the canonical keyword, whatever alias was written
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Agent_Task hello "Greet {name}." {
        Input name
        Produce greeting: string "The greeting."
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error missing_next_step: Task_Agent hello does not say where it goes; add Next_Step <step>, or Continue in a loop body"

  @ALI-013
  Scenario: A list that ends in a comma before an alias is a syntax_error that names the alias as written
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Produce greeting: string "The greeting."
        Input name,
        Go_To end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate greet"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a key after ',', got 'Go_To'"

  @ALI-014
  Scenario: When without its arrow is a syntax_error at the line of the When
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        When angry
          end
        calm -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:16: error syntax_error: expected '->' after 'angry', got 'end'"

  @ALI-015
  Scenario: A key, a step and a label may still be called like an alias
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        input: string "The customer's message."
        Next_Step run
      }

      Task_Agent run "Classify this message: {input}" {
        Read input
        Produce script: choice [when, max] "The class of the message."
        Next_Step template
      }

      Route template "Branch on the class." {
        Read script
        when -> asset
        max  -> end
      }

      Task_Agent asset "Explain the class of this message: {input}" {
        Read input, script
        Produce reference: string "The explanation."
        Next_Step end
      }

      End "The class." {
        Read script, input, reference
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 5 steps"

  @ALI-016
  Scenario: Next_Pass as the exit of a nested loop ends the outer pass
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish each draft twice."

      Start "Input." {
        drafts: list "The drafts."
        Next_Step each_draft
      }

      For each_draft Over drafts As draft, At_Most 5 {
        Loop refine 2 Times {
          Task_Agent improve "Improve this draft: {draft}" {
            Read draft
            Produce better: string "The better draft."
            Continue
          }
          Next_Pass
        }
        Next_Step end
      }

      End "The drafts." {
        Read drafts
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 3 steps"
