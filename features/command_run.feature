Feature: A script launched through its Command
  Command "overrides how the script is launched" (AIP 0.9 spec, section 6,
  "Clauses inside a step", the Command row); the rest of an Execute is unchanged:
  Requires is checked before the first Execute of a run, the script receives one
  JSON object on stdin and prints its Produce keys, and it starts in the run's
  working directory (docs/language/runtime.md, "Steps", Execute). In aipr the
  words after the script are the script's arguments, each handed over as one
  word and never read by a shell. A script starts in the directory aipr was
  launched from, so a word that names a file of the procedure folder under
  assets/, references/ or scripts/ is handed over as the path of that file, the
  folder as aipr was given it and then the word; any other word is handed over
  as written. A Command is not a template: only
  prompts and questions interpolate (docs/language/limitations.md, "No
  expressions"). The run's record keeps the script and what it was given
  (runtime.md, "The record"), and with a Command also its words.

  @CMR-001
  Scenario: The words after the script reach it as its arguments, and stdin arrives as ever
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
        Command "python scripts/shout.py --times 2 'two words'"
        Produce loud: string "The name in capitals."
        Produce arguments: list "What the script was launched with."
        Next_Step end
      }

      End "Result." {
        Read loud, arguments
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import sys

      state = json.load(sys.stdin)["state"]
      print(json.dumps({"loud": state["name"].upper(), "arguments": sys.argv[1:]}))
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"loud": "ADA", "arguments": ["--times", "2", "two words"]}
      """

  @CMR-002
  Scenario: No shell reads the command: its signs are words like any other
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
        Command "python scripts/shout.py a; echo $HOME | cat > out.txt *"
        Produce loud: string "The name in capitals."
        Produce arguments: list "What the script was launched with."
        Next_Step end
      }

      End "Result." {
        Read loud, arguments
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import sys

      state = json.load(sys.stdin)["state"]
      print(json.dumps({"loud": state["name"].upper(), "arguments": sys.argv[1:]}))
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"loud": "ADA", "arguments": ["a;", "echo", "$HOME", "|", "cat", ">", "out.txt", "*"]}
      """

  @CMR-003
  Scenario: A word that names a file of the procedure folder is handed over as the path of that file from where aipr was launched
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
        Command "python scripts/shout.py assets/motto.txt"
        Produce loud: string "The name in capitals."
        Produce arguments: list "What the script was launched with."
        Next_Step end
      }

      End "Result." {
        Read loud, arguments
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import sys

      json.load(sys.stdin)
      with open(sys.argv[1], encoding="utf-8") as handle:
          print(json.dumps({"loud": handle.read().strip(), "arguments": sys.argv[1:]}))
      """
    And a file "shout/assets/motto.txt" with:
      """
      Louder.
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"loud": "Louder.", "arguments": ["shout/assets/motto.txt"]}
      """

  @CMR-004
  Scenario: A word that names no file under the three directories is handed over as written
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
        Command "python scripts/shout.py assets/missing.txt procedure.aip assets/../assets/motto.txt"
        Produce loud: string "The name in capitals."
        Produce arguments: list "What the script was launched with."
        Next_Step end
      }

      End "Result." {
        Read loud, arguments
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import sys

      state = json.load(sys.stdin)["state"]
      print(json.dumps({"loud": state["name"].upper(), "arguments": sys.argv[1:]}))
      """
    And a file "shout/assets/motto.txt" with:
      """
      Louder.
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"loud": "ADA", "arguments": ["assets/missing.txt", "procedure.aip", "assets/../assets/motto.txt"]}
      """

  @CMR-005
  Scenario: A Command is not a template: a brace in it is a brace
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
        Use assets/motto.txt
        Command "python scripts/shout.py {name} {assets[motto]}"
        Produce loud: string "The name in capitals."
        Produce arguments: list "What the script was launched with."
        Next_Step end
      }

      End "Result." {
        Read loud, arguments
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import sys

      state = json.load(sys.stdin)["state"]
      print(json.dumps({"loud": state["name"].upper(), "arguments": sys.argv[1:]}))
      """
    And a file "shout/assets/motto.txt" with:
      """
      Louder.
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"loud": "ADA", "arguments": ["{name}", "{assets[motto]}"]}
      """

  @CMR-006
  Scenario: Requires is still checked before a script with a Command runs
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Shout a name."
        Requires python 99

      Start "Input." {
        name: string "A name."
        Next_Step shout
      }

      Execute shout "Upper-case the name." {
        Read name
        Run_Script scripts/shout.py
        Command "python scripts/shout.py --times 2"
        Produce loud: string "The name in capitals."
        Next_Step end
      }

      End "Result." {
        Read loud
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import os
      import sys

      json.load(sys.stdin)
      os.makedirs("ran", exist_ok=True)
      print(json.dumps({"loud": "ADA"}))
      """
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 2
    And its "failed_step" is "shout"
    And the output contains "requires_unmet: this machine lacks what the procedure requires: interpreter python>=99 (found "
    And the folder "ran" does not exist

  @CMR-007
  Scenario: The trace entry of the step keeps the words of its Command, as written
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
        Command "python scripts/shout.py assets/motto.txt 'two words'"
        Produce loud: string "The name in capitals."
        Produce arguments: list "What the script was launched with."
        Next_Step end
      }

      End "Result." {
        Read loud, arguments
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import sys

      state = json.load(sys.stdin)["state"]
      print(json.dumps({"loud": state["name"].upper(), "arguments": sys.argv[1:]}))
      """
    And a file "shout/assets/motto.txt" with:
      """
      Louder.
      """
    And I have run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "shout" has "command":
      """
      ["python", "scripts/shout.py", "assets/motto.txt", "two words"]
      """
    And the trace entry of step "shout" has "script":
      """
      "scripts/shout.py"
      """

  @CMR-008
  Scenario: Without a Command the script is launched as ever and its trace entry has no command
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
        Produce loud: string "The name in capitals."
        Produce arguments: list "What the script was launched with."
        Next_Step end
      }

      End "Result." {
        Read loud, arguments
      }
      """
    And a file "shout/scripts/shout.py" with:
      """
      import json
      import sys

      state = json.load(sys.stdin)["state"]
      print(json.dumps({"loud": state["name"].upper(), "arguments": sys.argv[1:]}))
      """
    And I have run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the value at "result.arguments" has 0 items
    And the value at "trace.1.script" is "scripts/shout.py"
    And the value at "trace.1" has no key "command"
