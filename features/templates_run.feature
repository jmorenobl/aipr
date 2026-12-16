Feature: What a step is handed: the prompt file and the assets
  The prompt of a Task_Agent is its description, or the file named by Prompt,
  which Template also spells (AIP 0.9 spec, section 2.1, "Steps", the Task_Agent
  row; section 6, "Clauses inside a step", the Prompt row; section 5, item 2).
  The runtime renders it, {key} from the state and {assets[stem]} from the Use
  files, and an Execute script receives its Use assets by stem
  (docs/language/runtime.md, "Steps", Execute and Task_Agent). An asset reaches a
  step as a file, not as a state key (docs/language/limitations.md), so its text
  is handed as it is written: a brace inside an asset is a brace (section 2.1,
  "Strings": any other brace is a brace).

  @TPR-001
  Scenario: Template names the prompt file, and the file is the prompt instead of the description
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet a person." {
        Read name
        Template assets/hello.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/hello.md" with:
      """
      Say hello to {name}, in one line.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "hello" contains "Say hello to Ada, in one line."
    And that prompt does not contain "Greet a person."

  @TPR-002
  Scenario: The text of an asset is inserted as it is written
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet a person." {
        Read name
        Prompt assets/hello.md
        Use assets/policy.md
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "greet/assets/hello.md" with:
      """
      Say hello to {name}.
      Policy:
      {assets[policy]}
      """
    And a file "greet/assets/policy.md" with:
      """
      Write {name} as it was given; never write {nickname}.
      """
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "hello" contains "Say hello to Ada."
    And that prompt contains "Write {name} as it was given; never write {nickname}."

  @TPR-003
  Scenario: An assets placeholder that names no asset of the step is left as written
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}. Policy: {assets[policy]} Tone: {assets[tone]}" {
        Read name
        Use assets/policy.md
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
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "hello" contains "Greet Ada. Policy: Be brief."
    And that prompt contains "Tone: {assets[tone]}"

  @TPR-004
  Scenario: A script receives the assets it uses by the name of the file without its extension
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Shout a name."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step shout
      }

      Execute shout "Upper-case the name." {
        Read name
        Run_Script scripts/shout.py
        Use assets/config.json, references/help.md
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And the procedure "shout" has a script "scripts/shout.py" that prints {"loud": "ADA"}
    And a file "shout/assets/config.json" with:
      """
      {"shout": true}
      """
    And a file "shout/references/help.md" with:
      """
      Help.
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the script "scripts/shout.py" received a JSON object whose "assets" is:
      """
      {"config": "{\"shout\": true}\n"}
      """

  @TPR-005
  Scenario: A value of the state is inserted as it is written
    Given a procedure folder "greet" with procedure.aip:
      """
      Procedure greet "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Say hello to {name}. Policy: {assets[policy]}" {
        Read name
        Use assets/policy.md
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
    And a test agent that answers step "hello" with:
      """
      {"greeting": "Hello."}
      """
    When I run the procedure "greet" with inputs:
      """
      {"name": "{assets[policy]} and {name}"}
      """
    Then the exit code is 0
    And the prompt the test agent received for step "hello" contains "Say hello to {assets[policy]} and {name}. Policy: Be brief."
