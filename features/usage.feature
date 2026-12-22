Feature: The run file keeps what each agent call used
  Each attempt of a Task_Agent step keeps the tokens and cost of its call under
  "usage", and those of its judge under "judge_usage". A rejected attempt keeps
  them too: it was paid for. A call that was not measured has no such key, so "not
  measured" is never read as zero.

  Background:
    Given the fixture procedure "billing-support-agent" from the AIP repository
    And a library agent that gives these answers:
      | step   | answer                                         | input_tokens | cost_usd |
      | triage | {"billing": true, "tone": "furious"}           | 100          | 0.002    |
      | triage | {"billing": true, "tone": "calm"}              | 120          | 0.003    |
      | reply  | {"reply": "The duplicate charge is refunded."} |              |          |

  @USG-001
  Scenario: Each attempt keeps its own usage, the rejected one included
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then attempt 1 of step "triage" in the run file of "case-1" used 100 input tokens and 0.002 USD
    And attempt 2 of step "triage" in the run file of "case-1" used 120 input tokens and 0.003 USD

  @USG-002
  Scenario: A call that was not measured has no usage, beside one that was
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then attempt 2 of step "triage" in the run file of "case-1" used 120 input tokens and 0.003 USD
    And attempt 1 of step "reply" in the run file of "case-1" has no "usage"

  @USG-003
  Scenario: The judge's usage is kept apart from the agent's
    Given the procedure "billing-support-agent" has aipr.toml:
      """
      [steps.reply]
      judge = "judge-model"
      criteria = "The reply is polite."
      """
    And a library judge that accepts every answer using 40 input tokens and an unknown cost
    When I run "billing-support-agent" through the library as run "case-1" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then attempt 1 of step "reply" in the run file of "case-1" has no "usage"
    And the judge of attempt 1 of step "reply" in the run file of "case-1" used 40 input tokens and an unknown cost

  @USG-004
  Scenario: aipr run keeps what the envelope of claude -p reports, and the trace does not change
    Given a test agent that answers step "triage" with:
      """
      {"type": "result", "subtype": "success", "result": "{\"billing\": true, \"tone\": \"calm\"}", "num_turns": 1, "total_cost_usd": 0.25, "usage": {"input_tokens": 100, "output_tokens": 10, "cache_read_input_tokens": 50, "cache_creation_input_tokens": 5}}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": "The duplicate charge is refunded."}
      """
    And I have run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    When I get the JSON trace of that run
    Then attempt 1 of step "triage" in the run file of that run has "usage":
      """
      {"input_tokens": 100, "output_tokens": 10, "cache_read_input_tokens": 50, "cache_creation_input_tokens": 5, "cost_usd": 0.25}
      """
    And attempt 1 of step "reply" in the run file of that run has no "usage"
    And the trace entry of step "triage" has "log":
      """
      [{"answer": {"billing": true, "tone": "calm"}, "rejection": null}]
      """

  @USG-005
  Scenario: A token count that the envelope does not give is null, never zero
    Given a test agent that answers step "triage" with:
      """
      {"type": "result", "subtype": "success", "result": "{\"billing\": true, \"tone\": \"calm\"}", "num_turns": 1, "total_cost_usd": 0.25, "usage": {"input_tokens": 100}}
      """
    And the test agent answers step "reply" with:
      """
      {"reply": "The duplicate charge is refunded."}
      """
    When I run the procedure "billing-support-agent" with inputs:
      """
      {"message": "I was charged twice"}
      """
    Then the exit code is 0
    And attempt 1 of step "triage" in the run file of that run has "usage":
      """
      {"input_tokens": 100, "output_tokens": null, "cache_read_input_tokens": null, "cache_creation_input_tokens": null, "cost_usd": 0.25}
      """
