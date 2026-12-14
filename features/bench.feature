Feature: Benchmark aipr against an agent that follows the procedure as a skill
  aipr bench runs the same procedure with the same inputs N times in two arms
  and compares them. In the aipr arm, aipr runs it as "aipr run" does, with gates
  and retries. In the skill arm, one agent call gets the whole procedure.aip as a
  skill and follows it on its own. The arms take turns, one run each.

  A run succeeds when it completes and, if there is a --check script, the check
  passes on its result. The report gives, per arm, how many runs succeeded, the
  time, the agent calls and the tokens and cost read from the envelope of
  "claude -p --output-format json".

  Background:
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Escalate angry messages, answer calm ones."
        Requires python 3.10

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step by_tone
      }

      Route On by_tone "Branch on tone." {
        Read tone
        angry -> escalate
        calm  -> reply
      }

      Execute escalate "Open a ticket." {
        Read message, tone
        Run_Script scripts/escalate.py
        Produce ticket_id: integer "The ticket."
        Next_Step end
      }

      Task_Agent reply "Draft a calm reply." {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "Ticket or reply." {
        Read message, ticket_id, reply
      }
      """
    And the procedure "triage" has a script "scripts/escalate.py" that prints {"ticket_id": 7}

  @BEN-001
  Scenario: Each arm runs the procedure the number of times given
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 2 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the output is a JSON object whose "procedure" is "triage"
    And the value at "repeat" is 2
    And the value at "arms.aipr.succeeded" is 2
    And the value at "arms.skill.succeeded" is 2
    And the value at "arms.aipr.runs.1.result" is:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    And the value at "arms.aipr.runs.0" has no key "decisions"
    And the test agent was called 2 times for step "classify"
    And the test agent received the skill prompt 2 times

  @BEN-002
  Scenario: Without --repeat each arm runs five times
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the test agent was called 5 times for step "classify"
    And the test agent received the skill prompt 5 times

  @BEN-003
  Scenario: The arms take turns, an aipr run first
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    And the test agent takes 2 seconds per answer
    When I bench the procedure "triage" with inputs and "--repeat 2 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.aipr.runs.0.started_at" is 0.0
    And the value at "arms.skill.runs.0.started_at" is 2.0
    And the value at "arms.aipr.runs.1.started_at" is 4.0
    And the value at "arms.skill.runs.1.started_at" is 6.0

  @BEN-004
  Scenario: The time of an aipr run covers every attempt
    Given a test agent that answers step "classify" first with:
      """
      {"tone": "furious"}
      """
    And then with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    And the test agent takes 2 seconds per answer
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.aipr.runs.0.seconds" is 4.0
    And the value at "arms.aipr.runs.0.agent_calls" is 2
    And the value at "arms.skill.runs.0.seconds" is 2.0
    And the value at "arms.skill.runs.0.agent_calls" is 1

  @BEN-005
  Scenario: Each aipr run leaves its run file, and the skill arm leaves none
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 2":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the runs folder holds 2 run files

  @BEN-006
  Scenario: The skill prompt carries the procedure, its files, the inputs and the keys to print
    Given the procedure "triage" has aipr.toml:
      """
      [steps.classify]
      max_attempts = 2
      """
    And a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1":
      """
      {"message": "Charged twice!"}
      """
    Then the first skill prompt the test agent received contains "Skill: triage"
    And that prompt contains "Follow this procedure yourself, from Start to End."
    And that prompt contains "When you finish, print one JSON object with these keys"
    And that prompt contains:
      """
      Route On by_tone "Branch on tone." {
        Read tone
        angry -> escalate
        calm  -> reply
      }
      """
    And that prompt contains "Files: procedure.aip, scripts/escalate.py"
    And that prompt contains:
      """
      Inputs: {"message": "Charged twice!"}
      """
    And that prompt contains:
      """
      - message: string
      - ticket_id: integer
      - reply: string
      """
    And that prompt does not contain "aipr.toml"
    And that prompt does not contain "Step: classify"

  @BEN-007
  Scenario: A skill answer without a key every path produces does not complete
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the value at "arms.skill.succeeded" is 0
    And the value at "arms.skill.runs.0.ok" is false
    And the value at "arms.skill.runs.0.reason" is "missing key message"
    And the value at "arms.skill.runs.0.result" is null
    And the value at "arms.aipr.succeeded" is 1

  @BEN-008
  Scenario: A skill answer may leave out keys only some paths produce, and keys End does not read are dropped
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "reply": "Sorry about that.", "notes": "calm enough"}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.runs.0.ok" is true
    And the value at "arms.skill.runs.0.reason" is null
    And the value at "arms.skill.runs.0.result" is:
      """
      {"message": "Charged twice!", "reply": "Sorry about that."}
      """

  @BEN-009
  Scenario: A skill answer with a key of the wrong type does not complete
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": "seven"}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.runs.0.ok" is false
    And the value at "arms.skill.runs.0.reason" is "ticket_id: 'seven' is not of type integer"

  @BEN-010
  Scenario: A skill answer that is not a JSON object does not complete and is kept as text
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      I opened ticket 7.
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.runs.0.reason" is "the answer is not a JSON object"
    And the value at "arms.skill.runs.0.answer" is "I opened ticket 7."

  @BEN-011
  Scenario: A skill answer inside the claude -p envelope and a code block is understood
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"type": "result", "subtype": "success", "result": "Done.\n```json\n{\"message\": \"Charged twice!\", \"ticket_id\": 7}\n```"}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.runs.0.result" is:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """

  @BEN-012
  Scenario: An aipr run that fails gives its reason, and the bench still exits with 0
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "furious"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --max-attempts 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the value at "arms.aipr.runs.0.ok" is false
    And the value at "arms.aipr.runs.0.reason" is "rejected after 1 attempts: tone: 'furious' is not one of the labels ['angry', 'calm']"
    And the value at "arms.aipr.runs.0.result" is null
    And the value at "arms.skill.succeeded" is 1

  @BEN-013
  Scenario: The skill arm uses --skill-cmd when it is given
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --skill-cmd aipr-no-such-agent":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the output contains "skill run 1 failed: the agent command did not run"
    And the output contains "aipr: 1/1 succeeded"
    And the test agent received the skill prompt 0 times

  @BEN-014
  Scenario: A check that passes on both arms
    Given a file "bench/check_ticket.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      if payload["inputs"] != {"message": "Charged twice!"}:
          print("wrong inputs")
          sys.exit(1)
      if payload["result"].get("ticket_id") != 7:
          print(f"wrong ticket: {payload['result'].get('ticket_id')}")
          sys.exit(1)
      """
    And a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --check bench/check_ticket.py --json":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the value at "check" is "bench/check_ticket.py"
    And the value at "arms.aipr.succeeded" is 1
    And the value at "arms.skill.succeeded" is 1

  @BEN-015
  Scenario: A completed run fails when the check fails, with what the check printed
    Given a file "bench/check_ticket.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      if payload["result"].get("ticket_id") != 7:
          print(f"wrong ticket: {payload['result'].get('ticket_id')}")
          sys.exit(1)
      """
    And a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 8}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --check bench/check_ticket.py --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.runs.0.ok" is false
    And the value at "arms.skill.runs.0.reason" is "check: wrong ticket: 8"
    And the value at "arms.skill.runs.0.result" is:
      """
      {"message": "Charged twice!", "ticket_id": 8}
      """
    And the value at "arms.aipr.runs.0.ok" is true

  @BEN-016
  Scenario: The check does not run on a run that did not complete
    Given a file "bench/check_ticket.py" with:
      """
      print("the check ran")
      raise SystemExit(1)
      """
    And a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --check bench/check_ticket.py --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.runs.0.reason" is "missing key message"
    And the value at "arms.aipr.runs.0.reason" is "check: the check ran"

  @BEN-017
  Scenario: A check that is not a file is refused before any agent runs
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I bench the procedure "triage" with inputs and "--check bench/missing.py":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 3
    And the output contains "check bench/missing.py is not a file"
    And the test agent was never called

  @BEN-018
  Scenario: An invalid procedure is refused before any agent runs
    Given a procedure folder "broken" with procedure.aip:
      """
      Procedure broken "No end."

      Start "Input." {
        message: string "A message."
        Next_Step classify
      }

      Task_Agent classify "Classify this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone."
        Next_Step end
      }
      """
    And a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I bench the procedure "broken" with inputs:
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 1
    And the output contains "error missing_end"
    And the test agent was never called

  @BEN-019
  Scenario: A missing input is refused before any agent runs
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I bench the procedure "triage" with inputs:
      """
      {}
      """
    Then the exit code is 3
    And the output contains "missing input: message"
    And the test agent was never called

  @BEN-020
  Scenario: --repeat must be at least 1
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I bench the procedure "triage" with inputs and "--repeat 0":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 3
    And the output contains "--repeat must be at least 1"
    And the test agent was never called

  @BEN-021
  Scenario: Inputs that are not a JSON object are refused
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    When I bench the procedure "triage" with inputs:
      """
      ["Charged twice!"]
      """
    Then the exit code is 3
    And the output contains "--inputs must be a JSON object"
    And the test agent was never called

  @BEN-022
  Scenario: The tokens, cost and turns of an aipr run add up every attempt
    Given a test agent that answers step "classify" first with:
      """
      {"type": "result", "subtype": "success", "result": "{\"tone\": \"furious\"}", "num_turns": 1, "total_cost_usd": 0.25, "usage": {"input_tokens": 100, "output_tokens": 10, "cache_read_input_tokens": 50, "cache_creation_input_tokens": 5}}
      """
    And then with:
      """
      {"type": "result", "subtype": "success", "result": "{\"tone\": \"angry\"}", "num_turns": 3, "total_cost_usd": 0.5, "usage": {"input_tokens": 120, "output_tokens": 12, "cache_read_input_tokens": 60, "cache_creation_input_tokens": 0}}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.aipr.runs.0.input_tokens" is 220
    And the value at "arms.aipr.runs.0.output_tokens" is 22
    And the value at "arms.aipr.runs.0.cache_read_input_tokens" is 110
    And the value at "arms.aipr.runs.0.cache_creation_input_tokens" is 5
    And the value at "arms.aipr.runs.0.cost_usd" is 0.75
    And the value at "arms.aipr.runs.0.turns" is 4
    And the value at "arms.aipr.runs.0.agent_calls" is 2

  @BEN-023
  Scenario: The judge's calls count in the aipr run
    Given the procedure "triage" has aipr.toml:
      """
      [steps.classify]
      judge = "TEST_JUDGE"
      criteria = "The tone matches the message."
      """
    And a test agent that always answers step "classify" with:
      """
      {"type": "result", "subtype": "success", "result": "{\"tone\": \"angry\"}", "num_turns": 1, "total_cost_usd": 0.25, "usage": {"input_tokens": 100, "output_tokens": 10, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}
      """
    And a test judge that answers:
      """
      {"type": "result", "subtype": "success", "result": "{\"pass\": true, \"reason\": \"ok\"}", "num_turns": 1, "total_cost_usd": 0.125, "usage": {"input_tokens": 30, "output_tokens": 3, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.aipr.runs.0.input_tokens" is 130
    And the value at "arms.aipr.runs.0.output_tokens" is 13
    And the value at "arms.aipr.runs.0.cost_usd" is 0.375
    And the value at "arms.aipr.runs.0.agent_calls" is 2
    And the test judge was called 1 times

  @BEN-024
  Scenario: The skill run takes its tokens, cost and turns from its envelope
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"type": "result", "subtype": "success", "result": "{\"message\": \"Charged twice!\", \"ticket_id\": 7}", "num_turns": 7, "total_cost_usd": 0.5, "usage": {"input_tokens": 5000, "output_tokens": 400, "cache_read_input_tokens": 3000, "cache_creation_input_tokens": 200}}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.runs.0.input_tokens" is 5000
    And the value at "arms.skill.runs.0.output_tokens" is 400
    And the value at "arms.skill.runs.0.cache_read_input_tokens" is 3000
    And the value at "arms.skill.runs.0.cache_creation_input_tokens" is 200
    And the value at "arms.skill.runs.0.cost_usd" is 0.5
    And the value at "arms.skill.runs.0.turns" is 7

  @BEN-025
  Scenario: A call without the envelope leaves its run unmeasured, not at zero
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.aipr.runs.0.input_tokens" is null
    And the value at "arms.aipr.runs.0.cost_usd" is null
    And the value at "arms.aipr.runs.0.turns" is null
    And the value at "arms.aipr.runs.0.agent_calls" is 1
    And the value at "arms.aipr.measured_runs" is 0
    And the value at "arms.aipr.tokens_in_mean" is null
    And the value at "arms.aipr.cost_usd_mean" is null

  @BEN-026
  Scenario: Token and cost means cover only the measured runs, and tokens in count the cache
    Given a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that answers the skill prompt first with:
      """
      {"type": "result", "subtype": "success", "result": "{\"message\": \"Charged twice!\", \"ticket_id\": 7}", "num_turns": 5, "total_cost_usd": 0.5, "usage": {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 3000, "cache_creation_input_tokens": 200}}
      """
    And then with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 2 --json":
      """
      {"message": "Charged twice!"}
      """
    Then the value at "arms.skill.measured_runs" is 1
    And the value at "arms.skill.tokens_in_mean" is 4200.0
    And the value at "arms.skill.tokens_out_mean" is 100.0
    And the value at "arms.skill.cost_usd_mean" is 0.5
    And the value at "arms.skill.agent_calls_mean" is 1.0

  @BEN-027
  Scenario: The report has a header, one line per arm and one line per failed run
    Given a test agent that always answers step "classify" with:
      """
      {"type": "result", "subtype": "success", "result": "{\"tone\": \"angry\"}", "num_turns": 1, "total_cost_usd": 0.25, "usage": {"input_tokens": 100, "output_tokens": 10, "cache_read_input_tokens": 50, "cache_creation_input_tokens": 5}}
      """
    And a test agent that answers the skill prompt first with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    And then with:
      """
      {"ticket_id": 7}
      """
    And the test agent takes 2 seconds per answer
    When I bench the procedure "triage" with inputs and "--repeat 2":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the output contains these lines, one after another:
      """
      bench triage: repeat 2, not checked
      aipr: 2/2 succeeded, time median 2.0s mean 2.0s, per run: 1.0 agent calls, tokens in 155 out 10, cost $0.2500
      skill: 1/2 succeeded, time median 2.0s mean 2.0s, per run: 1.0 agent calls, tokens n/a, cost n/a
      skill run 2 failed: missing key message
      """

  @BEN-028
  Scenario: The report says how many runs were measured, and the median and mean differ
    Given a file "bench/check_ticket.py" with:
      """
      raise SystemExit(0)
      """
    And a test agent that answers step "classify" first with:
      """
      {"tone": "furious"}
      """
    And then with:
      """
      {"type": "result", "subtype": "success", "result": "{\"tone\": \"angry\"}", "num_turns": 1, "total_cost_usd": 0.25, "usage": {"input_tokens": 100, "output_tokens": 10, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    And the test agent takes 2 seconds per answer
    When I bench the procedure "triage" with inputs and "--repeat 3 --check bench/check_ticket.py":
      """
      {"message": "Charged twice!"}
      """
    Then the output contains these lines, one after another:
      """
      bench triage: repeat 3, checked by bench/check_ticket.py
      aipr: 3/3 succeeded, time median 2.0s mean 2.7s, per run: 1.3 agent calls, tokens in 100 out 10, cost $0.2500 (measured in 2 of 3 runs)
      """

  @BEN-029
  Scenario: With a Decide, the aipr arm counts its decisions
    Given a procedure folder "classify" with procedure.aip:
      """
      Procedure classify "Classify a customer message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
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
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}}, "usage": {"input_tokens": 300, "output_tokens": 0}}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"classification": {"billing": true}}
      """
    When I bench the procedure "classify" with inputs and "--repeat 1 --json":
      """
      {"message": "I was charged twice!"}
      """
    Then the exit code is 0
    And the value at "arms.aipr.runs.0.decisions" is 1
    And the value at "arms.aipr.decisions_mean" is 1.0
    And the value at "arms.skill.runs.0" has no key "decisions"
    And the value at "arms.skill.runs.0.ok" is true
    And the test decision model received 1 request
    And the first skill prompt the test agent received contains "- classification: object"

  @BEN-030
  Scenario: A run with no agent call spends no tokens, and the report counts its decisions
    Given a procedure folder "classify" with procedure.aip:
      """
      Procedure classify "Classify a customer message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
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
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}}, "usage": {"input_tokens": 300, "output_tokens": 0}}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"classification": {"billing": true}}
      """
    When I bench the procedure "classify" with inputs and "--repeat 1":
      """
      {"message": "I was charged twice!"}
      """
    Then the output contains the line "aipr: 1/1 succeeded, time median 0.0s mean 0.0s, per run: 0.0 agent calls, 1.0 decisions, tokens in 0 out 0, cost $0.0000"

  @BEN-031
  Scenario: A key every path produces is required even if Start does not give it, and a decision must be an object
    Given a procedure folder "classify" with procedure.aip:
      """
      Procedure classify "Classify a customer message."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is it about a charge or a refund?"
        }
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
      {"model": "d3", "answers": {"billing": {"type": "noul", "noul": 0.9}}}
      """
    And a test agent that answers the skill prompt first with:
      """
      {"message": "I was charged twice!"}
      """
    And then with:
      """
      {"classification": "billing"}
      """
    When I bench the procedure "classify" with inputs and "--repeat 2 --json":
      """
      {"message": "I was charged twice!"}
      """
    Then the value at "arms.skill.runs.0.reason" is "missing key classification"
    And the value at "arms.skill.runs.1.reason" is "classification: 'billing' is not of type object"
    And the value at "arms.aipr.succeeded" is 2

  @BEN-032
  Scenario: The skill agent works in a fresh copy of the folder, without aipr.toml, deleted afterwards
    Given the procedure "triage" has aipr.toml:
      """
      [steps.classify]
      max_attempts = 2
      """
    And a test agent that always answers step "classify" with:
      """
      {"tone": "angry"}
      """
    And a test agent that always answers the skill prompt with:
      """
      {"message": "Charged twice!", "ticket_id": 7}
      """
    When I bench the procedure "triage" with inputs and "--repeat 1":
      """
      {"message": "Charged twice!"}
      """
    Then the exit code is 0
    And the test agent answered the skill prompt in a folder that held "procedure.aip, scripts/escalate.py"
    And that folder no longer exists
    And the folder "triage" contains "aipr.toml"
