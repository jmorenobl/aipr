Feature: A Route names the values of the one answer it reads
  A Route reads one true_or_false, choice or score answer and has one branch per
  label, level or true/false (AIP 0.9 spec, section 2.1, "Steps", the Route row;
  section 6, "Clauses inside a step", the rows of Read and of "<value> -> <target>").
  The answer may be a Decide's, an Execute's, a Task_Agent's, an input of Start or
  an aggregation (section 2.2, "Routes, loops and aggregations"; section 2.4, "What
  reads them"; section 2.5), and the rule is the same for all of them: a value
  without a branch is missing_branch, a branch for a value the answer cannot take
  is unknown_label, and anything that is not an answer is condition_on_plain_value
  (section 2.2, table of codes). A route's wrong branch lines are reported once,
  together, without the missing_branch they cause (section 2.2, "One mistake, one
  error"). Labels, true and false are values, never keywords: they are written
  exactly as declared, in lowercase (section 2.1, identifiers).

  @ROU-001
  Scenario: A branch for a value an agent's choice cannot take is unknown_label
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and reply to it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry   -> end
        calm    -> end
        furious -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error unknown_label: furious is not a label of tone (angry, calm)"

  @ROU-002
  Scenario: The number of a level is not a value of a script's score
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Measure how urgent a message is and branch on it."
        Requires python 3.10

      Start "Input." {
        message: string "The customer's message."
        Next_Step measure
      }

      Execute measure "Measure how urgent the message is." {
        Read message
        Run_Script scripts/measure.py
        Produce urgency: score [low, medium, high] "How urgent the message is."
        Next_Step pick
      }

      Route pick "Branch on the urgency." {
        Read urgency
        low    -> end
        medium -> end
        high   -> end
        2      -> end
      }

      End "The urgency." {
        Read urgency
      }
      """
    And the procedure "triage" has a script "scripts/measure.py" that prints {"urgency": "high"}
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:21: error unknown_label: 2 is not a label of urgency (low, medium, high)"

  @ROU-003
  Scenario: A misspelt branch on an input is unknown_label, without the missing_branch it causes
    Given a procedure folder "intake" with procedure.aip:
      """
      Procedure intake "Send a request where its channel says."

      Start "Input." {
        request: string "The request."
        channel: choice [email, phone] "How the request arrived."
        Next_Step by_channel
      }

      Route by_channel "Branch on the channel." {
        Read channel
        email -> write
        fone  -> end
      }

      Task_Agent write "Write an answer to this request: {request}" {
        Read request
        Produce answer: string "The answer."
        Next_Step end
      }

      End "The request." {
        Read request
      }
      """
    When I run "aipr validate intake"
    Then the exit code is 1
    And the output contains the line "procedure.aip:12: error unknown_label: fone is not a label of channel (email, phone)"
    And the output does not contain "missing_branch"

  @ROU-004
  Scenario: A branch for a value an aggregation cannot take is unknown_label
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Check a draft and publish it when every check holds."

      Start "Input." {
        draft: string "The draft."
        Next_Step check
      }

      Task_Agent check "Check this draft: {draft}" {
        Read draft
        Produce polite: true_or_false "Whether the draft is polite."
        Next_Step summarize
      }

      Aggregate summarize "Every check holds." {
        Read polite
        Aggregations {
          all_hold: All polite
        }
        Produce summary
        Next_Step by_summary
      }

      Route by_summary "Branch on the summary." {
        Read summary.all_hold
        true  -> end
        false -> end
        maybe -> end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unknown_label: maybe is not a label of summary.all_hold (true, false)"

  @ROU-005
  Scenario: yes and no are not the values of an agent's true_or_false answer, and are reported once
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Check a draft and rewrite it when it is not polite."

      Start "Input." {
        draft: string "The draft."
        Next_Step check
      }

      Task_Agent check "Check this draft: {draft}" {
        Read draft
        Produce polite: true_or_false "Whether the draft is polite."
        Next_Step by_polite
      }

      Route by_polite "Branch on the check." {
        Read polite
        yes -> end
        no  -> rewrite
      }

      Task_Agent rewrite "Rewrite this draft politely: {draft}" {
        Read draft
        Produce rewritten: string "The rewritten draft."
        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:16: error unknown_label: yes, no are not labels of polite (true, false)"
    And the output does not contain "missing_branch"

  @ROU-006
  Scenario: Several wrong branches on a decision's answer are one unknown_label that lists them
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "What is the tone of the message?"
        }
        Produce classification
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read classification.tone
        angry   -> end
        furious -> end
        calm    -> end
        sad     -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error unknown_label: furious, sad are not labels of classification.tone (angry, calm)"

  @ROU-007
  Scenario: A wrong branch on a decision's true_or_false answer hides the missing_branch it causes
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Ask whether a message is about billing and branch on it."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          billing: true_or_false "Is the message about billing?"
        }
        Produce classification
        Next_Step by_billing
      }

      Route by_billing "Branch on the answer." {
        Read classification.billing
        true  -> end
        maybe -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:20: error unknown_label: maybe is not a label of classification.billing (true, false)"
    And the output does not contain "missing_branch"

  @ROU-008
  Scenario: TRUE is not a value of a script's true_or_false answer
    Given a procedure folder "gate" with procedure.aip:
      """
      Procedure gate "Test a draft and publish it when it passes."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step test
      }

      Execute test "Test the draft." {
        Read draft
        Run_Script scripts/test.py
        Produce passed: true_or_false "Whether the draft passed."
        Next_Step by_test
      }

      Route by_test "Branch on the test." {
        Read passed
        TRUE  -> end
        false -> end
      }

      End "The draft." {
        Read draft
      }
      """
    And the procedure "gate" has a script "scripts/test.py" that prints {"passed": true}
    When I run "aipr validate gate"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error unknown_label: TRUE is not a label of passed (true, false)"
    And the output does not contain "missing_branch"

  @ROU-009
  Scenario: A label written in another case is not the label
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        Angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:16: error unknown_label: Angry is not a label of tone (angry, calm)"
    And the output does not contain "missing_branch"

  @ROU-010
  Scenario: A Route on an agent's true_or_false answer needs a branch for false
    Given a procedure folder "review" with procedure.aip:
      """
      Procedure review "Check a draft and publish it when it is polite."

      Start "Input." {
        draft: string "The draft."
        Next_Step check
      }

      Task_Agent check "Check this draft: {draft}" {
        Read draft
        Produce polite: true_or_false "Whether the draft is polite."
        Next_Step by_polite
      }

      Route by_polite "Branch on the check." {
        Read polite
        true -> end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate review"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error missing_branch: by_polite has no branch for false of polite"

  @ROU-011
  Scenario: A confidence check is not a branch of a Route on a script's true_or_false answer
    Given a procedure folder "gate" with procedure.aip:
      """
      Procedure gate "Test a draft and publish it when it passes."
        Requires python 3.10

      Start "Input." {
        draft: string "The draft."
        Next_Step test
      }

      Execute test "Test the draft." {
        Read draft
        Run_Script scripts/test.py
        Produce passed: true_or_false "Whether the draft passed."
        Next_Step by_test
      }

      Route by_test "Branch on the test." {
        Read passed
        Confidence_Below 0.6 -> end
        false -> end
      }

      End "The draft." {
        Read draft
      }
      """
    And the procedure "gate" has a script "scripts/test.py" that prints {"passed": true}
    When I run "aipr validate gate"
    Then the exit code is 1
    And the output contains the line "procedure.aip:17: error missing_branch: by_test has no branch for true of passed"

  @ROU-012
  Scenario: A Route on a true_or_false input needs a branch for true
    Given a procedure folder "intake" with procedure.aip:
      """
      Procedure intake "Answer a request, at once when it is urgent."

      Start "Input." {
        request: string "The request."
        urgent: true_or_false "Whether the request is urgent."
        Next_Step by_urgent
      }

      Route by_urgent "Branch on the urgency." {
        Read urgent
        false -> end
      }

      End "The request." {
        Read request
      }
      """
    When I run "aipr validate intake"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error missing_branch: by_urgent has no branch for true of urgent"

  @ROU-013
  Scenario: A missing branch is reported, not the step it leaves unreached
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and soothe an angry customer."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        calm -> end
      }

      Task_Agent soothe "Soothe the customer who wrote this: {message}" {
        Read message
        Produce reply: string "The reply."
        Next_Step end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error missing_branch: by_tone has no branch for angry of tone"
    And the output does not contain "unreachable_step"

  @ROU-014
  Scenario: A Route with no branch at all lacks every branch
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [calm, angry] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error missing_branch: by_tone has no branch for calm, angry of tone"
    And the output does not contain "unreachable_step"

  @ROU-015
  Scenario: A Route on an agent's plain string is condition_on_plain_value
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: string "The tone of the message, angry or calm."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error condition_on_plain_value: tone is not an answer and a Route cannot branch on it"

  @ROU-016
  Scenario: A Route on a boolean input is condition_on_plain_value, even with true and false branches
    Given a procedure folder "intake" with procedure.aip:
      """
      Procedure intake "Answer a request, at once when it is urgent."

      Start "Input." {
        request: string "The request."
        urgent: boolean "Whether the request is urgent."
        Next_Step by_urgent
      }

      Route by_urgent "Branch on the urgency." {
        Read urgent
        true  -> end
        false -> end
      }

      End "The request." {
        Read request
      }
      """
    When I run "aipr validate intake"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error condition_on_plain_value: urgent is not an answer and a Route cannot branch on it"

  @ROU-017
  Scenario: A Route reads the answer and no further: its value is a plain string
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice [angry, calm] "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone.value
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:15: error condition_on_plain_value: tone.value is not an answer and a Route cannot branch on it"

  @ROU-018
  Scenario: A Route on the list a For collected from answers is condition_on_plain_value
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Classify every message and branch on the tones."

      Start "Input." {
        messages: list "The messages."
        Next_Step each
      }

      For each Over messages As message, At_Most 5, Collect tone Into tones {
        Task_Agent classify "Classify the tone of this message: {message}" {
          Read message
          Produce tone: choice [angry, calm] "The tone of the message."
          Continue
        }

        Next_Step by_tones
      }

      Route by_tones "Branch on the tones." {
        Read tones
        angry -> end
        calm  -> end
      }

      End "The tones." {
        Read tones
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:19: error condition_on_plain_value: tones is not an answer and a Route cannot branch on it"

  @ROU-019
  Scenario: A Route on the item of a loop is condition_on_plain_value
    Given a procedure folder "notes" with procedure.aip:
      """
      Procedure notes "Apply the review notes worth applying."

      Start "Input." {
        draft: string "The draft."
        notes: list "The review notes."
        Next_Step apply
      }

      Loop apply Over notes As note, At_Most 5 {
        Route by_note "Branch on the note." {
          Read note
          true  -> edit
          false -> Continue
        }

        Task_Agent edit "Apply this note to the draft: {note}" {
          Read draft, note
          Produce draft: string "The edited draft."
          Continue
        }

        Next_Step end
      }

      End "The draft." {
        Read draft
      }
      """
    When I run "aipr validate notes"
    Then the exit code is 1
    And the output contains the line "procedure.aip:11: error condition_on_plain_value: note is not an answer and a Route cannot branch on it"

  @ROU-020
  Scenario: A choice declared without labels is question_labels, not the unknown_label of the Route on it
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Task_Agent classify "Classify the tone of this message: {message}" {
        Read message
        Produce tone: choice "The tone of the message."
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read tone
        angry -> end
        calm  -> end
      }

      End "The tone." {
        Read tone
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:10: error question_labels: tone: a choice key needs at least two labels"
    And the output does not contain "unknown_label"

  @ROU-021
  Scenario: A Route does not read the confidence of a decision's answer
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Classify a message and branch on its tone."

      Start "Input." {
        message: string "The customer's message."
        Next_Step classify
      }

      Decide classify "Classify the message." {
        Read message
        Answer_Questions {
          tone: choice [angry, calm] "What is the tone of the message?"
        }
        Produce classification
        Next_Step by_tone
      }

      Route by_tone "Branch on the tone." {
        Read classification.tone.confidence
        angry -> end
        calm  -> end
      }

      End "The classification." {
        Read classification
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:18: error condition_on_plain_value: classification.tone.confidence is not an answer and a Route cannot branch on it"
