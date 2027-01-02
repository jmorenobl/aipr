Feature: The flow graph as JSON
  aipr graph --format json prints what the text and Mermaid graphs draw, as data for a
  program: one node per step, one entry per loop and the edges Mermaid draws, in the
  same order. An edge ends at a step or at a loop, by its name. Its kind is "next",
  "branch" (the label is the answer), "confidence" (the Confidence_Below of a Route),
  "body" (from a loop to its first step) or "exit" (from a loop to what follows). An
  agent step lists its gates in the order they run, with its checks and its judge, and
  says whether aipr.toml pauses it and which files it may open. Every step
  says its description, what it reads, what it produces and its instruction, as they are written
  (the instruction of a step with a Prompt is the text of that file), a script step
  its script and its arguments, and a loop the keys it goes over, gives, collects and writes:
  nobody has to read procedure.aip or aipr.toml again to follow the data or to audit it.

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
          {"id": "start", "kind": "start", "loop": null,
           "description": "The customer's message, as support received it.",
           "instruction": "The customer's message, as support received it.",
           "reads": [], "produces": ["message"]},
          {"id": "triage", "kind": "agent", "loop": null,
           "description": "Read the customer's message and classify it.\n\nCustomer message:\n{message}\n\nAnswer `billing` with true when the message is about a charge, invoice, refund, or\nsubscription payment, and `tone` with `angry` for explicit frustration, threats to cancel,\nor demands, else `calm`.",
           "instruction": "Read the customer's message and classify it.\n\nCustomer message:\n{message}\n\nAnswer `billing` with true when the message is about a charge, invoice, refund, or\nsubscription payment, and `tone` with `angry` for explicit frustration, threats to cancel,\nor demands, else `calm`.",
           "reads": ["message"], "produces": ["billing", "tone"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": []},
          {"id": "by_tone", "kind": "route", "loop": null,
           "description": "Angry customers go to a human queue; calm ones get a drafted reply.",
           "instruction": "Angry customers go to a human queue; calm ones get a drafted reply.",
           "reads": ["tone"], "produces": []},
          {"id": "escalate", "kind": "script", "loop": null,
           "description": "Open a tier-2 ticket for the message.",
           "instruction": "Open a tier-2 ticket for the message.",
           "reads": ["message", "tone"], "produces": ["ticket_id", "queue"],
           "script": "scripts/escalate.py", "arguments": []},
          {"id": "reply", "kind": "agent", "loop": null,
           "description": "Draft a calm reply grounded in the refund policy.",
           "instruction": "# Draft a reply\n\nWrite a short, calm reply to the customer below. Apply the policy exactly; do not\npromise anything the policy does not cover.\n\nCustomer message:\n{message}\n\nPolicy:\n{assets[policy]}\n\nReturn JSON with `reply` (your reply text).\n",
           "reads": ["message", "tone"], "produces": ["reply"],
           "gates": ["type", "check", "judge"], "checks": ["scripts/escalate.py"], "judge": "judge-model",
           "criteria": "The reply is polite.",
           "pause": false, "references": ["references/help.md"]},
          {"id": "end", "kind": "end", "loop": null,
           "description": "The original message plus either a ticket or a drafted reply.",
           "instruction": "The original message plus either a ticket or a drafted reply.",
           "reads": ["message", "ticket_id", "queue", "reply"], "produces": []}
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
          {"id": "start", "kind": "start", "loop": null,
           "description": "Input.",
           "instruction": "Input.", "reads": [], "produces": ["text"]},
          {"id": "improve", "kind": "agent", "loop": "rounds",
           "description": "Improve this text: {text}",
           "instruction": "Improve this text: {text}", "reads": ["text"], "produces": ["better"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": []},
          {"id": "end", "kind": "end", "loop": null,
           "description": "The output.",
           "instruction": "The output.", "reads": ["text"], "produces": []}
        ],
        "edges": [
          {"from": "start", "to": "rounds", "kind": "next", "label": null},
          {"from": "rounds", "to": "improve", "kind": "body", "label": null},
          {"from": "rounds", "to": "end", "kind": "exit", "label": null},
          {"from": "improve", "to": "rounds", "kind": "next", "label": null}
        ],
        "loops": [
          {"id": "rounds", "form": "times", "label": "2 Times", "at_most": 2, "parent": null,
           "until": null, "items": null, "item": null, "collect": null, "into": null}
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
          {"id": "start", "kind": "start", "loop": null,
           "description": "Input.",
           "instruction": "Input.", "reads": [], "produces": ["message"]},
          {"id": "classify", "kind": "decide", "loop": "rounds",
           "description": "Judge the message.",
           "instruction": "Judge the message.", "reads": ["message"], "produces": ["verdict"]},
          {"id": "by_tone", "kind": "route", "loop": "rounds",
           "description": "Calm messages need nothing else.",
           "instruction": "Calm messages need nothing else.", "reads": ["verdict.tone"], "produces": []},
          {"id": "review", "kind": "agent", "loop": "rounds",
           "description": "Review the message: {message}",
           "instruction": "Review the message: {message}", "reads": ["message"], "produces": ["settled"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": []},
          {"id": "end", "kind": "end", "loop": null,
           "description": "The output.",
           "instruction": "The output.", "reads": ["message"], "produces": []}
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
          {"id": "rounds", "form": "until", "label": "Until settled, At_Most 3, Else_Exit", "at_most": 3, "parent": null,
           "until": "settled", "items": null, "item": null, "collect": null, "into": null}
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
          {"id": "start", "kind": "start", "loop": null,
           "description": "Input.",
           "instruction": "Input.", "reads": [], "produces": ["tickets"]},
          {"id": "draft", "kind": "agent", "loop": "each",
           "description": "Reply to this ticket: {ticket}",
           "instruction": "Reply to this ticket: {ticket}", "reads": ["ticket"], "produces": ["reply"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": []},
          {"id": "improve", "kind": "agent", "loop": "revise",
           "description": "Improve this reply: {reply}",
           "instruction": "Improve this reply: {reply}", "reads": ["reply"], "produces": ["reply"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": []},
          {"id": "end", "kind": "end", "loop": null,
           "description": "The replies.",
           "instruction": "The replies.", "reads": ["replies"], "produces": []}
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
          {"id": "each", "form": "for", "label": "Over tickets As ticket, At_Most 3, Collect reply Into replies", "at_most": 3, "parent": null,
           "until": null, "items": "tickets", "item": "ticket", "collect": "reply", "into": "replies"},
          {"id": "revise", "form": "times", "label": "2 Times", "at_most": 2, "parent": "each",
           "until": null, "items": null, "item": null, "collect": null, "into": null}
        ]
      }
      """

  @GRJ-006
  Scenario: A script says its arguments, and a read is the whole path as written
    Given a procedure folder "audit" with procedure.aip:
      """
      Procedure audit "Judge a message and file it."
        Requires python 3.10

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
        Next_Step file
      }

      Execute file "File it." {
        Read message, verdict.angry
        Run_Script scripts/file.py
        Command "python scripts/file.py --queue 'tier 2'"
        Produce ticket: string "The ticket."
        Next_Step end
      }

      End "The output." {
        Read ticket
      }
      """
    And a file "audit/scripts/file.py" with:
      """
      print("{}")
      """
    When I run "aipr graph audit --format json"
    Then the exit code is 0
    And the output is this JSON object:
      """
      {
        "format_version": 1,
        "name": "audit",
        "nodes": [
          {"id": "start", "kind": "start", "loop": null,
           "description": "Input.",
           "instruction": "Input.", "reads": [], "produces": ["message"]},
          {"id": "classify", "kind": "decide", "loop": null,
           "description": "Judge the message.",
           "instruction": "Judge the message.", "reads": ["message"], "produces": ["verdict"]},
          {"id": "file", "kind": "script", "loop": null,
           "description": "File it.",
           "instruction": "File it.", "reads": ["message", "verdict.angry"], "produces": ["ticket"],
           "script": "scripts/file.py", "arguments": ["--queue", "tier 2"]},
          {"id": "end", "kind": "end", "loop": null,
           "description": "The output.",
           "instruction": "The output.", "reads": ["ticket"], "produces": []}
        ],
        "edges": [
          {"from": "start", "to": "classify", "kind": "next", "label": null},
          {"from": "classify", "to": "file", "kind": "next", "label": null},
          {"from": "file", "to": "end", "kind": "next", "label": null}
        ],
        "loops": []
      }
      """

  @GRJ-007
  Scenario: An agent step says whether aipr.toml pauses it and which files it may open
    Given a procedure folder "answer" with procedure.aip:
      """
      Procedure answer "Draft an answer, and let a person approve it."

      Start "Input." {
        question: string "A question."
        Next_Step draft
      }

      Task_Agent draft "Answer in this tone: {assets[tone]} {question}" {
        Read question
        Use references/faq.md "Questions answered before.", assets/tone.md, references/rules/refunds.md "The refund rules."
        Produce reply: string "The answer."
        Next_Step approve
      }

      Task_Agent approve "May this be sent? {reply}" {
        Read reply
        Produce approved: true_or_false "Whether it may be sent."
        Next_Step end
      }

      End "The output." {
        Read reply, approved
      }
      """
    And a file "answer/assets/tone.md" with:
      """
      Calm.
      """
    And a file "answer/references/faq.md" with:
      """
      Refunds take three days.
      """
    And a file "answer/references/rules/refunds.md" with:
      """
      A double charge is refunded.
      """
    And the procedure "answer" has aipr.toml:
      """
      [steps.approve]
      pause = true
      """
    When I run "aipr graph answer --format json"
    Then the exit code is 0
    And the output is this JSON object:
      """
      {
        "format_version": 1,
        "name": "answer",
        "nodes": [
          {"id": "start", "kind": "start", "loop": null,
           "description": "Input.",
           "instruction": "Input.", "reads": [], "produces": ["question"]},
          {"id": "draft", "kind": "agent", "loop": null,
           "description": "Answer in this tone: {assets[tone]} {question}",
           "instruction": "Answer in this tone: {assets[tone]} {question}", "reads": ["question"], "produces": ["reply"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": ["references/faq.md", "references/rules/refunds.md"]},
          {"id": "approve", "kind": "agent", "loop": null,
           "description": "May this be sent? {reply}",
           "instruction": "May this be sent? {reply}", "reads": ["reply"], "produces": ["approved"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": true, "references": []},
          {"id": "end", "kind": "end", "loop": null,
           "description": "The output.",
           "instruction": "The output.", "reads": ["reply", "approved"], "produces": []}
        ],
        "edges": [
          {"from": "start", "to": "draft", "kind": "next", "label": null},
          {"from": "draft", "to": "approve", "kind": "next", "label": null},
          {"from": "approve", "to": "end", "kind": "next", "label": null}
        ],
        "loops": []
      }
      """

  @GRJ-008
  Scenario: A step says its own words, also when its prompt is a file
    Given a procedure folder "letter" with procedure.aip:
      """
      Procedure letter "Write a letter and check it."

      check_words = "Check the letter: {letter}"

      Start {
        topic: string "A topic."
        Next_Step write
      }

      Task_Agent write "Write the letter." {
        Read topic
        Prompt assets/write.md
        Produce letter: string "The letter."
        Next_Step check
      }

      Task_Agent check check_words {
        Read letter
        Produce fine: true_or_false "Whether it is fine."
        Next_Step end
      }

      End "The output." {
        Read letter, fine
      }
      """
    And a file "letter/assets/write.md" with:
      """
      Write about {topic} in one page.
      """
    When I run "aipr graph letter --format json"
    Then the exit code is 0
    And the output is this JSON object:
      """
      {
        "format_version": 1,
        "name": "letter",
        "nodes": [
          {"id": "start", "kind": "start", "loop": null,
           "description": "",
           "instruction": "", "reads": [], "produces": ["topic"]},
          {"id": "write", "kind": "agent", "loop": null,
           "description": "Write the letter.",
           "instruction": "Write about {topic} in one page.\n", "reads": ["topic"], "produces": ["letter"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": []},
          {"id": "check", "kind": "agent", "loop": null,
           "description": "Check the letter: {letter}",
           "instruction": "Check the letter: {letter}", "reads": ["letter"], "produces": ["fine"],
           "gates": ["type"], "checks": [], "judge": null, "criteria": null,
           "pause": false, "references": []},
          {"id": "end", "kind": "end", "loop": null,
           "description": "The output.",
           "instruction": "The output.", "reads": ["letter", "fine"], "produces": []}
        ],
        "edges": [
          {"from": "start", "to": "write", "kind": "next", "label": null},
          {"from": "write", "to": "check", "kind": "next", "label": null},
          {"from": "check", "to": "end", "kind": "next", "label": null}
        ],
        "loops": []
      }
      """
