Feature: A run checks what Start is given and what every step reads
  Start: the client supplies the inputs and the runtime checks them against
  the declared types (AIP 0.9 runtime.md, "Steps"). aipr refuses the inputs
  before any step runs, as it refuses a missing input: exit code 3 and no run
  file. "missing input: <keys>" comes first; then "unknown input: <keys>"
  for keys Start does not declare, since the state is the declared keys and
  nothing else (spec section 2.3; runtime.md, "Pauses": answers are "as
  strict as inputs", and a key that was not asked for is refused); then "invalid
  input: <key>: <value> is not of type <type>" (or the labels line of a choice
  or a score) for the first input, in the order Start declares them, that does
  not fit. The types are section 6's: string; integer (a whole number, never
  true or false); float and number (any number, never true or false); boolean;
  list and array; object; true_or_false, choice and score, each as the bare
  value or as {"value": ...} with nothing else on it, and kept in the state
  as an answer object, like every answer (section 2.4).
  A step sees only the keys its Read names, with the declared types checked
  before it runs (runtime.md, "The state"). The state contract (spec section
  2.2) makes every key a step reads exist on every path, with three holes a
  run can still fall into: a key only the body of a fold writes (the Into
  list of a For nested in it included), when the list is empty; a field an
  answer does not carry (the confidence of an agent's answer, or of a script's
  written without one, section 2.4); and the item of a list, which has no declared
  type until a typed Read gives it one. In all three the step fails before it
  runs, with invalid_input (the reference runtime's name: runtime.md names no
  code for it) and exit code 2: "<path> is not in the state" for
  the first read, in the order written, that the state does not hold, else
  "<key>: <value> is not of type <type>" for the first typed Read that does not
  fit. The agent is not asked and the script is not launched, so the failed
  line of the trace says attempts=0. A Route, a Decide and an Aggregate are no
  exception: a Route whose key is not in the state fails the same way, not for
  a missing branch. End is: it leaves
  out what the path taken did not produce (runtime.md, "Steps", End).

  Background:
    Given a procedure folder "intake" with procedure.aip:
      """
      Procedure intake "File a request."

      Start "The request." {
        title: string "Its title."
        amount: integer "How many."
        ratio: float "A ratio."
        urgent: boolean "Whether it is urgent."
        tags: list "Its tags."
        owner: object "Who owns it."
        approved: true_or_false "Whether it is approved."
        tone: choice [angry, calm] "How it sounds."
        level: score [low, high] "How much it matters."
        Next_Step file
      }

      Task_Agent file "File the request {title}." {
        Read title, approved, tone.value
        Produce ticket: string "The ticket."
        Next_Step end
      }

      End "The ticket." {
        Read ticket
      }
      """
    And a test agent that always answers step "file" with:
      """
      {"ticket": "T-1"}
      """

  @RDF-001
  Scenario: Inputs of the declared types start the run: a whole number is a float, and an answer given bare or as its object is kept as an answer object
    Given I have run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 2, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": {"value": true}, "tone": "calm", "level": "high"}
      """
    When I get the JSON trace of that run
    Then the output is a JSON object whose "status" is "done"
    And its "state" is:
      """
      {"title": "Refund", "amount": 2, "ratio": 2, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": {"value": true}, "tone": {"value": "calm"}, "level": {"value": "high"}, "ticket": "T-1"}
      """
    And prompt 1 the test agent received for step "file" contains:
      """
      State: {"approved": {"value": true}, "title": "Refund", "value": "calm"}
      """

  @RDF-002
  Scenario: A number where Start declares a string is refused before any step runs
    When I run the procedure "intake" with inputs:
      """
      {"title": 5, "amount": 2, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: title: 5 is not of type string"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-003
  Scenario: true given as an integer input is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": true, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: amount: True is not of type integer"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-004
  Scenario: A text given as a float input is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": "half", "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: ratio: 'half' is not of type float"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-005
  Scenario: A text given as a boolean input is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 0.5, "urgent": "yes", "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: urgent: 'yes' is not of type boolean"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-006
  Scenario: A text given as a list input is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 0.5, "urgent": false, "tags": "billing", "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: tags: 'billing' is not of type list"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-007
  Scenario: A list given as an object input is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": ["Ada"], "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: owner: ['Ada'] is not of type object"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-008
  Scenario: A text given as a true_or_false input is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": "yes", "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: approved: 'yes' is not of type true_or_false"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-009
  Scenario: A choice input outside its labels is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "furious", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: tone: 'furious' is not one of the labels ['angry', 'calm']"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-010
  Scenario: A score input given as an answer object is judged by its value
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": {"value": "top"}}
      """
    Then the exit code is 3
    And the output contains "invalid input: level: 'top' is not one of the labels ['low', 'high']"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-011
  Scenario: With two inputs of another type the first one Start declares is named, in whatever order they are given
    When I run the procedure "intake" with inputs:
      """
      {"level": "high", "tone": "calm", "approved": true, "owner": {"name": "Ada"}, "tags": ["billing"], "urgent": false, "ratio": 0.5, "amount": "two", "title": 5}
      """
    Then the exit code is 3
    And the output contains "invalid input: title: 5 is not of type string"
    And the output does not contain "amount"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-012
  Scenario: An input Start does not declare is refused before any type is looked at: the state holds only declared keys
    When I run the procedure "intake" with inputs:
      """
      {"title": 5, "amount": 2, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high", "ticket": "T-0", "note": "rush"}
      """
    Then the exit code is 3
    And the output contains "unknown input: ticket, note"
    And the output does not contain "invalid input"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-013
  Scenario: An answer given as an input carries its value and nothing else
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": {"value": "calm", "confidence": 0.9}, "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: tone: unexpected field 'confidence'"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-014
  Scenario: A step that reads a key only the body of a fold over an empty list would have written fails before the agent is asked
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Summarise every note, then act on the last summary."

      Start "The notes." {
        notes: list "The notes."
        Next_Step each_note
      }

      Loop each_note Over notes As note, At_Most 3 {
        Task_Agent summarise "Summarise this note: {note}" {
          Read note
          Produce summary: string "The summary.", urgent: true_or_false "Whether it is urgent."
          Continue
        }

        Next_Step send
      }

      Task_Agent send "Send the last summary." {
        Read summary, urgent
        Produce receipt: string "The receipt."
        Next_Step end
      }

      End "What was done." {
        Read receipt, summary
      }
      """
    When I run the procedure "digest" with inputs:
      """
      {"notes": []}
      """
    Then the exit code is 2
    And the output is a JSON object whose "done" is false
    And its "failed_step" is "send"
    And its "code" is "invalid_input"
    And its "reason" is "summary is not in the state"
    And the test agent was never called
    When I trace that run
    Then the output contains these lines, one after another:
      """
      each_note loop ok iterations=0 reason=items
      send agent failed attempts=0
      """
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "invalid_input", "step": "send", "message": "summary is not in the state"}
      """

  @RDF-015
  Scenario: The same procedure over a list with one note hands the step what the pass wrote
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Summarise every note, then act on the last summary."

      Start "The notes." {
        notes: list "The notes."
        Next_Step each_note
      }

      Loop each_note Over notes As note, At_Most 3 {
        Task_Agent summarise "Summarise this note: {note}" {
          Read note
          Produce summary: string "The summary.", urgent: true_or_false "Whether it is urgent."
          Continue
        }

        Next_Step send
      }

      Task_Agent send "Send the last summary." {
        Read summary, urgent
        Produce receipt: string "The receipt."
        Next_Step end
      }

      End "What was done." {
        Read receipt, summary
      }
      """
    And a test agent that answers step "summarise" with:
      """
      {"summary": "Short.", "urgent": false}
      """
    And a test agent that answers step "send" with:
      """
      {"receipt": "R-1"}
      """
    When I run the procedure "digest" with inputs:
      """
      {"notes": ["A long note."]}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "send" contains:
      """
      State: {"summary": "Short.", "urgent": {"value": false}}
      """
    And its "result" is:
      """
      {"receipt": "R-1", "summary": "Short."}
      """

  @RDF-016
  Scenario: An Execute whose second Read finds no key fails before its script is launched
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Summarise every note, then act on the last summary."
        Requires python 3.10

      Start "The notes." {
        notes: list "The notes."
        Next_Step each_note
      }

      Loop each_note Over notes As note, At_Most 3 {
        Task_Agent summarise "Summarise this note: {note}" {
          Read note
          Produce summary: string "The summary.", urgent: true_or_false "Whether it is urgent."
          Continue
        }

        Next_Step file
      }

      Execute file "File the last summary." {
        Read notes, summary
        Run_Script scripts/file.py
        Produce receipt: string "The receipt."
        Next_Step end
      }

      End "What was done." {
        Read receipt, summary
      }
      """
    And the procedure "digest" has a script "scripts/file.py" that exits with code 1
    When I run the procedure "digest" with inputs:
      """
      {"notes": []}
      """
    Then the exit code is 2
    And its "failed_step" is "file"
    And its "code" is "invalid_input"
    And its "reason" is "summary is not in the state"

  @RDF-017
  Scenario: A Route with no answer to read fails for the missing key, not for a missing branch
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Summarise every note, then act on the last summary."

      Start "The notes." {
        notes: list "The notes."
        Next_Step each_note
      }

      Loop each_note Over notes As note, At_Most 3 {
        Task_Agent summarise "Summarise this note: {note}" {
          Read note
          Produce summary: string "The summary.", urgent: true_or_false "Whether it is urgent."
          Continue
        }

        Next_Step by_urgency
      }

      Route On by_urgency "Page someone if the last note was urgent." {
        Read urgent
        true  -> page
        false -> end
      }

      Task_Agent page "Page the person on call." {
        Read notes
        Produce receipt: string "The receipt."
        Next_Step end
      }

      End "What was done." {
        Read receipt
      }
      """
    When I run the procedure "digest" with inputs:
      """
      {"notes": []}
      """
    Then the exit code is 2
    And its "failed_step" is "by_urgency"
    And its "code" is "invalid_input"
    And its "reason" is "urgent is not in the state"
    When I trace that run
    Then the output contains the line "by_urgency route failed attempts=0"

  @RDF-018
  Scenario: End leaves out a key the run did not produce and the run ends well
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Summarise every note, then act on the last summary."

      Start "The notes." {
        notes: list "The notes."
        Next_Step each_note
      }

      Loop each_note Over notes As note, At_Most 3 {
        Task_Agent summarise "Summarise this note: {note}" {
          Read note
          Produce summary: string "The summary.", urgent: true_or_false "Whether it is urgent."
          Continue
        }

        Next_Step close
      }

      Task_Agent close "Close the batch of notes." {
        Read notes
        Produce receipt: string "The receipt."
        Next_Step end
      }

      End "What was done." {
        Read receipt, summary
      }
      """
    And a test agent that answers step "close" with:
      """
      {"receipt": "R-0"}
      """
    When I run the procedure "digest" with inputs:
      """
      {"notes": []}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"receipt": "R-0"}
      """

  @RDF-019
  Scenario: A field an agent's answer does not carry is not in the state
    Given a procedure folder "weigh" with procedure.aip:
      """
      Procedure weigh "Classify a message and weigh how sure the answer is."
        Requires python 3.10

      Start "The message." {
        message: string "The message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of {message}." {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step weigh
      }

      Execute weigh "Weigh the confidence of the tone." {
        Read tone.confidence
        Run_Script scripts/weigh.py
        Produce weight: number "The weight."
        Next_Step end
      }

      End "The tone and its weight." {
        Read tone, weight
      }
      """
    And the procedure "weigh" has a script "scripts/weigh.py" that prints {"weight": 1}
    And a test agent that answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I run the procedure "weigh" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 2
    And its "failed_step" is "weigh"
    And its "code" is "invalid_input"
    And its "reason" is "tone.confidence is not in the state"
    When I get the JSON trace of that run
    Then its "state" is:
      """
      {"message": "Charged twice!", "tone": {"value": "angry"}}
      """

  @RDF-020
  Scenario: A typed Read on the item of a list fails the pass whose item has another type
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to every ticket of a queue."

      Start "The queue." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket: string "The text of the ticket."
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    And a test agent that always answers step "draft" with:
      """
      {"reply": "On it."}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["Where is my order?", 7]}
      """
    Then the exit code is 2
    And its "failed_step" is "draft"
    And its "code" is "invalid_input"
    And its "reason" is "ticket: 7 is not of type string"
    And the test agent was called 1 times for step "draft"
    When I trace that run
    Then the output contains these lines, one after another:
      """
      draft agent ok attempts=1 pass=1
      draft agent failed attempts=0 pass=2
      """

  @RDF-021
  Scenario: A typed Read of an answer is judged by the answer's value, whole or by its field, and a choice needs no labels there
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Check a draft with a script and say what was found."
        Requires python 3.10

      Start "The draft." {
        draft: string "The draft."
        Next_Step check
      }

      Execute check "Check the draft." {
        Read draft
        Run_Script scripts/check.py
        Produce passed: true_or_false "Whether the draft passes."
        Produce severity: choice [low, high] "How serious its problems are."
        Next_Step report
      }

      Task_Agent report "Report on the draft." {
        Read passed: true_or_false "Whether it passed.", severity: choice "How serious.", passed.value: boolean "The bare verdict."
        Produce note: string "The report."
        Next_Step end
      }

      End "The report." {
        Read note
      }
      """
    And the procedure "review" has a script "scripts/check.py" that prints {"passed": true, "severity": {"value": "low", "confidence": 0.9}}
    And a test agent that answers step "report" with:
      """
      {"note": "It passed."}
      """
    When I run the procedure "review" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And prompt 1 the test agent received for step "report" contains:
      """
      State: {"passed": {"value": true}, "severity": {"confidence": 0.9, "value": "low"}, "value": true}
      """

  @RDF-022
  Scenario: An item that is not a list fails the run at the loop that goes over it, with invalid_input and no step
    Given a procedure folder "split" with procedure.aip:
      """
      Procedure split "Reply to every ticket of every queue, one queue after another."

      Start "The queues." {
        queues: list "The queues, each a list of tickets."
        Next_Step every
      }

      Loop every Over queues As queue, At_Most 3 {
        Loop each Over queue As ticket, At_Most 2 {
          Task_Agent draft "Reply to this ticket: {ticket}" {
            Read ticket
            Produce reply: string "The reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The last reply." {
        Read reply
      }
      """
    When I run the procedure "split" with inputs:
      """
      {"queues": ["one"]}
      """
    Then the exit code is 2
    And its "failed_step" is "each"
    And its "code" is "invalid_input"
    When I get the JSON trace of that run
    Then its "failure" is:
      """
      {"code": "invalid_input", "step": null, "message": "queue is not a list", "loop": "each"}
      """

  @RDF-023
  Scenario: A Decide whose Read finds no key fails before the decision model is asked
    Given a procedure folder "digest" with procedure.aip:
      """
      Procedure digest "Summarise every note, then judge the last summary."

      Start "The notes." {
        notes: list "The notes."
        Next_Step each_note
      }

      Loop each_note Over notes As note, At_Most 3 {
        Task_Agent summarise "Summarise this note: {note}" {
          Read note
          Produce summary: string "The summary."
          Continue
        }

        Next_Step judge
      }

      Decide judge "Judge the last summary." {
        Read summary
        Answer_Questions {
          urgent: true_or_false "Is it urgent?"
        }
        Produce verdict
        Next_Step end
      }

      End "The verdict." {
        Read verdict
      }
      """
    And the procedure "digest" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"urgent": {"type": "noul", "noul": 0.9}}}
      """
    When I run the procedure "digest" with inputs:
      """
      {"notes": []}
      """
    Then the exit code is 2
    And its "failed_step" is "judge"
    And its "code" is "invalid_input"
    And its "reason" is "summary is not in the state"
    And the test decision model received 0 requests
    When I trace that run
    Then the output contains the line "judge decide failed attempts=0"

  @RDF-024
  Scenario: A number with a fraction given as an integer input is refused
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2.5, "ratio": 0.5, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "invalid input: amount: 2.5 is not of type integer"
    And the test agent was never called
    And the runs folder holds 0 run files

  @RDF-025
  Scenario: Inputs with NaN are not a JSON object and are refused before any step runs
    When I run the procedure "intake" with inputs:
      """
      {"title": "Refund", "amount": 2, "ratio": NaN, "urgent": false, "tags": ["billing"], "owner": {"name": "Ada"}, "approved": true, "tone": "calm", "level": "high"}
      """
    Then the exit code is 3
    And the output contains "--inputs must be a JSON object"
    And the test agent was never called
    And the runs folder holds 0 run files
