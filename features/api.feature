Feature: Run a procedure from Python through aipr.api
  aipr.api is the public surface of the library: load a folder, get its graph and
  run it with the ports the caller gives. It prints nothing, parses no arguments and
  builds no adapter. A run that fails is a result; a call that could not start raises
  and leaves no run file.

  "Through the library" is a call to aipr.api with in-memory ports, never the CLI. The
  library agent gives its answers for a step in the order of the table, and repeats
  the last one.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a library agent that gives these answers:
      | step   | answer                                         |
      | triage | {"billing": true, "tone": "calm"}              |
      | reply  | {"reply": "The duplicate charge is refunded."} |

  @API-001
  Scenario: A run returns its result and keeps the run id it was given
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "done" and run id "case-1"
    And the library result holds "reply" with "The duplicate charge is refunded."
    And nothing was printed

  @API-002
  Scenario: A run that fails is a result with its code and its step, not an exception
    Given a library agent that gives these answers:
      | step   | answer                               |
      | triage | {"billing": "maybe", "tone": "calm"} |
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "failed" and run id "case-1"
    And the library failure has code "invalid_output" and step "triage"

  @API-003
  Scenario: A loop that fails names the loop, not a step
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Read some notes."

      Start "Input." {
        notes: list "The notes."
        Next_Step each
      }

      Loop each Over notes As note, At_Most 1 {
        Task_Agent read "Read this note: {note}" {
          Read note
          Produce summary: string "Its summary."
          Continue
        }

        Next_Step end
      }

      End "The output." {
        Read notes
      }
      """
    When I run "notes" through the library as run "case-1" with inputs:
      """
      {"notes": ["one", "two"]}
      """
    Then the library result has status "failed" and run id "case-1"
    And the library failure has code "loop_cap" and loop "each"

  @API-004
  Scenario: Inputs that do not fit Start are refused before the run starts
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {}
      """
    Then the library raises UsageError containing "missing input: message"
    And the library agent was not called
    And the library store holds no run

  @API-005
  Scenario: A run id that is not a plain name is refused
    When I run "billing-support-agent" through the library as run "../case" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises UsageError containing "invalid run id ../case: it must be a plain name"
    And the library agent was not called
    And the library store holds no run

  @API-006
  Scenario: Fewer than one attempt is refused
    When I run "billing-support-agent" through the library, with at most 0 attempts, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises UsageError containing "max_attempts must be at least 1"
    And the library agent was not called
    And the library store holds no run

  @API-007
  Scenario: A configured judge that the caller cannot build is refused, never skipped
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    When I run "billing-support-agent" through the library, without judges, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises UsageError containing "step reply has a judge"
    And the library agent was not called
    And the library store holds no run

  @API-008
  Scenario: A Decide step without a decision port is refused
    Given a procedure folder "tone" with procedure.aip:
      """
      Procedure tone "Judge a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Decide classify "Judge the message." {
        Read message
        Answer_Questions {
          angry: true_or_false "Is the customer angry?"
        }
        Produce verdict
        Next_Step end
      }

      End "The output." {
        Read verdict
      }
      """
    When I run "tone" through the library, without decisions, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises UsageError containing "step classify is a decision"
    And the library agent was not called
    And the library store holds no run

  @API-009
  Scenario: A folder that is not valid raises ProcedureError with its diagnostics as data
    Given a procedure folder "open" with procedure.aip:
      """
      Procedure open "Never ends."

      Start "Input." {
        message: string "A message."
        Next_Step nowhere
      }

      End "The output." {
        Read message
      }
      """
    When I load "open" through the library
    Then the library raises ProcedureError with these diagnostics:
      | severity | code         | file          | line | message |
      | error    | unknown_step | procedure.aip | 5    | nowhere |

  @API-010
  Scenario: A valid folder is loaded with its name, its version and its warnings
    Given a procedure folder "tone" with procedure.aip:
      """
      Procedure tone "Judge a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Decide classify "Judge the message." {
        Answer_Questions {
          angry: true_or_false "Is the customer angry?"
        }
        Produce verdict
        Next_Step end
      }

      End "The output." {
        Read verdict
      }
      """
    When I load "tone" through the library
    Then the loaded procedure is named "tone" and has a bundle id and no config id
    And the loaded procedure has these diagnostics:
      | severity | code                 | file          | line | message                                                                    |
      | warning  | decide_reads_nothing | procedure.aip | 8    | Decide classify has no Read, so the model judges nothing but its questions |

  @API-011
  Scenario: Two runs at the same time in two threads do not mix their states
    When I run "billing-support-agent" through the library in two threads with inputs:
      | run    | message             |
      | case-a | I was charged twice |
      | case-b | Where is my refund? |
    Then the run file of "case-a" has status "done"
    And the run file of "case-b" has status "done"
    And the state in the run file of "case-a" holds "message" with "I was charged twice"
    And the state in the run file of "case-b" holds "message" with "Where is my refund?"

  @API-012
  Scenario: The agent and the judge are told which step asks and which attempt it is
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    And a library judge that rejects the first answer with "too curt" and accepts the next
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library agent and judge were asked, in order:
      | run    | step   | attempt | role  |
      | case-1 | triage | 1       | agent |
      | case-1 | reply  | 1       | agent |
      | case-1 | reply  | 1       | judge |
      | case-1 | reply  | 2       | agent |
      | case-1 | reply  | 2       | judge |
    And the library result has status "done" and run id "case-1"

  @API-013
  Scenario: Inside a loop the agent is told the pass
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Improve a text twice."

      Start "Input." {
        text: string "A text."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Task_Agent improve "Improve this text: {text}" {
          Read text
          Produce better: string "The better text."
          Continue
        }

        Next_Step end
      }

      End "The output." {
        Read text
      }
      """
    And a library agent that gives these answers:
      | step    | answer                    |
      | improve | {"better": "Hello there"} |
    When I run "polish" through the library as run "case-1" with inputs:
      """
      {"text": "Hello"}
      """
    Then the requests of step "improve" had these passes, in order:
      | passes   |
      | rounds 1 |
      | rounds 2 |
    And the library result has status "done" and run id "case-1"

  @API-014
  Scenario: An agent that cannot open files gets the references by their path in the procedure
    When I run "billing-support-agent" through the library, with an empty reference root, as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the request of step "reply" has the reference "references/help.md"
    And the prompt of step "reply" has the line:
      """
      - references/help.md: Escalation contacts and plan matrix. Only for plan changes, currency issues, or charges older than 30 days.
      """

  @API-015
  Scenario: The run file says the version of its format
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the run file of "case-1" has "format_version" with 1

  @API-016
  Scenario: A run file that cannot be saved raises StoreError and stops the run
    Given the library store fails when step "triage" is saved
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises StoreError
    And the library agent was asked 1 time

  @API-017
  Scenario: An unexpected error of a port comes out as it is and the last save stands
    Given the library agent raises RuntimeError "socket closed" at step "reply"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises RuntimeError containing "socket closed"
    And the run file of "case-1" has status "running"
    And the steps in the run file of "case-1" are "start, triage, by_tone"

  @API-018
  Scenario: The inputs Start declares are data the caller can check before a run
    Given a procedure folder "sorter" with procedure.aip:
      """
      Procedure sorter "Sort a note."

      Start "Input." {
        note: string "The note to sort."
        urgency: choice [low, high] "How soon it is needed."
        tags: list "Its tags."
        Next_Step sort
      }

      Task_Agent sort "Sort this note: {note}" {
        Read note, urgency, tags
        Produce drawer: string "Where it goes."
        Next_Step end
      }

      End "The output." {
        Read drawer
      }
      """
    When I load "sorter" through the library
    Then the loaded procedure declares these inputs, in order:
      | name    | type   | labels    | description            |
      | note    | string |           | The note to sort.      |
      | urgency | choice | low, high | How soon it is needed. |
      | tags    | list   |           | Its tags.              |

  @API-019
  Scenario: A judge that judge_for cannot give is refused, never skipped
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    And a library judge_for that gives no judge
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises UsageError containing "step reply has a judge and judge_for gave none"
    And the library agent was not called
    And the library store holds no run

  @API-020
  Scenario: An error of the script port in a check is not the agent's
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      checks = ["scripts/polite.py"]
      """
    And a file "billing-support-agent/scripts/polite.py" with:
      """
      print("ok")
      """
    And the library script "scripts/polite.py" raises AgentUnavailableError "sandbox gone"
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises AgentUnavailableError containing "sandbox gone"
    And the run file of "case-1" has status "running"
    And the steps in the run file of "case-1" are "start, triage, by_tone"

  @API-021
  Scenario: An answer nested too deep to read is a bad answer
    Given the library agent first answers step "triage" with 200000 opening brackets
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "done" and run id "case-1"
    And attempt 1 of step "triage" in the run file of "case-1" has "gate" with "type"
    And attempt 2 of step "triage" in the run file of "case-1" has no "gate"

  @API-022
  Scenario: Inputs that are not JSON are refused before the run starts
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Read some notes."

      Start "Input." {
        notes: list "The notes."
        Next_Step read
      }

      Task_Agent read "Read these notes: {notes}" {
        Read notes
        Produce summary: string "Their summary."
        Next_Step end
      }

      End "The output." {
        Read summary
      }
      """
    And a library agent that gives these answers:
      | step | answer                 |
      | read | {"summary": "Nothing"} |
    When I run "notes" through the library as run "case-1" with inputs:
      """
      {"notes": [NaN]}
      """
    Then the library raises UsageError containing "input notes is not JSON"
    And the library agent was not called
    And the library store holds no run

  @API-023
  Scenario: A Decide step runs with the caller's decision port
    Given a procedure folder "tone" with procedure.aip:
      """
      Procedure tone "Judge a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Decide classify "Judge the message." {
        Read message
        Answer_Questions {
          angry: true_or_false "Is the customer angry?"
        }
        Produce verdict
        Next_Step end
      }

      End "The output." {
        Read verdict
      }
      """
    And the procedure "tone" has aipr.toml:
      """
      decision_model = {url = "http://model.test/decide", model = "d3"}
      """
    And a library decision port that answers:
      """
      {"model": "d3", "answers": {"angry": {"type": "noul", "noul": 0.9}}}
      """
    When I run "tone" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "done" and run id "case-1"
    And the library result holds "verdict":
      """
      {"angry": {"value": true, "confidence": 0.8, "noul": 0.9}}
      """
    And the library decision port was asked 1 time, at "http://model.test/decide"
    And the library decision port was sent model "d3" and state:
      """
      {"message": "I was charged twice"}
      """

  @API-024
  Scenario: An answer nested too deep to keep is a bad answer
    Given the library agent first answers step "triage" with an extra key nested 2000 deep
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "done" and run id "case-1"
    And attempt 1 of step "triage" in the run file of "case-1" has "gate" with "type"
    And attempt 2 of step "triage" in the run file of "case-1" has no "gate"

  @API-025
  Scenario: The decision model given for a run is asked instead of the one in aipr.toml
    Given a procedure folder "tone" with procedure.aip:
      """
      Procedure tone "Judge a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Decide classify "Judge the message." {
        Read message
        Answer_Questions {
          angry: true_or_false "Is the customer angry?"
        }
        Produce verdict
        Next_Step end
      }

      End "The output." {
        Read verdict
      }
      """
    And the procedure "tone" has aipr.toml:
      """
      decision_model = {url = "http://model.test/decide", model = "d3"}
      """
    And a library decision port that answers:
      """
      {"model": "d3", "answers": {"angry": {"type": "noul", "noul": 0.9}}}
      """
    When I run "tone" through the library, with the decision model "d4" at "http://other.test/decide", as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library result has status "done" and run id "case-1"
    And the library decision port was asked 1 time, at "http://other.test/decide"
    And the library decision port was sent model "d4" and state:
      """
      {"message": "I was charged twice"}
      """

  @API-026
  Scenario: A run that had no decision model goes on with the one given to resume it
    Given a procedure folder "tone" with procedure.aip:
      """
      Procedure tone "Judge a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Decide classify "Judge the message." {
        Read message
        Answer_Questions {
          angry: true_or_false "Is the customer angry?"
        }
        Produce verdict
        Next_Step end
      }

      End "The output." {
        Read verdict
      }
      """
    And a library decision port that answers:
      """
      {"model": "d3", "answers": {"angry": {"type": "noul", "noul": 0.9}}}
      """
    When I run "tone" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    And I resume the run "case-1" of "tone" through the library, with the decision model "d4" at "http://other.test/decide"
    Then the library result has status "done" and run id "case-1"
    And the library decision port was asked 1 time, at "http://other.test/decide"

  @API-027
  Scenario: A decision model with no address is refused before the run starts
    Given a procedure folder "tone" with procedure.aip:
      """
      Procedure tone "Judge a message."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Decide classify "Judge the message." {
        Read message
        Answer_Questions {
          angry: true_or_false "Is the customer angry?"
        }
        Produce verdict
        Next_Step end
      }

      End "The output." {
        Read verdict
      }
      """
    And a library decision port that answers:
      """
      {"model": "d3", "answers": {"angry": {"type": "noul", "noul": 0.9}}}
      """
    When I run "tone" through the library, with the decision model "d4" at "", as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the library raises UsageError containing "decision_model must be a DecisionModel with a url and a model"
    And the library store holds no run
