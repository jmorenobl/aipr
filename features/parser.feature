Feature: Layout of procedure.aip
  Newlines carry no meaning in procedure.aip (AIP 0.9 spec, section 2.1, "Newlines
  carry no meaning"): a clause may wrap, a list may continue on the line after its
  comma, a description may sit on the line after the name it describes, several
  clauses or steps may share a line, and a comment may end any line. Every diagnostic
  is reported at the line of the first token of the clause aipr was reading, or at the
  token's own line when it opens no clause. A file that does not parse is a
  syntax_error whose message names what was expected (spec 2.2, table of codes); a
  string that is never closed is a syntax_error at the quote that opens it
  ("Strings"). A named string, <name> = "...", is written at top level only ("Names
  for long strings"), and the header ends where the first step, loop or named string
  begins ("Header").

  @PAR-001
  Scenario: A Read, a Produce and a Next_Step that wrap onto the next line read as if written on one
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read
          name
        Produce greeting:
          string "The greeting."
        Next_Step
          end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"greeting": "Hello, Ada."}
      """
    And prompt 1 the test agent received for step "hello" contains:
      """
      Greet Ada.
      State: {"name": "Ada"}
      Answer with one JSON object with these keys:
      - greeting: string The greeting.
      """

  @PAR-002
  Scenario: A description on the line after its name, and a brace on the line after the step header, are read as one header
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello
        "Greet someone."

      Start
        "Input."
      {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello
        "Greet {name}."
      {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End
        "The greeting."
      {
        Read greeting
      }
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Greet Ada."
      """

  @PAR-003
  Scenario: A whole step on one line, and two steps on one line, run as if laid out one clause per line
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."
      Start "Input."{name:string "A name." Next_Step hello}
      Task_Agent hello "Greet {name}." { Read name Produce greeting: string "The greeting." Next_Step end } End "The greeting." { Read greeting }
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    When I run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"greeting": "Hello, Ada."}
      """
    And prompt 1 the test agent received for step "hello" contains:
      """
      Greet Ada.
      State: {"name": "Ada"}
      Answer with one JSON object with these keys:
      - greeting: string The greeting.
      """

  @PAR-004
  Scenario: The keys of a Read, the labels of a choice and the items of a Use continue on the line after their comma
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The message."
        channel: string "Where it came from."
        Next_Step classify
      }

      Task_Agent classify "Classify the message." {
        Read message
          , channel
        Use assets/policy.md,
          references/terms.md "Refunds, in short.",
          references/help.md "Plan changes."
        Produce tone: choice [angry,
          calm] "The tone."
        Next_Step end
      }

      End "The tone." {
        Read tone
      }
      """
    And a file "triage/assets/policy.md" with:
      """
      Refund duplicates.
      """
    And a file "triage/references/terms.md" with:
      """
      Terms.
      """
    And a file "triage/references/help.md" with:
      """
      Help.
      """
    And the test agent answers step "classify" with:
      """
      {"tone": "calm"}
      """
    And I have run the procedure "triage" with inputs:
      """
      {"message": "Hi", "channel": "mail"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And prompt 1 the test agent received for step "classify" contains:
      """
      State: {"channel": "mail", "message": "Hi"}
      References, files to read only if the task calls for them:
      - triage/references/terms.md: Refunds, in short.
      - triage/references/help.md: Plan changes.
      Answer with one JSON object with these keys:
      - tone: choice one of ['angry', 'calm'] The tone.
      """
    And the trace entry of step "classify" has "references":
      """
      [{"path": "references/terms.md", "description": "Refunds, in short."}, {"path": "references/help.md", "description": "Plan changes."}]
      """

  @PAR-005
  Scenario: A Route written on one line, with a Confidence_Below that wraps, branches as if laid out one clause per line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry or unsure customers, reply to calm ones."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure the tone of the message." {
        Read message
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Escalate angry or unsure customers." { Read tone angry->escalate calm->reply
        Confidence_Below
          0.9
          -> escalate }

      Task_Agent escalate "Write a ticket for {message}." {
        Read message
        Produce ticket: string "The ticket."
        Next_Step end
      }

      Task_Agent reply "Reply to {message}." {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "A ticket or a reply." {
        Read ticket, reply
      }
      """
    And the procedure "triage" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "confidence": 0.5}}
    And the test agent answers step "escalate" with:
      """
      {"ticket": "T-1"}
      """
    And I have run the procedure "triage" with inputs:
      """
      {"message": "Hello"}
      """
    When I trace that run
    Then the exit code is 0
    And the output lists the steps "start, measure, by_tone, escalate, end" in that order

  @PAR-006
  Scenario: Questions and criteria of Answer_Questions written on one line or wrapped make the same request
    Given a procedure folder "classify" with procedure.aip:
      """
      Procedure classify "Classify a customer message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions { billing: true_or_false "Is it about a charge?" true: "It names a charge." tone:
            choice [angry, calm]
            "How does the customer sound?"
          angry:
            "Shouting." }
        Produce classification
        Next_Step end
      }

      End "The classification." {
        Read classification
      }
      """
    And the procedure "classify" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "angry", "probabilities": {"angry": 0.9, "calm": 0.1}, "confidence": 0.8}}}
      """
    When I run the procedure "classify" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And request 1 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {"message": "I was charged twice!"},
        "questions": {
          "billing": {"type": "noul", "instructions": "Is it about a charge?", "criteria": {"true": "It names a charge."}},
          "tone": {"type": "choice", "instructions": "How does the customer sound?", "criteria": {"angry": "Shouting.", "calm": "calm"}}
        }
      }
      """

  @PAR-007
  Scenario: An Aggregations block on one line, with a probability bar that wraps, aggregates as if laid out one per line
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure a draft and say what the measurement adds up to."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the draft."
        Next_Step summarize
      }

      Aggregate summarize "What the measurement adds up to." { Read tone Aggregations { calm: All tone == calm calm_sure: All tone == calm With
            Probability_Above
            0.7 } Produce summary Next_Step end }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"tone": {"value": "calm", "confidence": 0.6, "probabilities": {"angry": 0.4, "calm": 0.6}}}
    When I run the procedure "measured" with inputs:
      """
      {"draft": "Hello"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"summary": {"calm": {"value": true}, "calm_sure": {"value": false}}}
      """

  @PAR-008
  Scenario: Loop headers and a loop's exit line that wrap, with the brace on a line of its own, loop as if written on one line
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket, then review the replies until they pass."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each
        Over tickets
        As ticket,
        At_Most 3,
        Collect reply
        Into replies
      {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Continue
        }

        Next_Step
          review
      }

      Loop review
        Until passed,
        At_Most
        2
      {
        Task_Agent check "Check the tickets were answered: {tickets}" {
          Read tickets
          Produce passed: true_or_false "Whether every ticket was answered."
          Continue
        }

        Next_Step
          end
      }

      End "The replies." {
        Read replies
      }
      """
    And a test agent that answers step "draft" first with:
      """
      {"reply": "reply one"}
      """
    And then with:
      """
      {"reply": "reply two"}
      """
    And a test agent that answers step "check" first with:
      """
      {"passed": false}
      """
    And then with:
      """
      {"passed": true}
      """
    When I run the procedure "batch" with inputs:
      """
      {"tickets": ["ticket one", "ticket two"]}
      """
    Then the exit code is 0
    And the test agent was called 2 times for step "draft"
    And the test agent was called 2 times for step "check"
    And its "result" is:
      """
      {"replies": ["reply one", "reply two"]}
      """

  @PAR-009
  Scenario: A Requires whose interpreter and version sit on the lines below it is a Requires
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
        Requires
          python
          3.10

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
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA"}
    When I run the procedure "shout" with inputs:
      """
      {"name": "Ada"}
      """
    Then the exit code is 0
    And the output does not contain "missing_requires"
    And its "result" is:
      """
      {"shout": "ADA"}
      """

  @PAR-010
  Scenario: A comment may end any line, also inside a wrapped clause, and a # inside a string is text
    Given a procedure folder "hello" with procedure.aip:
      """
      # Greets whoever it is given.
      Procedure hello "Greet someone." # the "header; it's first

      Start "Input." { # the inputs
        name: string "A name." # who to greet
        Next_Step hello
      } # the end of Start

      Task_Agent hello "Greet {name}. # Not a comment." {
        Read name
        Produce greeting: # the key
          string # its type
          "The greeting." # its description
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      # the last line
      """
    And the test agent answers step "hello" with:
      """
      {"greeting": "Hello, Ada."}
      """
    And I have run the procedure "hello" with inputs:
      """
      {"name": "Ada"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "hello" has "prompt":
      """
      "Greet Ada. # Not a comment."
      """
    And prompt 1 the test agent received for step "hello" contains:
      """
      - greeting: string The greeting.
      """

  @PAR-045
  Scenario: A key named like a clause keyword is still a key, also in a Read that wraps
    Given a procedure folder "names" with procedure.aip:
      """
      Procedure names "Keys named like keywords."

      Start "Input." {
        task: string "A task."
        history: string "What happened before."
        output: string "Where to write."
        Next_Step plan
      }

      Task_Agent plan "Plan {task}." {
        Read task,
          history, output
        Produce next: string "The next move."
        Next_Step end
      }

      End "The plan." {
        Read next
      }
      """
    And the test agent answers step "plan" with:
      """
      {"next": "Ship it."}
      """
    When I run the procedure "names" with inputs:
      """
      {"task": "t", "history": "h", "output": "o"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"next": "Ship it."}
      """
    And prompt 1 the test agent received for step "plan" contains:
      """
      State: {"history": "h", "output": "o", "task": "t"}
      """

  @PAR-011
  Scenario: A wrapped Read of a key nothing produces is unknown_key at the line of the Read
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read
          name,
          nickname
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unknown_key: nickname is read in hello before any step produces it"

  @PAR-012
  Scenario: A wrapped Next_Step to a step that does not exist is unknown_step at the line of the Next_Step
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step
          farewell
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error unknown_step: farewell"

  @PAR-013
  Scenario: A diagnostic after a string that spans lines carries its own line
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}.\nKeep it short.
      Sign it.
      Thanks." {
        Read name, nickname
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error unknown_key: nickname is read in hello before any step produces it"

  @PAR-014
  Scenario: Two steps on one line, the second going to a step that does not exist, is unknown_step at that line
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." { name: string "A name." Next_Step hello } Task_Agent hello "Greet {name}." { Read name Produce greeting: string "The greeting." Next_Step farewell }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:3: error unknown_step: farewell"
    And the output does not contain "missing_end"

  @PAR-046
  Scenario: A diagnostic on a For header that wraps carries the line of the For
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each
        Over tickets
        As ticket,
        Collect reply
        Into replies
      {
        Task_Agent draft "Reply to this ticket: {ticket}" {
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
    And the output contains the line "procedure.aip:8: error missing_cap: a For needs At_Most to bound it"

  @PAR-047
  Scenario: A diagnostic on a Produce that wraps carries the line of the Produce
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce
          index:
          string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read index
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error reserved_key: index is produced in hello but the runtime keeps it"

  @PAR-027
  Scenario: A Use_When after a named string is a syntax_error that says it belongs in the header
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."
      greet_text = "Greet {name}."
        Use_When "Someone needs a greeting."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello greet_text {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:3: error syntax_error: 'Use_When' belongs in the header, before the first step: the header is the lines under 'Procedure <name>', and it ends at the first step, loop or named string"

  @PAR-028
  Scenario: A Requires after a named string is only the syntax_error that says it belongs in the header
    Given a procedure folder "shout" with procedure.aip:
      """
      Procedure shout "Upper-case a name."
      loud_text = "Upper-case the name."
        Requires python 3.10

      Start "Input." {
        name: string "A name."
        Next_Step loud
      }

      Execute loud loud_text {
        Read name
        Run_Script scripts/loud.py
        Produce shout: string "The name in capitals."
        Next_Step end
      }

      End "The shout." {
        Read shout
      }
      """
    And the procedure "shout" has a script "scripts/loud.py" that prints {"shout": "ADA"}
    When I run "aipr validate shout"
    Then the exit code is 1
    And the output contains the line "procedure.aip:3: error syntax_error: 'Requires' belongs in the header, before the first step: the header is the lines under 'Procedure <name>', and it ends at the first step, loop or named string"
    And the output does not contain "missing_requires"

  @PAR-029
  Scenario: A named string inside a step is a syntax_error at the line of its name
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        greet_text = "Greet {name}."
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: a named string is written at top level, not inside a step or a loop"
    And the output does not contain "expected"

  @PAR-030
  Scenario: A named string inside a loop body is a syntax_error at the line of its name
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        reply_text = "Reply to this ticket: {ticket}"

        Task_Agent draft reply_text {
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
    And the output contains the line "procedure.aip:9: error syntax_error: a named string is written at top level, not inside a step or a loop"
    And the output does not contain "expected"

  @PAR-031
  Scenario: The last string of the file left open is a syntax_error at the line of its opening quote
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting. {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:14: error syntax_error: unterminated string: this quote is never closed; an earlier string may lack its closing quote"
    And the output does not contain "unclosed_step"

  @PAR-032
  Scenario: A string that lacks its closing quote shifts the quotes after it, and the one diagnostic is at the last quote of the file
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name.
        Next_Step hello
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
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:14: error syntax_error: unterminated string: this quote is never closed; an earlier string may lack its closing quote"
    And the output does not contain "procedure.aip:4:"
    And the output does not contain "unknown_"
    And the output does not contain "missing_"
    And the output does not contain "expected"

  @PAR-033
  Scenario: A triple-quoted string left open is a syntax_error at the line of its opening quotes
    Given a procedure folder "hello" with procedure.aip:
      ```
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello """Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      ```
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error syntax_error: unterminated string: this quote is never closed; an earlier string may lack its closing quote"
    And the output does not contain "procedure.aip:14:"

  @PAR-034
  Scenario: A Read that ends in a comma is a syntax_error at the line of the Read
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name,
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error syntax_error: expected a key after ',', got 'Produce'"
    And the output does not contain "unknown_key"

  @PAR-035
  Scenario: A word that opens no clause after the keys of a Read is a syntax_error at its own line
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
          other
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a clause or '}', got 'other'"
    And the output does not contain "unknown_key"

  @PAR-036
  Scenario: A list of labels that ends in a comma is a syntax_error
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry,
          calm,] "The tone."
        Next_Step end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a label after ',', got ']'"

  @PAR-037
  Scenario: Two labels with no comma between them are a syntax_error
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message."

      Start "Input." {
        message: string "The message."
        Next_Step classify
      }

      Task_Agent classify "Classify {message}." {
        Read message
        Produce tone: choice [angry calm] "The tone."
        Next_Step end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected ',' or ']' after the label angry, got 'calm'"

  @PAR-038
  Scenario: A Use that ends in a comma is a syntax_error at the line of the Use
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Use assets/policy.md,
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    And a file "hello/assets/policy.md" with:
      """
      Be brief.
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a path after ',', got 'Produce'"
    And the output does not contain "missing_file"

  @PAR-039
  Scenario: A character that is not part of the language is a syntax_error at its line
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        nickname: string "A nickname."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name; nickname
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: unexpected character ';'"
    And the output does not contain "unknown_key"

  @PAR-040
  Scenario: A second string after a description is a syntax_error
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting." "Keep it short."
        Next_Step end
      }

      End "The greeting." {
        Read greeting
      }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error syntax_error: expected a clause or '}', got a string"

  @PAR-041
  Scenario: A file that ends inside a Read, after a comma, is a syntax_error that expects a key, not an unclosed step
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." {
        Read name
        Produce greeting: string "The greeting."
        Next_Step end
      }

      End "The greeting." {
        Read greeting,
          name,
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error syntax_error: expected a key after ',', got the end of the file"
    And the output does not contain "unclosed_step"

  @PAR-042
  Scenario: A step left open and followed by another step on the same line is unclosed_step at that line
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Start "Input." {
        name: string "A name."
        Next_Step hello
      }

      Task_Agent hello "Greet {name}." { Read name Produce greeting: string "The greeting." Next_Step end End "The greeting." { Read greeting }
      """
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:8: error unclosed_step: hello"
    And the output does not contain "missing_end"

  @PAR-043
  Scenario: A malformed line in an Aggregations block is a syntax_error that expects an aggregation
    Given a procedure folder "measured" with procedure.aip:
      """
      Procedure measured "Measure a draft and say what the measurement adds up to."
        Requires python 3.10

      Start "Input." {
        draft: string "A draft."
        Next_Step measure
      }

      Execute measure "Measure the draft." {
        Read draft
        Run_Script scripts/measure.py
        Produce tone: choice [angry, calm] "The tone of the draft."
        Next_Step summarize
      }

      Aggregate summarize "What the measurement adds up to." {
        Read tone
        Aggregations {
          calm All tone == calm
        }
        Produce summary
        Next_Step end
      }

      End "The summary." {
        Read summary
      }
      """
    And the procedure "measured" has a script "scripts/measure.py" that prints {"tone": "calm"}
    When I run "aipr validate measured"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error syntax_error: expected an aggregation or '}', got 'calm'"
    And the output does not contain "unknown_key"

  @PAR-044
  Scenario: A stray word between the header and the first step is a syntax_error
    Given a procedure folder "hello" with procedure.aip:
      """
      Procedure hello "Greet someone."

      Bogus

      Start "Input." {
        name: string "A name."
        Next_Step hello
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
    When I run "aipr validate hello"
    Then the exit code is 1
    And the output contains the line "procedure.aip:3: error syntax_error: expected a step, a loop or a named string, got 'Bogus'"
