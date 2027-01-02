Feature: The language reference of aipr make teaches how to judge and how to go over a list
  aipr runs the whole AIP 0.9 language, and the reference aipr make hands its agent
  (features/make_reference.feature, features/make_loops.feature) stopped at Task_Agent,
  Execute, Route and one loop: a made procedure asked an agent for every judgement and
  handed it a whole list at once. It now also teaches Decide, a Route on a sure answer,
  Aggregate, For with Collect, the loop that builds one thing up over a list, and score
  (AIP 0.9 spec, sections 2.1, 2.4, 2.5 and 2.6), and when a judgement is a Decide and when a
  Task_Agent. The spec says who answers each kind, not which to choose: that advice is aipr's.

  A Decide needs a decision model, which whoever runs the procedure sets. make says so when it
  writes one, and can be told that there is none.

  Background:
    Given a test agent that answers step "make" with the files of fixture "greet-valid"

  @MKJ-001
  Scenario: The reference says when a judgement is a Decide, a Task_Agent or an Execute
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Use a Decide when every possible answer can be listed beforehand and what it needs is in the keys it reads"
    And that prompt contains "Use a Task_Agent to write, to extract a value, to look something up or to work something out in steps"
    And that prompt contains "Use an Execute for what code can tell for sure"

  @MKJ-002
  Scenario: The reference says how a Decide is written and how its answers are read
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "- Decide takes Read, Answer_Questions, Produce and Next_Step"
    And that prompt contains "one question per line, with no comma after it"
    And that prompt contains "Produce <key> has no type: it names one key that holds every answer, each read as <key>.<question>"
    And that prompt contains "Two reads of one step may not end in the same word"
    And that prompt contains "A Route reads one answer, <key>.<question>, never its .value"

  @MKJ-003
  Scenario: The reference says what Confidence_Below reads and where it is an error
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "it goes there when the confidence of the answer, from 0 to 1, is below n or there is none"
    And that prompt contains "on an answer of a Task_Agent, an input or an aggregation it is an error"

  @MKJ-004
  Scenario: The reference says how an Aggregate combines answers, and what a bar does
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "- Aggregate takes Read, Aggregations, Produce and Next_Step"
    And that prompt contains "It is the only way to combine answers"
    And that prompt contains "A choice or a score needs a comparison after the source, == <label> or != <label>"
    And that prompt contains "one not above p counts against the aggregation"

  @MKJ-005
  Scenario: The reference says what a For keeps of each pass, and how a loop builds one thing up over a list
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "For <name> Over <list> As <item>, At_Most <n>, Collect <key> Into <new list> { <steps> Next_Step <step> }"
    And that prompt contains "what it writes is gone after it, but for the one key that Collect names"
    And that prompt contains "Loop <name> Over <list> As <item>, At_Most <n> { <steps> Next_Step <step> }"
    And that prompt contains "a step before the loop writes the first value of the key"
    And that prompt contains "a list longer than At_Most fails the run"

  @MKJ-006
  Scenario: The reference asks for no step that waits for a person, and for no aipr.toml
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Write no step that waits for a person or asks for approval"
    And that prompt contains "Do not write aipr.toml"

  @MKJ-007
  Scenario: The fourth example of the reference is in the prompt whole, and validates
    Given a procedure folder "refund" with procedure.aip:
      """
      Procedure refund_request "Pay, refuse or hand over a refund request."
        Use_When "A customer asks for money back."

      Start "The request and the refund policy." {
        request: string "The text of the request."
        policy: string "The text of the refund policy."
        Next_Step judge
      }

      Decide judge "Judge the request." {
        Read request
        Answer_Questions {
          outcome: choice [pay, refuse] "What does this policy say of the request? {policy}"
            pay: "The policy names this case as one that is refunded."
            refuse: "The policy excludes it, or does not name it."
          mood: score [calm, annoyed, furious] "How upset is the customer?"
        }
        Produce verdict
        Next_Step by_outcome
      }

      Route by_outcome "A person sees what is not clear." {
        Read verdict.outcome
        Confidence_Below 0.6 -> brief
        pay -> accept
        refuse -> explain
      }

      Task_Agent brief "Write a note for the person who decides this refund: {request}" {
        Read request, verdict
        Produce note: string "What the person has to decide."
        Next_Step end
      }

      Task_Agent accept "Tell the customer that the refund is paid: {request}" {
        Read request
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      Task_Agent explain "Refuse this refund: {request} Say why. Mood of the customer: {verdict.mood.value}" {
        Read request, policy, verdict.mood
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      End "The verdict, with the answer or the note." {
        Read verdict, answer, note
      }
      """
    When I run "aipr validate refund"
    Then the exit code is 0
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Greet a person by name"
    And that prompt contains:
      """
      Procedure refund_request "Pay, refuse or hand over a refund request."
        Use_When "A customer asks for money back."

      Start "The request and the refund policy." {
        request: string "The text of the request."
        policy: string "The text of the refund policy."
        Next_Step judge
      }

      Decide judge "Judge the request." {
        Read request
        Answer_Questions {
          outcome: choice [pay, refuse] "What does this policy say of the request? {policy}"
            pay: "The policy names this case as one that is refunded."
            refuse: "The policy excludes it, or does not name it."
          mood: score [calm, annoyed, furious] "How upset is the customer?"
        }
        Produce verdict
        Next_Step by_outcome
      }

      Route by_outcome "A person sees what is not clear." {
        Read verdict.outcome
        Confidence_Below 0.6 -> brief
        pay -> accept
        refuse -> explain
      }

      Task_Agent brief "Write a note for the person who decides this refund: {request}" {
        Read request, verdict
        Produce note: string "What the person has to decide."
        Next_Step end
      }

      Task_Agent accept "Tell the customer that the refund is paid: {request}" {
        Read request
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      Task_Agent explain "Refuse this refund: {request} Say why. Mood of the customer: {verdict.mood.value}" {
        Read request, policy, verdict.mood
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      End "The verdict, with the answer or the note." {
        Read verdict, answer, note
      }
      """

  @MKJ-008
  Scenario: The fifth example of the reference is in the prompt whole, and validates
    Given a procedure folder "reviews" with procedure.aip:
      """
      Procedure review_answers "Judge each answer, then write a summary and fix it until every check on it holds."

      Start "The answers to review." {
        answers: list "The text of each answer."
        Next_Step each_answer
      }

      For each_answer Over answers As answer, At_Most 50, Collect verdict Into verdicts {
        Decide judge "Judge the answer." {
          Read answer
          Answer_Questions {
            polite: true_or_false "Is the answer polite?"
            tone: choice [warm, neutral, cold] "How does the answer sound?"
          }
          Produce verdict
          Continue
        }

        Next_Step all_answers
      }

      Aggregate all_answers "Whether every answer is polite and whether any is cold." {
        Read verdicts
        Aggregations {
          all_polite: All verdicts.polite
          any_cold: Any verdicts.tone == cold
        }
        Produce review
        Next_Step write
      }

      Task_Agent write "Write a summary of these answers and of their review." {
        Read answers, review
        Produce summary: string "The summary."
        Next_Step polish
      }

      Loop polish Until checks.all_hold, At_Most 3, Else_Exit {
        Decide check "Check the summary." {
          Read summary
          Answer_Questions {
            short: true_or_false "Is it at most three sentences?"
            clear: true_or_false "Would someone who saw no answer understand it?"
          }
          Produce found
          Next_Step combine
        }

        Aggregate combine "Whether both checks hold." {
          Read found
          Aggregations {
            all_hold: All found
          }
          Produce checks
          Next_Step fix
        }

        Task_Agent fix "Rewrite this summary so that every check holds: {summary}" {
          Read summary, found
          Produce summary: string "The rewritten summary."
          Continue
        }

        Next_Step end
      }

      End "The review, the summary and whether its last checks held." {
        Read review, summary, checks
      }
      """
    When I run "aipr validate reviews"
    Then the exit code is 0
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Greet a person by name"
    And that prompt contains:
      """
      Procedure review_answers "Judge each answer, then write a summary and fix it until every check on it holds."

      Start "The answers to review." {
        answers: list "The text of each answer."
        Next_Step each_answer
      }

      For each_answer Over answers As answer, At_Most 50, Collect verdict Into verdicts {
        Decide judge "Judge the answer." {
          Read answer
          Answer_Questions {
            polite: true_or_false "Is the answer polite?"
            tone: choice [warm, neutral, cold] "How does the answer sound?"
          }
          Produce verdict
          Continue
        }

        Next_Step all_answers
      }

      Aggregate all_answers "Whether every answer is polite and whether any is cold." {
        Read verdicts
        Aggregations {
          all_polite: All verdicts.polite
          any_cold: Any verdicts.tone == cold
        }
        Produce review
        Next_Step write
      }

      Task_Agent write "Write a summary of these answers and of their review." {
        Read answers, review
        Produce summary: string "The summary."
        Next_Step polish
      }

      Loop polish Until checks.all_hold, At_Most 3, Else_Exit {
        Decide check "Check the summary." {
          Read summary
          Answer_Questions {
            short: true_or_false "Is it at most three sentences?"
            clear: true_or_false "Would someone who saw no answer understand it?"
          }
          Produce found
          Next_Step combine
        }

        Aggregate combine "Whether both checks hold." {
          Read found
          Aggregations {
            all_hold: All found
          }
          Produce checks
          Next_Step fix
        }

        Task_Agent fix "Rewrite this summary so that every check holds: {summary}" {
          Read summary, found
          Produce summary: string "The rewritten summary."
          Continue
        }

        Next_Step end
      }

      End "The review, the summary and whether its last checks held." {
        Read review, summary, checks
      }
      """

  @MKJ-009
  Scenario: The fourth example runs: a sure answer takes its own branch, and its prompt says the mood
    Given a procedure folder "refund" with procedure.aip:
      """
      Procedure refund_request "Pay, refuse or hand over a refund request."
        Use_When "A customer asks for money back."

      Start "The request and the refund policy." {
        request: string "The text of the request."
        policy: string "The text of the refund policy."
        Next_Step judge
      }

      Decide judge "Judge the request." {
        Read request
        Answer_Questions {
          outcome: choice [pay, refuse] "What does this policy say of the request? {policy}"
            pay: "The policy names this case as one that is refunded."
            refuse: "The policy excludes it, or does not name it."
          mood: score [calm, annoyed, furious] "How upset is the customer?"
        }
        Produce verdict
        Next_Step by_outcome
      }

      Route by_outcome "A person sees what is not clear." {
        Read verdict.outcome
        Confidence_Below 0.6 -> brief
        pay -> accept
        refuse -> explain
      }

      Task_Agent brief "Write a note for the person who decides this refund: {request}" {
        Read request, verdict
        Produce note: string "What the person has to decide."
        Next_Step end
      }

      Task_Agent accept "Tell the customer that the refund is paid: {request}" {
        Read request
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      Task_Agent explain "Refuse this refund: {request} Say why. Mood of the customer: {verdict.mood.value}" {
        Read request, policy, verdict.mood
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      End "The verdict, with the answer or the note." {
        Read verdict, answer, note
      }
      """
    And the procedure "refund" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"outcome": {"type": "choice", "choice": "refuse", "confidence": 0.9, "probabilities": {"refuse": 0.95, "pay": 0.04999999999999999}}, "mood": {"type": "score", "score": 1, "confidence": 0.9, "probabilities": {"0": 0.05, "1": 0.9, "2": 0.05}}}}
      """
    And the test agent answers step "explain" with:
      """
      {"answer": "Done."}
      """
    When I run the procedure "refund" with inputs:
      """
      {"request": "Charged twice", "policy": "A double charge is refunded."}
      """
    Then the exit code is 0
    And the test agent was called 1 times for step "explain"
    And the output contains "Done."
    And the prompt the test agent received for step "explain" contains "Mood of the customer: annoyed"

  @MKJ-010
  Scenario: The fourth example runs: an answer that is not sure goes to the note for a person
    Given a procedure folder "refund" with procedure.aip:
      """
      Procedure refund_request "Pay, refuse or hand over a refund request."
        Use_When "A customer asks for money back."

      Start "The request and the refund policy." {
        request: string "The text of the request."
        policy: string "The text of the refund policy."
        Next_Step judge
      }

      Decide judge "Judge the request." {
        Read request
        Answer_Questions {
          outcome: choice [pay, refuse] "What does this policy say of the request? {policy}"
            pay: "The policy names this case as one that is refunded."
            refuse: "The policy excludes it, or does not name it."
          mood: score [calm, annoyed, furious] "How upset is the customer?"
        }
        Produce verdict
        Next_Step by_outcome
      }

      Route by_outcome "A person sees what is not clear." {
        Read verdict.outcome
        Confidence_Below 0.6 -> brief
        pay -> accept
        refuse -> explain
      }

      Task_Agent brief "Write a note for the person who decides this refund: {request}" {
        Read request, verdict
        Produce note: string "What the person has to decide."
        Next_Step end
      }

      Task_Agent accept "Tell the customer that the refund is paid: {request}" {
        Read request
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      Task_Agent explain "Refuse this refund: {request} Say why. Mood of the customer: {verdict.mood.value}" {
        Read request, policy, verdict.mood
        Produce answer: string "The answer to the customer."
        Next_Step end
      }

      End "The verdict, with the answer or the note." {
        Read verdict, answer, note
      }
      """
    And the procedure "refund" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers:
      """
      {"model": "d3", "answers": {"outcome": {"type": "choice", "choice": "pay", "confidence": 0.4, "probabilities": {"pay": 0.7, "refuse": 0.3}}, "mood": {"type": "score", "score": 1, "confidence": 0.9, "probabilities": {"0": 0.05, "1": 0.9, "2": 0.05}}}}
      """
    And the test agent answers step "brief" with:
      """
      {"note": "Done."}
      """
    When I run the procedure "refund" with inputs:
      """
      {"request": "Charged twice", "policy": "A double charge is refunded."}
      """
    Then the exit code is 0
    And the test agent was called 1 times for step "brief"
    And the output contains "Done."

  @MKJ-011
  Scenario: The fifth example runs: each item is judged, the answers are combined and the loop ends at the check that holds
    Given a procedure folder "reviews" with procedure.aip:
      """
      Procedure review_answers "Judge each answer, then write a summary and fix it until every check on it holds."

      Start "The answers to review." {
        answers: list "The text of each answer."
        Next_Step each_answer
      }

      For each_answer Over answers As answer, At_Most 50, Collect verdict Into verdicts {
        Decide judge "Judge the answer." {
          Read answer
          Answer_Questions {
            polite: true_or_false "Is the answer polite?"
            tone: choice [warm, neutral, cold] "How does the answer sound?"
          }
          Produce verdict
          Continue
        }

        Next_Step all_answers
      }

      Aggregate all_answers "Whether every answer is polite and whether any is cold." {
        Read verdicts
        Aggregations {
          all_polite: All verdicts.polite
          any_cold: Any verdicts.tone == cold
        }
        Produce review
        Next_Step write
      }

      Task_Agent write "Write a summary of these answers and of their review." {
        Read answers, review
        Produce summary: string "The summary."
        Next_Step polish
      }

      Loop polish Until checks.all_hold, At_Most 3, Else_Exit {
        Decide check "Check the summary." {
          Read summary
          Answer_Questions {
            short: true_or_false "Is it at most three sentences?"
            clear: true_or_false "Would someone who saw no answer understand it?"
          }
          Produce found
          Next_Step combine
        }

        Aggregate combine "Whether both checks hold." {
          Read found
          Aggregations {
            all_hold: All found
          }
          Produce checks
          Next_Step fix
        }

        Task_Agent fix "Rewrite this summary so that every check holds: {summary}" {
          Read summary, found
          Produce summary: string "The rewritten summary."
          Continue
        }

        Next_Step end
      }

      End "The review, the summary and whether its last checks held." {
        Read review, summary, checks
      }
      """
    And the procedure "reviews" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"polite": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "warm", "confidence": 0.85, "probabilities": {"warm": 0.9, "neutral": 0.05, "cold": 0.05}}}},
        {"model": "d3", "answers": {"polite": {"type": "noul", "noul": 0.1}, "tone": {"type": "choice", "choice": "cold", "confidence": 0.85, "probabilities": {"warm": 0.05, "neutral": 0.05, "cold": 0.9}}}},
        {"model": "d3", "answers": {"short": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.2}}},
        {"model": "d3", "answers": {"short": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.9}}}
      ]
      """
    And the test agent answers step "write" with:
      """
      {"summary": "First."}
      """
    And the test agent answers step "fix" with:
      """
      {"summary": "Fixed."}
      """
    When I run the procedure "reviews" with inputs:
      """
      {"answers": ["Hello", "No."]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"review": {"all_polite": {"value": false}, "any_cold": {"value": true}}, "summary": "Fixed.", "checks": {"all_hold": {"value": true}}}
      """
    And the test agent was called 1 times for step "fix"

  @MKJ-012
  Scenario: The fifth example at its cap leaves by the exit line, and the result says that its checks did not hold
    Given a procedure folder "reviews" with procedure.aip:
      """
      Procedure review_answers "Judge each answer, then write a summary and fix it until every check on it holds."

      Start "The answers to review." {
        answers: list "The text of each answer."
        Next_Step each_answer
      }

      For each_answer Over answers As answer, At_Most 50, Collect verdict Into verdicts {
        Decide judge "Judge the answer." {
          Read answer
          Answer_Questions {
            polite: true_or_false "Is the answer polite?"
            tone: choice [warm, neutral, cold] "How does the answer sound?"
          }
          Produce verdict
          Continue
        }

        Next_Step all_answers
      }

      Aggregate all_answers "Whether every answer is polite and whether any is cold." {
        Read verdicts
        Aggregations {
          all_polite: All verdicts.polite
          any_cold: Any verdicts.tone == cold
        }
        Produce review
        Next_Step write
      }

      Task_Agent write "Write a summary of these answers and of their review." {
        Read answers, review
        Produce summary: string "The summary."
        Next_Step polish
      }

      Loop polish Until checks.all_hold, At_Most 3, Else_Exit {
        Decide check "Check the summary." {
          Read summary
          Answer_Questions {
            short: true_or_false "Is it at most three sentences?"
            clear: true_or_false "Would someone who saw no answer understand it?"
          }
          Produce found
          Next_Step combine
        }

        Aggregate combine "Whether both checks hold." {
          Read found
          Aggregations {
            all_hold: All found
          }
          Produce checks
          Next_Step fix
        }

        Task_Agent fix "Rewrite this summary so that every check holds: {summary}" {
          Read summary, found
          Produce summary: string "The rewritten summary."
          Continue
        }

        Next_Step end
      }

      End "The review, the summary and whether its last checks held." {
        Read review, summary, checks
      }
      """
    And the procedure "reviews" has aipr.toml:
      """
      decision_model = {url = "TEST_MODEL_URL", model = "d3"}
      """
    And a test decision model that answers in order:
      """
      [
        {"model": "d3", "answers": {"polite": {"type": "noul", "noul": 0.9}, "tone": {"type": "choice", "choice": "warm", "confidence": 0.85, "probabilities": {"warm": 0.9, "neutral": 0.05, "cold": 0.05}}}},
        {"model": "d3", "answers": {"polite": {"type": "noul", "noul": 0.1}, "tone": {"type": "choice", "choice": "cold", "confidence": 0.85, "probabilities": {"warm": 0.05, "neutral": 0.05, "cold": 0.9}}}},
        {"model": "d3", "answers": {"short": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.2}}},
        {"model": "d3", "answers": {"short": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.2}}},
        {"model": "d3", "answers": {"short": {"type": "noul", "noul": 0.9}, "clear": {"type": "noul", "noul": 0.2}}}
      ]
      """
    And the test agent answers step "write" with:
      """
      {"summary": "First."}
      """
    And the test agent answers step "fix" with:
      """
      {"summary": "Fixed."}
      """
    When I run the procedure "reviews" with inputs:
      """
      {"answers": ["Hello", "No."]}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"review": {"all_polite": {"value": false}, "any_cold": {"value": true}}, "summary": "Fixed.", "checks": {"all_hold": {"value": false}}}
      """
    And the test agent was called 3 times for step "fix"

  # The reference closes with its fifth example (it replaces MKL-006, which closed it with the third).

  @MKJ-013
  Scenario: Judging follows the loop example, and nothing follows the fifth example
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And prompt 1 the test agent received for step "make" contains:
      """
      print(json.dumps({"passed": not problems, "problems": " ".join(problems)}))

      Judging. Two more kinds of step judge and write no text: Decide and Aggregate.
      """
    And that prompt contains:
      """
        Read review, summary, checks
      }

      Answer with one JSON object:
      """

  # A decision model is needed to run a Decide.

  @MKJ-014
  Scenario: make says that what it wrote needs a decision model
    Given a test agent that answers step "make" with the files of fixture "refund-decide"
    When I run make with the description "Pay or refuse a refund" into "refund"
    Then the exit code is 0
    And the output contains "needs a decision model (judge): set decision_model in aipr.toml"

  @MKJ-015
  Scenario: make says nothing of a decision model when no step is a Decide
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the output does not contain "decision model"

  @MKJ-016
  Scenario: Told that there is no decision model, the prompt asks for no Decide
    When I run make with "--no-decisions", the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And prompt 1 the test agent received for step "make" contains:
      """
      Answer with one JSON object: {"files": {"<relative path>": "<content>"}}.
      There is no decision model: write no Decide, whatever is said above. Judge in a Task_Agent that produces a choice, a score or a true_or_false.
      """

  @MKJ-017
  Scenario: Told that there is no decision model, a procedure with a Decide is rejected
    Given a test agent that always answers step "make" with the files of fixture "refund-decide"
    When I run make with "--no-decisions --max-attempts 1", the description "Pay or refuse a refund" into "refund"
    Then the exit code is 2
    And the output contains "attempt 1: 1 error: judge is a Decide and there is no decision model: judge in a Task_Agent"
    And the folder "refund" does not exist

  @MKJ-018
  Scenario: From the library, MakeOptions says that there is no decision model
    Given a library agent that makes these fixtures:
      | fixture       |
      | refund-decide |
      | greet-valid   |
    When I make "Greet a person by name" through the library without decisions
    Then the make has status "made" after 2 attempts
    And attempt 1 of the make has 1 problem, containing "judge is a Decide and there is no decision model"

  # What a rejected attempt tells the agent: the same mistake came back three times in a row.

  @MKJ-019
  Scenario: A target that is no step says which steps and loops there are
    Given a procedure folder "each" with procedure.aip:
      """
      Procedure each "Note each thing."

      Start "Things." {
        things: list "The things."
        Next_Step process_things
      }

      For each_thing Over things As thing, At_Most 5, Collect note Into notes {
        Task_Agent write "Note {thing}." {
          Read thing
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate each"
    Then the exit code is 1
    And the output contains "error unknown_step: process_things"
    And the output contains "the steps and loops are each_thing, write"

  @MKJ-020
  Scenario: A comma between two aggregations says that there is one per line
    Given a procedure folder "commas" with procedure.aip:
      """
      Procedure commas "Combine two checks."

      Start "Checks." {
        named: true_or_false "Whether it names the place."
        paid: true_or_false "Whether it names the salary."
        Next_Step combine
      }

      Aggregate combine "Combine." {
        Read named, paid
        Aggregations {
          place: All named,
          salary: All paid
        }
        Produce checks
        Next_Step end
      }

      End "The checks." {
        Read checks
      }
      """
    When I run "aipr validate commas"
    Then the exit code is 1
    And the output contains "procedure.aip:12: error syntax_error"
    And the output contains "one per line, with no comma"
