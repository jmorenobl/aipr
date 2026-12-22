Feature: The flow graph as JSON
  aipr graph --format json prints what the text and Mermaid graphs draw, as data for a
  program: one node per step, one entry per loop and the edges Mermaid draws, in the
  same order. An edge ends at a step or at a loop, by its name. Its kind is "next",
  "branch" (the label is the answer), "confidence" (the Confidence_Below of a Route),
  "body" (from a loop to its first step) or "exit" (from a loop to what follows). An
  agent step lists its gates in the order they run.

  @GRJ-001
  Scenario: Steps, branches and gates
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      checks = ["scripts/escalate.py"]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    When I run "aipr graph billing-support-agent --format json"
    Then the exit code is 0
    And the output is this JSON object:
      """
      {
        "format_version": 1,
        "name": "billing_support_agent",
        "nodes": [
          {"id": "start", "kind": "start", "loop": null},
          {"id": "triage", "kind": "agent", "loop": null, "gates": ["type"]},
          {"id": "by_tone", "kind": "route", "loop": null},
          {"id": "escalate", "kind": "script", "loop": null},
          {"id": "reply", "kind": "agent", "loop": null, "gates": ["type", "check", "judge"]},
          {"id": "end", "kind": "end", "loop": null}
        ],
        "edges": [
          {"from": "start", "to": "triage", "kind": "next", "label": null},
          {"from": "triage", "to": "by_tone", "kind": "next", "label": null},
          {"from": "by_tone", "to": "escalate", "kind": "branch", "label": "angry"},
          {"from": "by_tone", "to": "reply", "kind": "branch", "label": "calm"},
          {"from": "escalate", "to": "end", "kind": "next", "label": null},
          {"from": "reply", "to": "end", "kind": "next", "label": null}
        ],
        "loops": []
      }
      """

  @GRJ-002
  Scenario: A loop has its own entry, its edges and its steps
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
    When I run "aipr graph polish --format json"
    Then the exit code is 0
    And the output is this JSON object:
      """
      {
        "format_version": 1,
        "name": "polish",
        "nodes": [
          {"id": "start", "kind": "start", "loop": null},
          {"id": "improve", "kind": "agent", "loop": "rounds", "gates": ["type"]},
          {"id": "end", "kind": "end", "loop": null}
        ],
        "edges": [
          {"from": "start", "to": "rounds", "kind": "next", "label": null},
          {"from": "rounds", "to": "improve", "kind": "body", "label": null},
          {"from": "rounds", "to": "end", "kind": "exit", "label": null},
          {"from": "improve", "to": "rounds", "kind": "next", "label": null}
        ],
        "loops": [
          {"id": "rounds", "form": "times", "label": "2 Times", "at_most": 2, "parent": null}
        ]
      }
      """

  @GRJ-003
  Scenario: A Route says which edge its confidence takes, and Continue goes back to the loop
    Given a procedure folder "mood" with procedure.aip:
      """
      Procedure mood "Judge a message until it is calm."

      Start "Input." {
        message: string "A message."
        Next_Step rounds
      }

      Loop rounds Until settled, At_Most 3, Else_Exit {
        Decide classify "Judge the message." {
          Read message
          Answer_Questions {
            tone: choice [angry, calm] "How upset is the customer?"
          }
          Produce verdict
          Next_Step by_tone
        }

        Route On by_tone "Calm messages need nothing else." {
          Read verdict.tone
          Confidence_Below 0.7 -> review
          angry -> review
          calm -> Continue
        }

        Task_Agent review "Review the message: {message}" {
          Read message
          Produce settled: true_or_false "Whether it is settled."
          Continue
        }

        Next_Step end
      }

      End "The output." {
        Read message
      }
      """
    When I run "aipr graph mood --format json"
    Then the exit code is 0
    And the output is this JSON object:
      """
      {
        "format_version": 1,
        "name": "mood",
        "nodes": [
          {"id": "start", "kind": "start", "loop": null},
          {"id": "classify", "kind": "decide", "loop": "rounds"},
          {"id": "by_tone", "kind": "route", "loop": "rounds"},
          {"id": "review", "kind": "agent", "loop": "rounds", "gates": ["type"]},
          {"id": "end", "kind": "end", "loop": null}
        ],
        "edges": [
          {"from": "start", "to": "rounds", "kind": "next", "label": null},
          {"from": "rounds", "to": "classify", "kind": "body", "label": null},
          {"from": "rounds", "to": "end", "kind": "exit", "label": null},
          {"from": "classify", "to": "by_tone", "kind": "next", "label": null},
          {"from": "by_tone", "to": "review", "kind": "confidence", "label": "Confidence_Below 0.7"},
          {"from": "by_tone", "to": "review", "kind": "branch", "label": "angry"},
          {"from": "by_tone", "to": "rounds", "kind": "branch", "label": "calm"},
          {"from": "review", "to": "rounds", "kind": "next", "label": null}
        ],
        "loops": [
          {"id": "rounds", "form": "until", "label": "Until settled, At_Most 3, Else_Exit", "at_most": 3, "parent": null}
        ]
      }
      """

  @GRJ-004
  Scenario: The library gives the graph the CLI prints
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      checks = ["scripts/escalate.py"]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    When I get the graph of "billing-support-agent" through the library
    Then the library graph is what "aipr graph billing-support-agent --format json" prints

  @GRJ-005
  Scenario: A loop inside another names its parent, and its Continue exit goes to that loop
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Reply to each ticket and improve each reply twice."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 3, Collect reply Into replies {
        Task_Agent draft "Reply to this ticket: {ticket}" {
          Read ticket
          Produce reply: string "The reply."
          Next_Step revise
        }

        Loop revise 2 Times {
          Task_Agent improve "Improve this reply: {reply}" {
            Read reply
            Produce reply: string "The improved reply."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies
      }
      """
    When I run "aipr graph batch --format json"
    Then the exit code is 0
    And the output is this JSON object:
      """
      {
        "format_version": 1,
        "name": "batch",
        "nodes": [
          {"id": "start", "kind": "start", "loop": null},
          {"id": "draft", "kind": "agent", "loop": "each", "gates": ["type"]},
          {"id": "improve", "kind": "agent", "loop": "revise", "gates": ["type"]},
          {"id": "end", "kind": "end", "loop": null}
        ],
        "edges": [
          {"from": "start", "to": "each", "kind": "next", "label": null},
          {"from": "each", "to": "draft", "kind": "body", "label": null},
          {"from": "each", "to": "end", "kind": "exit", "label": null},
          {"from": "draft", "to": "revise", "kind": "next", "label": null},
          {"from": "revise", "to": "improve", "kind": "body", "label": null},
          {"from": "revise", "to": "each", "kind": "exit", "label": null},
          {"from": "improve", "to": "revise", "kind": "next", "label": null}
        ],
        "loops": [
          {"id": "each", "form": "for", "label": "Over tickets As ticket, At_Most 3, Collect reply Into replies", "at_most": 3, "parent": null},
          {"id": "revise", "form": "times", "label": "2 Times", "at_most": 2, "parent": "each"}
        ]
      }
      """
