Feature: Resume a run that failed inside a loop
  A run that failed in a pass of a loop goes on in that pass: the failed step runs again
  from the state before it, the passes behind it do not run again, and the loop goes on
  (AIP 0.9, runtime.md, "Batching For passes": "a retry runs the failed pass's step again
  and the batch goes on"). The count of passes, the item, the list the loop goes over, the
  list Collect builds and the keys of the loops are those of a run that did not fail, in
  every loop around the step.

  @RSM-020
  Scenario: A Loop Until goes on in the pass it failed in, with its count
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until it is good."

      Start "Input." {
        draft: string "The draft."
        Next_Step improve
      }

      Loop improve Until good, At_Most 3 {
        Task_Agent rewrite "Rewrite this draft: {draft}" {
          Read draft
          Produce draft: string "The new draft."
          Next_Step check
        }

        Task_Agent check "Is this draft good: {draft}" {
          Read draft
          Produce good: true_or_false "Whether it is good."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft, improve.iterations
      }
      """
    And a test agent that answers step "rewrite" first with:
      """
      {"draft": "v1"}
      """
    And then with:
      """
      {"draft": "v2"}
      """
    And then with:
      """
      {"draft": "v3"}
      """
    And the test agent answers step "check" with:
      """
      {"good": false}
      """
    And then with:
      """
      {"good": "maybe"}
      """
    And then with:
      """
      {"good": false}
      """
    And then with:
      """
      {"good": true}
      """
    And I have run the procedure "polish" with inputs and "--max-attempts 1":
      """
      {"draft": "v0"}
      """
    When I resume that run of "polish"
    Then the exit code is 0
    And its "result" is:
      """
      {"draft": "v3", "iterations": 3}
      """
    And prompt 3 the test agent received for step "check" contains:
      """
      Loop improve: pass 2 of 3
      Is this draft good: v2
      """
    When I trace that run
    Then the output contains these lines, one after another:
      """
      start start ok attempts=1
      rewrite agent ok attempts=1 pass=1
      check agent ok attempts=1 pass=1
      rewrite agent ok attempts=1 pass=2
      check agent failed attempts=1 pass=2
      check agent ok attempts=1 pass=2
      rewrite agent ok attempts=1 pass=3
      check agent ok attempts=1 pass=3
      improve loop ok iterations=3 reason=until
      end end ok attempts=1
      """

  @RSM-021
  Scenario: The passes before the failure count for the cap of the loop
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Rewrite a draft until it is good."

      Start "Input." {
        draft: string "The draft."
        Next_Step improve
      }

      Loop improve Until good, At_Most 2 {
        Task_Agent check "Is this draft good: {draft}" {
          Read draft
          Produce good: true_or_false "Whether it is good."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    And a test agent that answers step "check" first with:
      """
      {"good": false}
      """
    And then with:
      """
      {"good": "maybe"}
      """
    And then with:
      """
      {"good": false}
      """
    And I have run the procedure "polish" with inputs and "--max-attempts 1":
      """
      {"draft": "v0"}
      """
    When I resume that run of "polish"
    Then the exit code is 2
    And its "failed_step" is "improve"
    And its "code" is "loop_cap"
    And its "reason" is "loop_cap: improve ran 2 passes, At_Most 2, and good never held"
    And the test agent was called 3 times for step "check"

  @RSM-022
  Scenario: A Loop Times runs the passes that were left
    Given a procedure folder "rounds" with procedure.aip:
      """
      Procedure rounds "Improve a draft three times."

      Start "Input." {
        draft: string "The draft."
        Next_Step round
      }

      Loop round 3 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The better draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft, round.iterations
      }
      """
    And a test agent that answers step "improve" first with:
      """
      {"draft": "v1"}
      """
    And then with:
      """
      {"draft": 2}
      """
    And then with:
      """
      {"draft": "v2"}
      """
    And then with:
      """
      {"draft": "v3"}
      """
    And I have run the procedure "rounds" with inputs and "--max-attempts 1":
      """
      {"draft": "v0"}
      """
    When I resume that run of "rounds"
    Then the exit code is 0
    And its "result" is:
      """
      {"draft": "v3", "iterations": 3}
      """
    And the test agent was called 4 times for step "improve"
    And prompt 3 the test agent received for step "improve" contains:
      """
      Loop round: pass 2 of 3
      Improve this draft: v1
      """

  @RSM-023
  Scenario: A Loop Over goes on with the item it failed on, over the list it read when it began
    Given a procedure folder "minutes" with procedure.aip:
      """
      Procedure minutes "Write the minutes, topic by topic."

      Start "Input." {
        topics: list "The topics."
        minutes: string "The minutes so far."
        Next_Step apply
      }

      Loop apply Over topics As topic, At_Most 5 {
        Task_Agent write "Add {topic} to: {minutes}" {
          Read topic, minutes
          Produce minutes: string "The minutes."
          Next_Step prune
        }

        Task_Agent prune "Say which topics are left." {
          Read topics
          Produce topics: list "The topics left."
          Continue
        }

        Next_Step end
      }

      End "The minutes." {
        Read minutes, topics, apply.iterations
      }
      """
    And a test agent that answers step "write" first with:
      """
      {"minutes": "a"}
      """
    And then with:
      """
      {"minutes": 2}
      """
    And then with:
      """
      {"minutes": "a, b"}
      """
    And then with:
      """
      {"minutes": "a, b, c"}
      """
    And a test agent that always answers step "prune" with:
      """
      {"topics": []}
      """
    And I have run the procedure "minutes" with inputs and "--max-attempts 1":
      """
      {"topics": ["alpha", "beta", "gamma"], "minutes": "none"}
      """
    When I resume that run of "minutes"
    Then the exit code is 0
    And its "result" is:
      """
      {"minutes": "a, b, c", "topics": [], "iterations": 3}
      """
    And prompt 3 the test agent received for step "write" contains:
      """
      Loop apply: pass 2 of 3
      Add beta to: a
      """
    And prompt 4 the test agent received for step "write" contains:
      """
      Add gamma to: a, b
      """

  @RSM-024
  Scenario: A For keeps what it had collected, and every pass left starts from the state before the loop
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Answer each ticket."

      Start "Input." {
        tickets: list "The tickets."
        note: string "The starting note."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent extend "Extend this note for {ticket}: {note}" {
          Read ticket, note
          Produce note: string "The longer note."
          Next_Step answer
        }

        Task_Agent answer "Answer {ticket} with: {note}" {
          Read ticket, note
          Produce reply: string "The reply."
          Continue
        }

        Next_Step end
      }

      End "The replies." {
        Read replies, note, each.iterations
      }
      """
    And a test agent that answers step "extend" first with:
      """
      {"note": "note one"}
      """
    And then with:
      """
      {"note": "note two"}
      """
    And then with:
      """
      {"note": "note three"}
      """
    And the test agent answers step "answer" with:
      """
      {"reply": "reply one"}
      """
    And then with:
      """
      {"reply": 2}
      """
    And then with:
      """
      {"reply": "reply two"}
      """
    And then with:
      """
      {"reply": "reply three"}
      """
    And I have run the procedure "batch" with inputs and "--max-attempts 1":
      """
      {"tickets": ["T1", "T2", "T3"], "note": "start"}
      """
    When I resume that run of "batch"
    Then the exit code is 0
    And its "result" is:
      """
      {"replies": ["reply one", "reply two", "reply three"], "note": "start", "iterations": 3}
      """
    And the test agent was called 3 times for step "extend"
    And prompt 3 the test agent received for step "answer" contains:
      """
      Answer T2 with: note two
      """
    And prompt 3 the test agent received for step "extend" contains:
      """
      Extend this note for T3: start
      """
    When I get the JSON trace of that run
    Then its "state" is:
      """
      {"tickets": ["T1", "T2", "T3"], "note": "start", "replies": ["reply one", "reply two", "reply three"]}
      """

  @RSM-025
  Scenario: A For that fails in two of its passes is resumed twice
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Answer each ticket."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
        Task_Agent answer "Answer {ticket}" {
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
    And a test agent that answers step "answer" first with:
      """
      {"reply": 1}
      """
    And then with:
      """
      {"reply": "reply one"}
      """
    And then with:
      """
      {"reply": "reply two"}
      """
    And then with:
      """
      {"reply": 3}
      """
    And then with:
      """
      {"reply": "reply three"}
      """
    And I have run the procedure "batch" with inputs and "--max-attempts 1":
      """
      {"tickets": ["T1", "T2", "T3"]}
      """
    And I have resumed, with "--max-attempts 1", that run of "batch"
    When I resume that run of "batch"
    Then the exit code is 0
    And its "result" is:
      """
      {"replies": ["reply one", "reply two", "reply three"]}
      """
    When I trace that run
    Then the output contains these lines, one after another:
      """
      start start ok attempts=1
      answer agent failed attempts=1 pass=1
      answer agent ok attempts=1 pass=1
      answer agent ok attempts=1 pass=2
      answer agent failed attempts=1 pass=3
      answer agent ok attempts=1 pass=3
      each loop ok iterations=3 reason=items
      end end ok attempts=1
      """

  @RSM-026
  Scenario: A run that failed in a Loop inside a For goes on in the pass of both
    Given a procedure folder "drafts" with procedure.aip:
      """
      Procedure drafts "Improve a text twice for each reader."

      Start "Input." {
        readers: list "The readers."
        text: string "The text."
        Next_Step each
      }

      For each Over readers As reader, At_Most 5, Collect text Into texts {
        Loop polish 2 Times {
          Task_Agent improve "Improve for {reader}: {text}" {
            Read reader, text
            Produce text: string "The better text."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The texts." {
        Read texts, text, each.iterations
      }
      """
    And a test agent that answers step "improve" first with:
      """
      {"text": "a1"}
      """
    And then with:
      """
      {"text": "a2"}
      """
    And then with:
      """
      {"text": "b1"}
      """
    And then with:
      """
      {"text": 2}
      """
    And then with:
      """
      {"text": "b2"}
      """
    And then with:
      """
      {"text": "c1"}
      """
    And then with:
      """
      {"text": "c2"}
      """
    And I have run the procedure "drafts" with inputs and "--max-attempts 1":
      """
      {"readers": ["Ana", "Berta", "Carla"], "text": "v0"}
      """
    When I resume that run of "drafts"
    Then the exit code is 0
    And its "result" is:
      """
      {"texts": ["a2", "b2", "c2"], "text": "v0", "iterations": 3}
      """
    And prompt 5 the test agent received for step "improve" contains:
      """
      Improve for Berta: b1
      """
    And prompt 6 the test agent received for step "improve" contains:
      """
      Improve for Carla: v0
      """
    When I trace that run
    Then the output contains these lines, one after another:
      """
      start start ok attempts=1
      improve agent ok attempts=1 pass=1.1
      improve agent ok attempts=1 pass=1.2
      polish loop ok iterations=2 reason=times pass=1
      improve agent ok attempts=1 pass=2.1
      improve agent failed attempts=1 pass=2.2
      improve agent ok attempts=1 pass=2.2
      polish loop ok iterations=2 reason=times pass=2
      improve agent ok attempts=1 pass=3.1
      improve agent ok attempts=1 pass=3.2
      polish loop ok iterations=2 reason=times pass=3
      each loop ok iterations=3 reason=items
      end end ok attempts=1
      """

  @RSM-027
  Scenario: A For inside a For keeps the lists both had collected
    Given a procedure folder "teams" with procedure.aip:
      """
      Procedure teams "Greet every member of every team."

      Start "Input." {
        teams: list "The teams, each a list of names."
        Next_Step each_team
      }

      For each_team Over teams As team, At_Most 5, Collect greetings Into all_greetings {
        For each_member Over team As member, At_Most 5, Collect greeting Into greetings {
          Task_Agent greet "Greet {member}" {
            Read member
            Produce greeting: string "The greeting."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The greetings." {
        Read all_greetings
      }
      """
    And a test agent that answers step "greet" first with:
      """
      {"greeting": "Hi Ana"}
      """
    And then with:
      """
      {"greeting": "Hi Berta"}
      """
    And then with:
      """
      {"greeting": 3}
      """
    And then with:
      """
      {"greeting": "Hi Carla"}
      """
    And then with:
      """
      {"greeting": "Hi Dora"}
      """
    And I have run the procedure "teams" with inputs and "--max-attempts 1":
      """
      {"teams": [["Ana"], ["Berta", "Carla"], ["Dora"]]}
      """
    When I resume that run of "teams"
    Then the exit code is 0
    And its "result" is:
      """
      {"all_greetings": [["Hi Ana"], ["Hi Berta", "Hi Carla"], ["Hi Dora"]]}
      """
    When I get the JSON trace of that run
    Then its "state" is:
      """
      {"teams": [["Ana"], ["Berta", "Carla"], ["Dora"]], "all_greetings": [["Hi Ana"], ["Hi Berta", "Hi Carla"], ["Hi Dora"]]}
      """

  @RSM-028
  Scenario: A step after two loops reads how many passes each ran, and which loop was the last
    Given a procedure folder "count" with procedure.aip:
      """
      Procedure count "Run two loops and report on them."

      Start "Input." {
        draft: string "The draft."
        Next_Step zeta
      }

      Loop zeta 2 Times {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The better draft."
          Continue
        }

        Next_Step alpha
      }

      Loop alpha 3 Times {
        Task_Agent shorten "Shorten this draft: {draft}" {
          Read draft
          Produce draft: string "The shorter draft."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Zeta ran {zeta.iterations}, alpha ran {alpha.iterations}, the last one ran {iterations}." {
        Read draft
        Produce report: string "The report."
        Next_Step end
      }

      End "The report." {
        Read report, zeta, alpha, iterations
      }
      """
    And a test agent that always answers step "improve" with:
      """
      {"draft": "better"}
      """
    And a test agent that always answers step "shorten" with:
      """
      {"draft": "shorter"}
      """
    And a test agent that answers step "report" first with:
      """
      {"report": 1}
      """
    And then with:
      """
      {"report": "Done."}
      """
    And I have run the procedure "count" with inputs and "--max-attempts 1":
      """
      {"draft": "v0"}
      """
    When I resume that run of "count"
    Then the exit code is 0
    And its "result" is:
      """
      {"report": "Done.", "zeta": {"iterations": 2}, "alpha": {"iterations": 3}, "iterations": 3}
      """
    And prompt 2 the test agent received for step "report" contains:
      """
      Zeta ran 2, alpha ran 3, the last one ran 3.
      """

  @RSM-029
  Scenario: The passes of a For left after a resume see the loops that had exited before it, and no other
    Given a procedure folder "visits" with procedure.aip:
      """
      Procedure visits "Warm up, then visit each house."

      Start "Input." {
        houses: list "The houses."
        plan: string "The plan."
        Next_Step warm_up
      }

      Loop warm_up 2 Times {
        Task_Agent improve "Improve this plan: {plan}" {
          Read plan
          Produce plan: string "The better plan."
          Continue
        }

        Next_Step each
      }

      For each Over houses As house, At_Most 5, Collect visit Into visits {
        Task_Agent knock "Knock at {house}, number {index}, after {iterations} rounds." {
          Read house
          Produce knocked: string "How the knock went."
          Next_Step wait
        }

        Loop wait 3 Times {
          Task_Agent listen "Listen at {house}." {
            Read house
            Produce sound: string "What was heard."
            Continue
          }

          Next_Step leave
        }

        Task_Agent leave "Leave {house} after {iterations} rounds." {
          Read house
          Produce visit: string "What happened."
          Continue
        }

        Next_Step end
      }

      End "The visits." {
        Read visits, iterations
      }
      """
    And a test agent that always answers step "improve" with:
      """
      {"plan": "better"}
      """
    And a test agent that always answers step "knock" with:
      """
      {"knocked": "yes"}
      """
    And a test agent that always answers step "listen" with:
      """
      {"sound": "nothing"}
      """
    And a test agent that answers step "leave" first with:
      """
      {"visit": "one"}
      """
    And then with:
      """
      {"visit": 2}
      """
    And then with:
      """
      {"visit": "two"}
      """
    And then with:
      """
      {"visit": "three"}
      """
    And I have run the procedure "visits" with inputs and "--max-attempts 1":
      """
      {"houses": ["A", "B", "C"], "plan": "v0"}
      """
    When I resume that run of "visits"
    Then the exit code is 0
    And prompt 3 the test agent received for step "leave" contains:
      """
      Leave B after 3 rounds.
      """
    And prompt 3 the test agent received for step "knock" contains:
      """
      Knock at C, number 2, after 2 rounds.
      """
    And the test agent was called 9 times for step "listen"
    And its "result" is:
      """
      {"visits": ["one", "two", "three"], "iterations": 3}
      """

  @RSM-030
  Scenario: A Decide with History true after a resume sends the history of a run that did not fail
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
    And a test agent that answers step "rewrite" first with:
      """
      {"draft": 7}
      """
    And then with:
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
    And I have run the procedure "polish" with inputs and "--max-attempts 1":
      """
      {"draft": "Hi"}
      """
    When I resume that run of "polish"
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

  @RSM-031
  Scenario: A Loop Until is not tested again at the head of the pass it is resumed in
    Given a procedure folder "shift" with procedure.aip:
      """
      Procedure shift "Work in pairs of rounds until the work is done."

      Start "Input." {
        task: string "The task."
        Next_Step session
      }

      Loop session Until done, At_Most 3 {
        Loop pair 2 Times {
          Task_Agent work "Work on {task}." {
            Read task
            Produce done: true_or_false "Whether the work is done."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The sessions." {
        Read session.iterations
      }
      """
    And a test agent that answers step "work" first with:
      """
      {"done": true}
      """
    And then with:
      """
      {"done": "maybe"}
      """
    And then with:
      """
      {"done": true}
      """
    And I have run the procedure "shift" with inputs and "--max-attempts 1":
      """
      {"task": "T"}
      """
    When I resume that run of "shift"
    Then the exit code is 0
    And its "result" is:
      """
      {"iterations": 1}
      """
    And the test agent was called 3 times for step "work"
