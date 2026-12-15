Feature: History in a Decide
  A Decide with History true asks the decision model to judge the run so far as well
  as what the step reads; History false, or no History line, means it judges only what
  it reads (AIP 0.9 spec, keyword table, "History true"; 2.1, "Steps"). aipr sends the
  run so far inside the state, beside the keys the step reads: {"state": {"state":
  <reads>, "history": [<entries>]}}. Each entry has the six keys an entry of the record
  has, with the same values: step, kind, pass, passes, input and result (runtime.md,
  "The record"). It holds the steps that ended well before the Decide, one per run of a
  step, in order, with no timings. A pass of a For sees what was written before the
  For began and its own pass, never another pass (2.6, "For: independent passes"); a
  pass of a Loop sees the passes before it, and a step after a For sees all its passes.
  The run file says whether the history was sent.

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Draft a reply to a customer and check that it answers the message."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure the message." {
        Read message
        Run_Script scripts/measure.py
        Produce length: integer "The length of the message."
        Next_Step draft
      }

      Task_Agent draft "Draft a reply to: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step rate
      }

      Decide rate "Check the reply." {
        Read reply
        Answer_Questions {
          fits: true_or_false "Does the reply answer the message?"
        }
        History true
        Produce rating
        Next_Step end
      }

      End "The reply and its rating." {
        Read reply, rating
      }
      """
    And the procedure "triage" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And the procedure "triage" has a script "scripts/measure.py" that prints {"length": 20}
    And a test agent that answers step "draft" with:
      """
      {"reply": "We refunded you."}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"fits": {"type": "noul", "noul": 0.9}}}
      """

  @HIS-001
  Scenario: A Decide with History true is valid
    When I run "aipr validate triage"
    Then the exit code is 0
    And the output contains "ok triage: 5 steps"

  @HIS-002
  Scenario: A Decide with History false asks the model as a Decide without History does
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Draft a reply to a customer and check that it answers the message."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure the message." {
        Read message
        Run_Script scripts/measure.py
        Produce length: integer "The length of the message."
        Next_Step draft
      }

      Task_Agent draft "Draft a reply to: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step rate
      }

      Decide rate "Check the reply." {
        Read reply
        Answer_Questions {
          fits: true_or_false "Does the reply answer the message?"
        }
        History false
        Produce rating
        Next_Step end
      }

      End "The reply and its rating." {
        Read reply, rating
      }
      """
    And I have run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And request 1 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {"reply": "We refunded you."},
        "questions": {"fits": {"type": "noul", "instructions": "Does the reply answer the message?"}}
      }
      """
    And the trace entry of step "rate" has "history_sent":
      """
      false
      """

  @HIS-003
  Scenario: Anything but true or false after History is a syntax error on its line
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Draft a reply to a customer and check that it answers the message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step draft
      }

      Task_Agent draft "Draft a reply to: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step rate
      }

      Decide rate "Check the reply." {
        Read reply
        Answer_Questions {
          fits: true_or_false "Does the reply answer the message?"
        }
        History maybe
        Produce rating
        Next_Step end
      }

      End "The reply and its rating." {
        Read reply, rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error syntax_error: expected true or false after 'History', got 'maybe'"

  @HIS-004
  Scenario: With History true the model receives the keys the step reads and the run so far, inside the state
    When I run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And the test decision model received 1 request
    And request 1 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {
          "state": {"reply": "We refunded you."},
          "history": [
            {"step": "start", "kind": "Start", "pass": null, "passes": [], "input": {"message": "I was charged twice!"}, "result": {}},
            {"step": "measure", "kind": "Execute", "pass": null, "passes": [], "input": {"message": "I was charged twice!"}, "result": {"length": 20}},
            {"step": "draft", "kind": "Task_Agent", "pass": null, "passes": [], "input": {"message": "I was charged twice!"}, "result": {"reply": "We refunded you."}}
          ]
        },
        "questions": {"fits": {"type": "noul", "instructions": "Does the reply answer the message?"}}
      }
      """

  @HIS-005
  Scenario: The run file says the history was sent, and the history does not enter the state
    Given I have run the procedure "triage" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    When I get the JSON trace of that run
    Then the exit code is 0
    And the trace entry of step "rate" has "history_sent":
      """
      true
      """
    And its "state" is:
      """
      {"message": "I was charged twice!", "length": 20, "reply": "We refunded you.", "rating": {"fits": {"value": true, "confidence": 0.8, "noul": 0.9}}}
      """

  @HIS-006
  Scenario: A pass of a For sees what came before the For and its own pass, never another pass
    Given a procedure folder "tickets" with procedure.aip:
      """
      Procedure tickets "Summarize each ticket, check each summary, then check them all."

      Start "Input." {
        tickets: list "The tickets, one string each."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Task_Agent sum "Summarize this ticket: {ticket}" {
          Read ticket
          Produce summary: string "The summary."
          Next_Step judge
        }

        Decide judge "Check the summary." {
          Read summary
          Answer_Questions {
            ok: true_or_false "Is the summary fair to the ticket?"
          }
          History true
          Produce verdict
          Continue
        }

        Next_Step overall
      }

      Decide overall "Check the verdicts together." {
        Read verdicts
        Answer_Questions {
          fair: true_or_false "Are the summaries fair, taken together?"
        }
        History true
        Produce conclusion
        Next_Step end
      }

      End "The verdicts and the conclusion." {
        Read verdicts, conclusion
      }
      """
    And the procedure "tickets" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test agent that answers step "sum" first with:
      """
      {"summary": "A."}
      """
    And then with:
      """
      {"summary": "B."}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.9}}},
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.3}}},
        {"model": "d3", "answers": {"fair": {"type": "noul", "noul": 0.6}}}
      ]
      """
    When I run the procedure "tickets" with inputs:
      """
      {"tickets": ["a", "b"]}
      """
    Then the exit code is 0
    And the test decision model received 3 requests
    And request 2 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {
          "state": {"summary": "B."},
          "history": [
            {"step": "start", "kind": "Start", "pass": null, "passes": [], "input": {"tickets": ["a", "b"]}, "result": {}},
            {"step": "sum", "kind": "Task_Agent", "pass": 1, "passes": [{"loop": "each", "pass": 1}], "input": {"ticket": "b"}, "result": {"summary": "B."}}
          ]
        },
        "questions": {"ok": {"type": "noul", "instructions": "Is the summary fair to the ticket?"}}
      }
      """

  @HIS-007
  Scenario: A step after a For sees every pass of it, in order, and no entry for the For itself
    Given a procedure folder "tickets" with procedure.aip:
      """
      Procedure tickets "Summarize each ticket, check each summary, then check them all."

      Start "Input." {
        tickets: list "The tickets, one string each."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Task_Agent sum "Summarize this ticket: {ticket}" {
          Read ticket
          Produce summary: string "The summary."
          Next_Step judge
        }

        Decide judge "Check the summary." {
          Read summary
          Answer_Questions {
            ok: true_or_false "Is the summary fair to the ticket?"
          }
          History true
          Produce verdict
          Continue
        }

        Next_Step overall
      }

      Decide overall "Check the verdicts together." {
        Read verdicts
        Answer_Questions {
          fair: true_or_false "Are the summaries fair, taken together?"
        }
        History true
        Produce conclusion
        Next_Step end
      }

      End "The verdicts and the conclusion." {
        Read verdicts, conclusion
      }
      """
    And the procedure "tickets" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test agent that answers step "sum" first with:
      """
      {"summary": "A."}
      """
    And then with:
      """
      {"summary": "B."}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.9}}},
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.3}}},
        {"model": "d3", "answers": {"fair": {"type": "noul", "noul": 0.6}}}
      ]
      """
    When I run the procedure "tickets" with inputs:
      """
      {"tickets": ["a", "b"]}
      """
    Then the exit code is 0
    And the test decision model received 3 requests
    And request 3 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {
          "state": {"verdicts": [
            {"ok": {"value": true, "confidence": 0.8, "noul": 0.9}},
            {"ok": {"value": false, "confidence": 0.4, "noul": 0.3}}
          ]},
          "history": [
            {"step": "start", "kind": "Start", "pass": null, "passes": [], "input": {"tickets": ["a", "b"]}, "result": {}},
            {"step": "sum", "kind": "Task_Agent", "pass": 0, "passes": [{"loop": "each", "pass": 0}], "input": {"ticket": "a"}, "result": {"summary": "A."}},
            {"step": "judge", "kind": "Decide", "pass": 0, "passes": [{"loop": "each", "pass": 0}], "input": {"summary": "A."}, "result": {"ok": {"value": true, "confidence": 0.8, "noul": 0.9}}},
            {"step": "sum", "kind": "Task_Agent", "pass": 1, "passes": [{"loop": "each", "pass": 1}], "input": {"ticket": "b"}, "result": {"summary": "B."}},
            {"step": "judge", "kind": "Decide", "pass": 1, "passes": [{"loop": "each", "pass": 1}], "input": {"summary": "B."}, "result": {"ok": {"value": false, "confidence": 0.4, "noul": 0.3}}}
          ]
        },
        "questions": {"fair": {"type": "noul", "instructions": "Are the summaries fair, taken together?"}}
      }
      """

  @HIS-008
  Scenario: A pass of a Loop sees the passes before it, with their answers as answer objects
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until the model says it is good."

      Start "Input." {
        draft: string "A draft."
        Next_Step improve
      }

      Loop improve Until review.good, At_Most 3, Else_Fail {
        Decide check "Check the draft." {
          Read draft
          Answer_Questions {
            good: true_or_false "Is the draft good?"
          }
          History true
          Produce review
          Next_Step rewrite
        }

        Task_Agent rewrite "Rewrite this draft: {draft}" {
          Read draft
          Produce draft: string "The rewritten draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And the procedure "polish" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test agent that always answers step "rewrite" with:
      """
      {"draft": "Hello there."}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"good": {"type": "noul", "noul": 0.2}}},
        {"model": "d3", "answers": {"good": {"type": "noul", "noul": 0.9}}}
      ]
      """
    When I run the procedure "polish" with inputs:
      """
      {"draft": "Hi"}
      """
    Then the exit code is 0
    And the test decision model received 2 requests
    And request 2 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {
          "state": {"draft": "Hello there."},
          "history": [
            {"step": "start", "kind": "Start", "pass": null, "passes": [], "input": {"draft": "Hi"}, "result": {}},
            {"step": "check", "kind": "Decide", "pass": 0, "passes": [{"loop": "improve", "pass": 0}], "input": {"draft": "Hi"}, "result": {"good": {"value": false, "confidence": 0.6, "noul": 0.2}}},
            {"step": "rewrite", "kind": "Task_Agent", "pass": 0, "passes": [{"loop": "improve", "pass": 0}], "input": {"draft": "Hi"}, "result": {"draft": "Hello there."}}
          ]
        },
        "questions": {"good": {"type": "noul", "instructions": "Is the draft good?"}}
      }
      """

  @HIS-009
  Scenario: A Decide right after Start sees only the Start entry, with no timings and nothing but its six keys
    Given a procedure folder "first" with procedure.aip:
      """
      Procedure first "Check a message before anything else runs."

      Start "Input." {
        message: string "The customer's message."
        Next_Step rate
      }

      Decide rate "Check the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge?"
        }
        History true
        Produce rating
        Next_Step end
      }

      End "The rating." {
        Read rating
      }
      """
    And the procedure "first" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}}}
      """
    When I run the procedure "first" with inputs:
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And request 1 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {
          "state": {"message": "I was charged twice!"},
          "history": [
            {"step": "start", "kind": "Start", "pass": null, "passes": [], "input": {"message": "I was charged twice!"}, "result": {}}
          ]
        },
        "questions": {"billing": {"type": "noul", "instructions": "Is it about a charge?"}}
      }
      """

  @HIS-010
  Scenario: true and false after History are values, not keywords, so History TRUE is a syntax error
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Draft a reply to a customer and check that it answers the message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step draft
      }

      Task_Agent draft "Draft a reply to: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step rate
      }

      Decide rate "Check the reply." {
        Read reply
        Answer_Questions {
          fits: true_or_false "Does the reply answer the message?"
        }
        History TRUE
        Produce rating
        Next_Step end
      }

      End "The reply and its rating." {
        Read reply, rating
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error syntax_error: expected true or false after 'History', got 'TRUE'"

  @HIS-011
  Scenario: A pass of a For inside a Loop sees the earlier runs of that For, and not its sibling pass
    Given a procedure folder "nest" with procedure.aip:
      """
      Procedure nest "Check each item twice."

      Start "Input." {
        items: list "The items, one string each."
        Next_Step twice
      }

      Loop twice 2 Times {
        For each Over items As item, At_Most 5, Collect verdict Into verdicts {
          Decide judge "Check the item." {
            Read item
            Answer_Questions {
              ok: true_or_false "Is the item fine?"
            }
            History true
            Produce verdict
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The verdicts." {
        Read verdicts
      }
      """
    And the procedure "nest" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.9}}},
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.3}}},
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.6}}},
        {"model": "d3", "answers": {"ok": {"type": "noul", "noul": 0.7}}}
      ]
      """
    When I run the procedure "nest" with inputs:
      """
      {"items": ["a", "b"]}
      """
    Then the exit code is 0
    And the test decision model received 4 requests
    And request 4 to the test decision model is:
      """
      {
        "model": "d3",
        "state": {
          "state": {"item": "b"},
          "history": [
            {"step": "start", "kind": "Start", "pass": null, "passes": [], "input": {"items": ["a", "b"]}, "result": {}},
            {"step": "judge", "kind": "Decide", "pass": 0, "passes": [{"loop": "twice", "pass": 0}, {"loop": "each", "pass": 0}], "input": {"item": "a"}, "result": {"ok": {"value": true, "confidence": 0.8, "noul": 0.9}}},
            {"step": "judge", "kind": "Decide", "pass": 1, "passes": [{"loop": "twice", "pass": 0}, {"loop": "each", "pass": 1}], "input": {"item": "b"}, "result": {"ok": {"value": false, "confidence": 0.4, "noul": 0.3}}}
          ]
        },
        "questions": {"ok": {"type": "noul", "instructions": "Is the item fine?"}}
      }
      """
