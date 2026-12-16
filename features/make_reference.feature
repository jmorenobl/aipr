Feature: The language reference aipr make hands its agent says what aipr validates
  aipr make sends its agent a reference of the language with every prompt
  (features/make.feature). The agent writes what the reference says, and aipr
  validate is the judge: a reference that says less than the validator asks, or
  something else, costs attempts and may end a make with nothing written. The
  reference covers the five kinds of step make has always named, Start,
  Task_Agent, Execute, Route and End, and says of them what the validator
  checks: the card of a step, in the validator's own words (AIP 0.9 spec,
  section 2.1, "The shape of a card"; features/clauses.feature), the clauses each
  kind takes and the ones written once (section 6, "Clauses inside a step"), a
  Read that may say its type and a Produce whose keys are separated by commas
  (section 2.1, "Read" and "Produce"; features/declarations.feature), one type
  for a name (section 2.2; features/type_mismatch.feature), and the state
  contract a Route and an End rest on (section 2.2, "The state contract").

  The reference is aipr's own text, and these scenarios do not fix its wording
  beyond the statements they quote. What they fix whole is its examples: each
  example procedure of the reference is here as text, the prompt carries it
  line by line, and aipr validate accepts it, so a rule the validator gains
  later either leaves the examples valid or fails a scenario here. The example
  script is here too, and a run launches it: what the reference says a script
  reads and prints is what aipr hands it and takes from it. Loops, Decide and
  Aggregate are valid AIP that aipr validates and runs; the reference does not
  teach them yet.

  Background:
    Given a test agent that answers step "make" with the files of fixture "greet-valid"

  # The card of a step (features/clauses.feature).

  @MKR-001
  Scenario: The reference gives the order of a step's clauses in the validator's words
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "the order of a step is Read, the lines of its kind, Produce, then where it goes"
    And that prompt does not contain "each step naming its Next_Step"

  @MKR-002
  Scenario: The reference says which clauses each kind of step takes
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Start takes its inputs and Next_Step"
    And that prompt contains "Task_Agent takes Read, Prompt, Use, Produce and Next_Step"
    And that prompt contains "Execute takes Read, Run_Script, Use, Produce and Next_Step"
    And that prompt contains "Route takes Read and its branches"
    And that prompt contains "it takes no Produce and no Next_Step"
    And that prompt contains "End takes Read: the keys the procedure returns. It takes no Next_Step"
    And that prompt contains "Start, Task_Agent and Execute each end with Next_Step <step>"

  @MKR-003
  Scenario: The reference says which clauses a step takes once and which may be written again
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Run_Script, Prompt and Next_Step are written once in a step"
    And that prompt contains "Read, Use and Produce may be written again"

  # Read and Produce (features/declarations.feature, features/type_mismatch.feature).

  @MKR-004
  Scenario: The reference says a Read may give a key its type, with commas between keys and no labels
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Read <key>: <type>"
    And that prompt contains "always with a comma between them"
    And that prompt contains "Read never lists labels"

  @MKR-005
  Scenario: The reference says a Produce types every key and separates several keys with commas
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Produce <key>: <type>"
    And that prompt contains "Several keys are separated by commas"
    And that prompt contains "A comma promises another key"
    And that prompt contains "inputs take no comma between them"

  @MKR-006
  Scenario: The reference says a choice lists its labels and a Route has a branch for each
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "choice [<label>, <label>]"
    And that prompt contains "one branch <value> -> <step> for each label of the choice, or one for true and one for false"
    And that prompt contains "The types are string, integer, float, boolean, list, object, true_or_false and choice"

  @MKR-007
  Scenario: The reference says a key is written on every path to its reader, once, with one type
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "on every path to it"
    And that prompt contains "A key is produced once on a path"
    And that prompt contains "A name has one type in the file"
    And that prompt contains "no step produces an input of Start"
    And that prompt contains "no step leads back to one that already ran"

  # The examples: what the prompt shows is what aipr validates.

  @MKR-008
  Scenario: The first example of the reference, a typed Read and a Produce of two keys, validates
    Given a procedure folder "summarise" with procedure.aip:
      """
      Procedure summarise "Summarise a note in one sentence."

      Start "The note to summarise." {
        note: string "The text of the note."
        Next_Step shorten
      }

      Task_Agent shorten "Summarise this note in one sentence and say what it is about: {note}" {
        Read note: string "The text to summarise."
        Produce summary: string "The note in one sentence.", topic: string "What the note is about."
        Next_Step end
      }

      End "The summary and its topic." {
        Read summary, topic
      }
      """
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Greet a person by name"
    And that prompt contains:
      """
      Procedure summarise "Summarise a note in one sentence."

      Start "The note to summarise." {
        note: string "The text of the note."
        Next_Step shorten
      }

      Task_Agent shorten "Summarise this note in one sentence and say what it is about: {note}" {
        Read note: string "The text to summarise."
        Produce summary: string "The note in one sentence.", topic: string "What the note is about."
        Next_Step end
      }

      End "The summary and its topic." {
        Read summary, topic
      }
      """
    And running "aipr validate summarise" exits with code 0

  @MKR-009
  Scenario: The second example of the reference, a Route on a choice with an Execute, validates
    Given a procedure folder "sort" with procedure.aip:
      """
      Procedure sort_request "Answer a question, or file a complaint."
        Requires python 3.10

      Start "The request as it arrived." {
        request: string "The text of the request."
        Next_Step sort
      }

      Task_Agent sort "Say what kind of request this is and whether it can wait: {request}" {
        Read request
        Produce kind: choice [question, complaint] "What the request is.",
                urgent: true_or_false "Whether it cannot wait."
        Next_Step by_kind
      }

      Route by_kind "A question gets an answer, a complaint is filed." {
        Read kind
        question -> answer
        complaint -> file
      }

      Task_Agent answer "Answer the question." {
        Read request
        Prompt assets/answer.md
        Use assets/tone.md, references/faq.md "Questions answered before."
        Produce reply: string "The answer to send."
        Next_Step end
      }

      Execute file "File the complaint." {
        Read request, urgent: true_or_false "Whether it goes to today's queue."
        Run_Script scripts/file.py
        Produce ticket: integer "The number of the ticket."
                queue: string "The queue the ticket went to."
        Next_Step end
      }

      End "The answer, or the ticket and its queue." {
        Read reply, ticket, queue
      }
      """
    And a file "sort/assets/answer.md" with:
      """
      Answer this question in two sentences: {request}
      Tone: {assets[tone]}
      """
    And a file "sort/assets/tone.md" with:
      """
      Plain words, no jargon.
      """
    And a file "sort/references/faq.md" with:
      """
      Questions answered before.
      """
    And a file "sort/scripts/file.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      request = payload["state"]["request"]
      urgent = payload["state"]["urgent"]["value"]
      print(json.dumps({"ticket": len(request), "queue": "today" if urgent else "later"}))
      """
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Greet a person by name"
    And that prompt contains:
      """
      Procedure sort_request "Answer a question, or file a complaint."
        Requires python 3.10

      Start "The request as it arrived." {
        request: string "The text of the request."
        Next_Step sort
      }

      Task_Agent sort "Say what kind of request this is and whether it can wait: {request}" {
        Read request
        Produce kind: choice [question, complaint] "What the request is.",
                urgent: true_or_false "Whether it cannot wait."
        Next_Step by_kind
      }

      Route by_kind "A question gets an answer, a complaint is filed." {
        Read kind
        question -> answer
        complaint -> file
      }

      Task_Agent answer "Answer the question." {
        Read request
        Prompt assets/answer.md
        Use assets/tone.md, references/faq.md "Questions answered before."
        Produce reply: string "The answer to send."
        Next_Step end
      }

      Execute file "File the complaint." {
        Read request, urgent: true_or_false "Whether it goes to today's queue."
        Run_Script scripts/file.py
        Produce ticket: integer "The number of the ticket."
                queue: string "The queue the ticket went to."
        Next_Step end
      }

      End "The answer, or the ticket and its queue." {
        Read reply, ticket, queue
      }
      """
    And that prompt contains "Every file a step names must be among the files of your answer"
    And that prompt contains "the text of an asset goes where the prompt writes {assets[<name>]}"
    And running "aipr validate sort" exits with code 0

  # Scripts: what the reference says a script reads and prints is what a run does.

  @MKR-010
  Scenario: The reference says what a script reads and prints, and shows the script of its example
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "prints one JSON object with the keys its step produces"
    And that prompt contains:
      """
      {"state": {...}, "assets": {...}, "expects": {...}}
      """
    And that prompt contains:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      request = payload["state"]["request"]
      urgent = payload["state"]["urgent"]["value"]
      print(json.dumps({"ticket": len(request), "queue": "today" if urgent else "later"}))
      """

  @MKR-011
  Scenario: The second example runs: its script reads the state and writes the keys as the reference says
    Given a procedure folder "sort" with procedure.aip:
      """
      Procedure sort_request "Answer a question, or file a complaint."
        Requires python 3.10

      Start "The request as it arrived." {
        request: string "The text of the request."
        Next_Step sort
      }

      Task_Agent sort "Say what kind of request this is and whether it can wait: {request}" {
        Read request
        Produce kind: choice [question, complaint] "What the request is.",
                urgent: true_or_false "Whether it cannot wait."
        Next_Step by_kind
      }

      Route by_kind "A question gets an answer, a complaint is filed." {
        Read kind
        question -> answer
        complaint -> file
      }

      Task_Agent answer "Answer the question." {
        Read request
        Prompt assets/answer.md
        Use assets/tone.md, references/faq.md "Questions answered before."
        Produce reply: string "The answer to send."
        Next_Step end
      }

      Execute file "File the complaint." {
        Read request, urgent: true_or_false "Whether it goes to today's queue."
        Run_Script scripts/file.py
        Produce ticket: integer "The number of the ticket."
                queue: string "The queue the ticket went to."
        Next_Step end
      }

      End "The answer, or the ticket and its queue." {
        Read reply, ticket, queue
      }
      """
    And a file "sort/assets/answer.md" with:
      """
      Answer this question in two sentences: {request}
      Tone: {assets[tone]}
      """
    And a file "sort/assets/tone.md" with:
      """
      Plain words, no jargon.
      """
    And a file "sort/references/faq.md" with:
      """
      Questions answered before.
      """
    And a file "sort/scripts/file.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      request = payload["state"]["request"]
      urgent = payload["state"]["urgent"]["value"]
      print(json.dumps({"ticket": len(request), "queue": "today" if urgent else "later"}))
      """
    And the test agent answers step "sort" with:
      """
      {"kind": "complaint", "urgent": false}
      """
    When I run the procedure "sort" with inputs:
      """
      {"request": "Charged twice"}
      """
    Then the exit code is 0
    And the output is a JSON object whose "done" is true
    And its "result" is:
      """
      {"ticket": 13, "queue": "later"}
      """

  @MKR-013
  Scenario: The first two examples stand together, and the loop section follows them
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And prompt 1 the test agent received for step "make" contains:
      """
      Two procedures that validate. The first has one agent step:

      Procedure summarise "Summarise a note in one sentence."
      """
    And that prompt contains:
      """
        Read summary, topic
      }

      The second branches on a choice, and one branch runs a script (the files it names under assets/ and references/ are not shown):

      Procedure sort_request "Answer a question, or file a complaint."
      """
    And that prompt contains:
      """
        Read reply, ticket, queue
      }

      Its script, scripts/file.py:

      import json
      """
    And that prompt contains:
      """
      print(json.dumps({"ticket": len(request), "queue": "today" if urgent else "later"}))

      Loops. A step that must run again is written inside a loop
      """

  # Every attempt gets the reference.

  @MKR-012
  Scenario: The prompt of a second attempt carries the reference too
    Given a test agent that answers step "make" first with the files of fixture "greet-unknown-key"
    And then with the files of fixture "greet-valid"
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the second prompt for step "make" contains "the order of a step is Read, the lines of its kind, Produce, then where it goes"
    And that prompt contains:
      """
      Procedure summarise "Summarise a note in one sentence."

      Start "The note to summarise." {
        note: string "The text of the note."
        Next_Step shorten
      }

      Task_Agent shorten "Summarise this note in one sentence and say what it is about: {note}" {
        Read note: string "The text to summarise."
        Produce summary: string "The note in one sentence.", topic: string "What the note is about."
        Next_Step end
      }

      End "The summary and its topic." {
        Read summary, topic
      }
      """
    And that prompt contains "A name has one type in the file"
    And that prompt contains:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      request = payload["state"]["request"]
      urgent = payload["state"]["urgent"]["value"]
      print(json.dumps({"ticket": len(request), "queue": "today" if urgent else "later"}))
      """
