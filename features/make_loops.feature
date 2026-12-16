Feature: The language reference of aipr make teaches the loop a check and its fix need
  The reference aipr make hands its agent (features/make_reference.feature)
  said that no step leads back to one that already ran and did not say what
  does: a loop. An agent asked for "check it and, while it fails, fix it, at
  most three times" wrote the passes out one after another, each with its own
  keys and the last fix unchecked. The reference now teaches one form of loop,
  Loop <name> Until <key>, At_Most <n>, in what aipr validates of it: the
  block, Continue and the exit line (AIP 0.9 spec, section 2.6, "The body" and
  the paragraph on the exit line; features/loop.feature, features/flow.feature),
  the condition and the cap with Else_Exit (section 2.6, "The forms" and "Loop
  Until: a condition on one answer"; features/until.feature), a key a pass
  writes again (section 2.3) and the way a check and its fix are written
  (section 2.6: the check inside the loop, and a cap reached after a fix
  leaves that fix unchecked). For, Times, the fold, Collect, index and
  iterations, Decide and Aggregate are valid AIP that aipr validates and runs;
  the reference does not teach them.

  As in features/make_reference.feature, the scenarios fix the statements
  they quote and the example whole: the third example procedure is here as
  text, the prompt carries it line by line, aipr validate accepts it, and a
  run takes it through its loop with the script the reference shows.

  Background:
    Given a test agent that answers step "make" with the files of fixture "greet-valid"

  @MKL-001
  Scenario: The reference says how a loop is written, when it ends and how a check and its fix go in it
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "A step that must run again is written inside a loop"
    And that prompt contains "Loop <name> Until <key>, At_Most <n> { <steps> Next_Step <step> }"
    And that prompt contains "A step outside the loop goes to it with Next_Step <name>, and each pass begins with the step written first in the block"
    And that prompt contains "Continue ends the pass"
    And that prompt contains "No step of the block goes to a step outside it, not even to end, and no step outside goes to a step inside; End is never written in a block"
    And that prompt contains "The block closes with its exit line, Next_Step <step>"
    And that prompt contains "Until names a true_or_false key that a step of the block produces"
    And that prompt contains "Until <key> == <label>"
    And that prompt contains "the steps left in that pass do not run"
    And that prompt contains "At_Most <n> is required: when n passes have run without it the run fails"
    And that prompt contains "(At_Most <n>, Else_Exit)"
    And that prompt contains "each pass writes it again"
    And that prompt contains "Write a check and its fix as one loop: the check first, then the fix, which ends in Continue"
    And that prompt contains "the pass that reaches the cap ends with a fix nothing checks"
    And that prompt contains "At_Most n+1 checks n fixes"

  @MKL-002
  Scenario: The third example of the reference, a check and its fix in a Loop Until, validates
    Given a procedure folder "tweet" with procedure.aip:
      """
      Procedure launch_tweet "Announce a product in a tweet that passes a check."
        Requires python 3.10

      Start "The product to announce." {
        product: string "The name of the product."
        Next_Step write
      }

      Task_Agent write "Write a tweet that announces {product}." {
        Read product
        Produce tweet: string "The text of the tweet."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Exit {
        Execute check "Check that the tweet names the product and is short enough." {
          Read product, tweet
          Run_Script scripts/check.py
          Produce passed: true_or_false "Whether the tweet passes the check.",
                  problems: string "What is wrong with the tweet."
          Next_Step fix
        }

        Task_Agent fix "Revise this tweet about {product}: {tweet} Fix these problems: {problems}" {
          Read product, tweet, problems
          Produce tweet: string "The revised tweet."
          Continue
        }

        Next_Step end
      }

      End "The tweet, and whether its last check passed." {
        Read tweet, passed
      }
      """
    And a file "tweet/scripts/check.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      product = payload["state"]["product"]
      tweet = payload["state"]["tweet"]
      problems = []
      if product not in tweet:
          problems.append("It does not name " + product + ".")
      if len(tweet) > 280:
          problems.append("It is longer than 280 characters.")
      print(json.dumps({"passed": not problems, "problems": " ".join(problems)}))
      """
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Greet a person by name"
    And that prompt contains:
      """
      Procedure launch_tweet "Announce a product in a tweet that passes a check."
        Requires python 3.10

      Start "The product to announce." {
        product: string "The name of the product."
        Next_Step write
      }

      Task_Agent write "Write a tweet that announces {product}." {
        Read product
        Produce tweet: string "The text of the tweet."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Exit {
        Execute check "Check that the tweet names the product and is short enough." {
          Read product, tweet
          Run_Script scripts/check.py
          Produce passed: true_or_false "Whether the tweet passes the check.",
                  problems: string "What is wrong with the tweet."
          Next_Step fix
        }

        Task_Agent fix "Revise this tweet about {product}: {tweet} Fix these problems: {problems}" {
          Read product, tweet, problems
          Produce tweet: string "The revised tweet."
          Continue
        }

        Next_Step end
      }

      End "The tweet, and whether its last check passed." {
        Read tweet, passed
      }
      """
    And running "aipr validate tweet" exits with code 0

  @MKL-003
  Scenario: The reference shows the script of the third example
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And the prompt the test agent received for step "make" contains "Greet a person by name"
    And that prompt contains:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      product = payload["state"]["product"]
      tweet = payload["state"]["tweet"]
      problems = []
      if product not in tweet:
          problems.append("It does not name " + product + ".")
      if len(tweet) > 280:
          problems.append("It is longer than 280 characters.")
      print(json.dumps({"passed": not problems, "problems": " ".join(problems)}))
      """

  @MKL-004
  Scenario: The third example runs: the loop ends at the check that passes, and the fix rewrote the tweet
    Given a procedure folder "tweet" with procedure.aip:
      """
      Procedure launch_tweet "Announce a product in a tweet that passes a check."
        Requires python 3.10

      Start "The product to announce." {
        product: string "The name of the product."
        Next_Step write
      }

      Task_Agent write "Write a tweet that announces {product}." {
        Read product
        Produce tweet: string "The text of the tweet."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Exit {
        Execute check "Check that the tweet names the product and is short enough." {
          Read product, tweet
          Run_Script scripts/check.py
          Produce passed: true_or_false "Whether the tweet passes the check.",
                  problems: string "What is wrong with the tweet."
          Next_Step fix
        }

        Task_Agent fix "Revise this tweet about {product}: {tweet} Fix these problems: {problems}" {
          Read product, tweet, problems
          Produce tweet: string "The revised tweet."
          Continue
        }

        Next_Step end
      }

      End "The tweet, and whether its last check passed." {
        Read tweet, passed
      }
      """
    And a file "tweet/scripts/check.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      product = payload["state"]["product"]
      tweet = payload["state"]["tweet"]
      problems = []
      if product not in tweet:
          problems.append("It does not name " + product + ".")
      if len(tweet) > 280:
          problems.append("It is longer than 280 characters.")
      print(json.dumps({"passed": not problems, "problems": " ".join(problems)}))
      """
    And the test agent answers step "write" with:
      """
      {"tweet": "It is here."}
      """
    And the test agent answers step "fix" with:
      """
      {"tweet": "Lumen is here."}
      """
    When I run the procedure "tweet" with inputs:
      """
      {"product": "Lumen"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"tweet": "Lumen is here.", "passed": {"value": true}}
      """
    And the test agent was called 1 times for step "fix"
    And the prompt the test agent received for step "fix" contains "Fix these problems: It does not name Lumen."

  @MKL-005
  Scenario: The third example at its cap: Else_Exit leaves by the exit line with a fix nothing checked
    Given a procedure folder "tweet" with procedure.aip:
      """
      Procedure launch_tweet "Announce a product in a tweet that passes a check."
        Requires python 3.10

      Start "The product to announce." {
        product: string "The name of the product."
        Next_Step write
      }

      Task_Agent write "Write a tweet that announces {product}." {
        Read product
        Produce tweet: string "The text of the tweet."
        Next_Step revise
      }

      Loop revise Until passed, At_Most 3, Else_Exit {
        Execute check "Check that the tweet names the product and is short enough." {
          Read product, tweet
          Run_Script scripts/check.py
          Produce passed: true_or_false "Whether the tweet passes the check.",
                  problems: string "What is wrong with the tweet."
          Next_Step fix
        }

        Task_Agent fix "Revise this tweet about {product}: {tweet} Fix these problems: {problems}" {
          Read product, tweet, problems
          Produce tweet: string "The revised tweet."
          Continue
        }

        Next_Step end
      }

      End "The tweet, and whether its last check passed." {
        Read tweet, passed
      }
      """
    And a file "tweet/scripts/check.py" with:
      """
      import json
      import sys

      payload = json.load(sys.stdin)
      product = payload["state"]["product"]
      tweet = payload["state"]["tweet"]
      problems = []
      if product not in tweet:
          problems.append("It does not name " + product + ".")
      if len(tweet) > 280:
          problems.append("It is longer than 280 characters.")
      print(json.dumps({"passed": not problems, "problems": " ".join(problems)}))
      """
    And the test agent answers step "write" with:
      """
      {"tweet": "It is here."}
      """
    And a test agent that always answers step "fix" with:
      """
      {"tweet": "Still here."}
      """
    When I run the procedure "tweet" with inputs:
      """
      {"product": "Lumen"}
      """
    Then the exit code is 0
    And its "result" is:
      """
      {"tweet": "Still here.", "passed": {"value": false}}
      """
    And the test agent was called 3 times for step "fix"

  @MKL-006
  Scenario: The loop section closes the reference: its paragraphs, one procedure and one script, and nothing after it
    When I run make with the description "Greet a person by name" into "greet"
    Then the exit code is 0
    And prompt 1 the test agent received for step "make" contains:
      """
      so At_Most n+1 checks n fixes.

      A third procedure that validates checks a tweet and fixes it in a loop:

      Procedure launch_tweet "Announce a product in a tweet that passes a check."
      """
    And that prompt contains:
      """
        Read tweet, passed
      }

      The script of its check, scripts/check.py:

      import json
      """
    And that prompt contains:
      """
      print(json.dumps({"passed": not problems, "problems": " ".join(problems)}))

      Answer with one JSON object:
      """
