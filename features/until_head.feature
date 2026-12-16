Feature: An Until that may end at its head leaves the keys only its body writes unavailable after the loop
  After a Loop the state is the state at the end of the last pass, so every key
  the body wrote is there, and "the compiler checks that every path through the
  body up to each place the loop can end writes it. One of those places is the
  head, before any pass: an Until whose answer may already exist when the loop
  is reached can end it there (2.6), and a key only the body writes is then not
  available after the loop" (AIP 0.9 spec, section 2.3, "Nothing to declare").
  Section 2.6, "Loop Until": the condition is tested "at the loop node, before
  every pass, the first included", and "An answer produced before the loop that
  already holds lets no pass run: the loop exits at its head with iterations 0".
  So when some path brings the answer to the loop (an input of Start, a step
  before the loop on any arm, the item of a loop around it at any depth, which
  every pass holds), a run may leave the loop with no pass run, and a key only
  the body writes, read after the loop, is unavailable_key: "a key is read
  where some path to the step has not produced it" (section 2.2, the table of
  codes), in a Read, in the Collect of a For around the loop or in the header
  of a later loop. The check is on whether the key may be there, not on its
  value: no value is known before a run. A run that ends the loop at its head
  has what it brought to it: the keys from before the loop, the answer itself,
  and the loop's iterations, 0; so a key that every path that brings the answer
  wrote, and every pass of the body writes too, is still readable after the
  loop.
  End keeps its exception: it "may name a key produced on some path to it"
  (section 2.2, "The state contract").
  The spec does not say which paths count for "may already exist". aipr counts
  every path of a run (docs/interpretations.md): a later pass of a Loop around
  the loop arrives with what the pass before wrote, the answer and, when the
  loop's own body wrote it, the keys that body wrote with it; a pass of a For
  arrives with nothing of another pass (section 2.6, "For: independent passes").

  @UHD-001
  Scenario: An Until on an input of Start may end at its head: a key only the body writes, read after the loop, is unavailable_key
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it is ready."

      Start "Input." {
        draft: string "The draft."
        ready: true_or_false "Whether the draft is ready as it comes."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Produce changes: string "What was changed."
          Next_Step check
        }

        Task_Agent check "Is this draft ready? {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report what was changed in the draft." {
        Read changes
        Produce report: string "The report."
        Next_Step end
      }

      End "The draft and the report." {
        Read draft, report
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:27: error unavailable_key: changes is read in report but not every path to it produces it"

  @UHD-002
  Scenario: An Until on a question of a decision taken before the loop may end at its head: the check belongs inside the loop
    Given a procedure folder "reply" with procedure.aip:
      """
      Procedure reply "Rewrite a reply until it is polite."

      Start "Input." {
        reply: string "The reply."
        Next_Step judge
      }

      Decide judge "Judge the reply." {
        Read reply
        Answer_Questions {
          polite: true_or_false "Is the reply polite?"
        }
        Produce verdict
        Next_Step soften
      }

      Loop soften Until verdict.polite, At_Most 3 {
        Task_Agent rewrite "Rewrite this reply politely: {reply}" {
          Read reply
          Produce reply: string "The rewritten reply."
          Produce note: string "What was changed."
          Next_Step rejudge
        }

        Decide rejudge "Judge the reply again." {
          Read reply
          Answer_Questions {
            polite: true_or_false "Is the reply polite?"
          }
          Produce verdict
          Continue
        }

        Next_Step send
      }

      Task_Agent send "Send the reply with a note of what was changed." {
        Read reply, note
        Produce sent: string "The message that was sent."
        Next_Step end
      }

      End "The message." {
        Read sent
      }
      """
    When I run "aipr validate reply"
    Then the exit code is 1
    And the output contains the line "procedure.aip:38: error unavailable_key: note is read in send but not every path to it produces it"

  @UHD-003
  Scenario: An answer that only one arm of a Route produces before the loop is enough: the Until may end at its head on that path
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it is ready."

      Start "Input." {
        draft: string "The draft."
        reviewed: true_or_false "Whether someone has reviewed the draft."
        Next_Step by_review
      }

      Route by_review "Take the review into account." {
        Read reviewed
        true  -> review
        false -> polish
      }

      Task_Agent review "What did the review say? Is this draft ready? {draft}" {
        Read draft
        Produce ready: true_or_false "Whether the draft is ready."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Produce changes: string "What was changed."
          Next_Step check
        }

        Task_Agent check "Is this draft ready? {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report what was changed in the draft." {
        Read changes
        Produce report: string "The report."
        Next_Step end
      }

      End "The draft and the report." {
        Read draft, report
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:39: error unavailable_key: changes is read in report but not every path to it produces it"

  @UHD-004
  Scenario: A run that ends the loop at its head keeps the keys from before the loop and the loop's iterations, and End may name a key only the body writes
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it is ready."

      Start "Input." {
        draft: string "The draft."
        ready: true_or_false "Whether the draft is ready as it comes."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Produce changes: string "What was changed."
          Next_Step check
        }

        Task_Agent check "Is this draft ready? {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report on the draft after {polish.iterations} passes: {draft}" {
        Read draft, polish.iterations
        Produce report: string "The report."
        Next_Step end
      }

      End "The report and, when a pass ran, what was changed." {
        Read report, changes
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 5 steps"

  @UHD-005
  Scenario: The answer itself is readable after the loop: a run that ends the loop at its head has it, and every pass of the body writes it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it is ready."

      Start "Input." {
        draft: string "The draft."
        reviewed: true_or_false "Whether someone has reviewed the draft."
        Next_Step by_review
      }

      Route by_review "Take the review into account." {
        Read reviewed
        true  -> review
        false -> polish
      }

      Task_Agent review "What did the review say? Is this draft ready? {draft}" {
        Read draft
        Produce ready: true_or_false "Whether the draft is ready."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Produce changes: string "What was changed."
          Next_Step check
        }

        Task_Agent check "Is this draft ready? {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report whether the draft is ready." {
        Read draft, ready
        Produce report: string "The report."
        Next_Step end
      }

      End "The draft and the report." {
        Read draft, report
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 7 steps"

  @UHD-006
  Scenario: A For that collects a key only the body of an Until inside it writes is unavailable_key, on the For: a pass may end the Until at its head
    Given a procedure folder "batch" with procedure.aip:
      """
      Procedure batch "Polish every draft that is not ready."

      Start "Input." {
        drafts: list "The drafts."
        ready: true_or_false "Whether the drafts are ready as they come."
        Next_Step each
      }

      For each Over drafts As draft, At_Most 5, Collect changes Into all_changes {
        Loop polish Until ready, At_Most 3 {
          Task_Agent improve "Improve this draft: {draft}" {
            Read draft
            Produce changes: string "What was changed."
            Next_Step check
          }

          Task_Agent check "Is the draft ready after these changes? {changes}" {
            Read changes
            Produce ready: true_or_false "Whether the draft is ready."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "What was changed in every draft." {
        Read all_changes
      }
      """
    When I run "aipr validate batch"
    Then the exit code is 1
    And the output contains the line "procedure.aip:9: error unavailable_key: changes is collected by For each but not every pass produces it"

  @UHD-007
  Scenario: A loop Over a list only the body of an earlier Until writes is unavailable_key, on the loop's line, when that Until may end at its head
    Given a procedure folder "split" with procedure.aip:
      """
      Procedure split "Split a text into parts until the parts are good, then title each part."

      Start "Input." {
        text: string "The text."
        good: true_or_false "Whether the text is fine in one piece."
        Next_Step splitting
      }

      Loop splitting Until good, At_Most 3 {
        Task_Agent cut "Split this text into parts: {text}" {
          Read text
          Produce parts: list "The parts."
          Next_Step check
        }

        Task_Agent check "Are these parts good? {parts}" {
          Read parts
          Produce good: true_or_false "Whether the parts are good."
          Continue
        }

        Next_Step each
      }

      For each Over parts As part, At_Most 9, Collect title Into titles {
        Task_Agent name "Give this part a title: {part}" {
          Read part
          Produce title: string "The title."
          Continue
        }

        Next_Step end
      }

      End "The titles." {
        Read titles
      }
      """
    When I run "aipr validate split"
    Then the exit code is 1
    And the output contains the line "procedure.aip:25: error unavailable_key: parts is the list of For each but not every path to the loop produces it"

  @UHD-008
  Scenario: An Until on the item of the loop around it may always end at its head: every pass holds the item
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Judge every ticket, then work on the ones that are not ready."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Decide judge "Judge this ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready to close?"
          }
          Produce verdict
          Continue
        }

        Next_Step again
      }

      For again Over verdicts As one, At_Most 5, Collect note Into notes {
        Loop fix Until one.ready, At_Most 2, Else_Exit {
          Task_Agent work "Work on the ticket this verdict is about: {one}" {
            Read one
            Produce progress: string "What was done."
            Continue
          }

          Next_Step log
        }

        Task_Agent log "Write a note of what was done." {
          Read progress
          Produce note: string "The note."
          Continue
        }

        Next_Step end
      }

      End "The notes." {
        Read notes
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:33: error unavailable_key: progress is read in log but not every path to it produces it"

  @UHD-009
  Scenario: On a later pass of a Loop around it, an Until whose answer only its own body writes ends at its head with what that body wrote: its keys stay available
    Given a procedure folder "report" with procedure.aip:
      """
      Procedure report "Write the sections of a report one after another, each polished until it is ready."

      Start "Input." {
        topics: list "The topic of each section."
        Next_Step each
      }

      Loop each Over topics As topic, At_Most 5 {
        Task_Agent outline "Outline a section about {topic}." {
          Read topic
          Produce outline: string "The outline."
          Next_Step polish
        }

        Loop polish Until ready, At_Most 3 {
          Task_Agent write "Write the section from this outline: {outline}" {
            Read outline
            Produce section: string "The section."
            Next_Step check
          }

          Task_Agent check "Is this section ready? {section}" {
            Read section
            Produce ready: true_or_false "Whether the section is ready."
            Continue
          }

          Next_Step file
        }

        Task_Agent file "File this section: {section}" {
          Read section
          Produce filed: string "Where the section was filed."
          Continue
        }

        Next_Step end
      }

      End "Where the last section was filed." {
        Read filed
      }
      """
    When I run "aipr validate report"
    Then the exit code is 0
    And the output contains "ok report: 6 steps"

  @UHD-010
  Scenario: A later pass of a Loop around it may bring the answer from another arm: the Until may end at its head with its body never run
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work through a queue of drafts: accept the ones marked ready, polish the others."

      Start "Input." {
        drafts: list "The drafts."
        Next_Step each
      }

      Loop each Over drafts As draft, At_Most 5 {
        Task_Agent look "Is this draft marked ready? {draft}" {
          Read draft
          Produce marked: true_or_false "Whether the draft is marked ready."
          Next_Step by_mark
        }

        Route by_mark "Accept the draft or polish it." {
          Read marked
          true  -> accept
          false -> polish
        }

        Task_Agent accept "Accept this draft as it is: {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Loop polish Until ready, At_Most 3 {
          Task_Agent improve "Improve this draft: {draft}" {
            Read draft
            Produce better: string "The improved draft."
            Next_Step check
          }

          Task_Agent check "Is this draft ready? {better}" {
            Read better
            Produce ready: true_or_false "Whether the draft is ready."
            Continue
          }

          Next_Step file
        }

        Task_Agent file "File the improved draft." {
          Read better
          Produce filed: string "Where the draft was filed."
          Continue
        }

        Next_Step end
      }

      End "The drafts." {
        Read drafts
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 1
    And the output contains the line "procedure.aip:44: error unavailable_key: better is read in file but not every path to it produces it"

  @UHD-011
  Scenario: A pass of a For around it brings nothing of another pass: the answer another arm wrote is not there, and the Until runs its body
    Given a procedure folder "queue" with procedure.aip:
      """
      Procedure queue "Work through a queue of drafts: accept the ones marked ready, polish the others."

      Start "Input." {
        drafts: list "The drafts."
        Next_Step each
      }

      For each Over drafts As draft, At_Most 5 {
        Task_Agent look "Is this draft marked ready? {draft}" {
          Read draft
          Produce marked: true_or_false "Whether the draft is marked ready."
          Next_Step by_mark
        }

        Route by_mark "Accept the draft or polish it." {
          Read marked
          true  -> accept
          false -> polish
        }

        Task_Agent accept "Accept this draft as it is: {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Loop polish Until ready, At_Most 3 {
          Task_Agent improve "Improve this draft: {draft}" {
            Read draft
            Produce better: string "The improved draft."
            Next_Step check
          }

          Task_Agent check "Is this draft ready? {better}" {
            Read better
            Produce ready: true_or_false "Whether the draft is ready."
            Continue
          }

          Next_Step file
        }

        Task_Agent file "File the improved draft." {
          Read better
          Produce filed: string "Where the draft was filed."
          Continue
        }

        Next_Step end
      }

      End "The drafts." {
        Read drafts
      }
      """
    When I run "aipr validate queue"
    Then the exit code is 0
    And the output contains "ok queue: 8 steps"

  @UHD-012
  Scenario: Two Untils in a row that may both end at their heads: a key each body writes is unavailable_key after the second
    Given a procedure folder "summary" with procedure.aip:
      """
      Procedure summary "Write a summary until it is complete, then rewrite it until it is short."

      Start "Input." {
        notes: string "The notes."
        complete: true_or_false "Whether the notes are complete without a summary."
        brief: true_or_false "Whether the notes are brief as they come."
        Next_Step drafting
      }

      Loop drafting Until complete, At_Most 3 {
        Task_Agent write "Summarize these notes: {notes}" {
          Read notes
          Produce summary: string "The summary."
          Next_Step check
        }

        Task_Agent check "Is this summary complete? {summary}" {
          Read summary
          Produce complete: true_or_false "Whether the summary is complete."
          Continue
        }

        Next_Step trimming
      }

      Loop trimming Until brief, At_Most 3 {
        Task_Agent trim "Write a shorter summary of these notes: {notes}" {
          Read notes
          Produce summary: string "The shorter summary."
          Next_Step measure
        }

        Task_Agent measure "Is this summary brief? {summary}" {
          Read summary
          Produce brief: true_or_false "Whether the summary is brief."
          Continue
        }

        Next_Step publish
      }

      Task_Agent publish "Publish the summary." {
        Read summary
        Produce url: string "Where the summary was published."
        Next_Step end
      }

      End "Where the summary was published." {
        Read url
      }
      """
    When I run "aipr validate summary"
    Then the exit code is 1
    And the output contains the line "procedure.aip:43: error unavailable_key: summary is read in publish but not every path to it produces it"

  @UHD-013
  Scenario: A fold that is the whole pass of a For: a later pass of the fold still brings the answer another arm wrote, whatever the next pass of the For starts with
    Given a procedure folder "queues" with procedure.aip:
      """
      Procedure queues "Work through every queue of drafts: accept the ones marked ready, polish the others."

      Start "Input." {
        queues: list "The queues, each a list of drafts."
        Next_Step every
      }

      For every Over queues As queue, At_Most 3 {
        Loop each Over queue As draft, At_Most 5 {
          Task_Agent look "Is this draft marked ready? {draft}" {
            Read draft
            Produce marked: true_or_false "Whether the draft is marked ready."
            Next_Step by_mark
          }

          Route by_mark "Accept the draft or polish it." {
            Read marked
            true  -> accept
            false -> polish
          }

          Task_Agent accept "Accept this draft as it is: {draft}" {
            Read draft
            Produce ready: true_or_false "Whether the draft is ready."
            Continue
          }

          Loop polish Until ready, At_Most 3 {
            Task_Agent improve "Improve this draft: {draft}" {
              Read draft
              Produce better: string "The improved draft."
              Next_Step check
            }

            Task_Agent check "Is this draft ready? {better}" {
              Read better
              Produce ready: true_or_false "Whether the draft is ready."
              Continue
            }

            Next_Step file
          }

          Task_Agent file "File the improved draft." {
            Read better
            Produce filed: string "Where the draft was filed."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The queues." {
        Read queues
      }
      """
    When I run "aipr validate queues"
    Then the exit code is 1
    And the output contains the line "procedure.aip:45: error unavailable_key: better is read in file but not every path to it produces it"

  @UHD-014
  Scenario: An Until that is the whole pass of a Loop may end every pass at its head: its keys are unavailable_key after the Loop around it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft in two rounds, each until it is ready."

      Start "Input." {
        draft: string "The draft."
        ready: true_or_false "Whether the draft is ready as it comes."
        Next_Step rounds
      }

      Loop rounds 2 Times {
        Loop polish Until ready, At_Most 3 {
          Task_Agent improve "Improve this draft: {draft}" {
            Read draft
            Produce draft: string "The improved draft."
            Produce changes: string "What was changed."
            Next_Step check
          }

          Task_Agent check "Is this draft ready? {draft}" {
            Read draft
            Produce ready: true_or_false "Whether the draft is ready."
            Continue
          }

          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report what was changed in the draft." {
        Read changes
        Produce report: string "The report."
        Next_Step end
      }

      End "The draft and the report." {
        Read draft, report
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 1
    And the output contains the line "procedure.aip:31: error unavailable_key: changes is read in report but not every path to it produces it"

  @UHD-015
  Scenario: A key the path that brings the answer wrote too is readable after the loop: every run that ends the loop at its head has it, and every pass of the body writes it
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Polish a draft until it is ready."

      Start "Input." {
        draft: string "The draft."
        reviewed: true_or_false "Whether someone has reviewed the draft."
        Next_Step by_review
      }

      Route by_review "Take the review into account." {
        Read reviewed
        true  -> review
        false -> polish
      }

      Task_Agent review "What did the review say? Is this draft ready? {draft}" {
        Read draft
        Produce ready: true_or_false "Whether the draft is ready."
        Produce changes: string "What the review asked to change."
        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Produce changes: string "What was changed."
          Next_Step check
        }

        Task_Agent check "Is this draft ready? {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report what was changed in the draft, or what the review asked to change." {
        Read changes
        Produce report: string "The report."
        Next_Step end
      }

      End "The draft and the report." {
        Read draft, report
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 7 steps"

  @UHD-016
  Scenario: An Until on the item of a loop two levels out may always end at its head too: every pass of every loop inside holds the item
    Given a procedure folder "triage" with procedure.aip:
      """
      Procedure triage "Judge every ticket, then work twice on the ones that are not ready."

      Start "Input." {
        tickets: list "The tickets."
        Next_Step each
      }

      For each Over tickets As ticket, At_Most 5, Collect verdict Into verdicts {
        Decide judge "Judge this ticket." {
          Read ticket
          Answer_Questions {
            ready: true_or_false "Is the ticket ready to close?"
          }
          Produce verdict
          Continue
        }

        Next_Step again
      }

      For again Over verdicts As one, At_Most 5 {
        Loop twice 2 Times {
          Loop fix Until one.ready, At_Most 2, Else_Exit {
            Task_Agent work "Work on the ticket this verdict is about: {one}" {
              Read one
              Produce progress: string "What was done."
              Continue
            }

            Next_Step log
          }

          Task_Agent log "Write a note of what was done." {
            Read progress
            Produce note: string "The note."
            Continue
          }

          Continue
        }

        Next_Step end
      }

      End "The tickets." {
        Read tickets
      }
      """
    When I run "aipr validate triage"
    Then the exit code is 1
    And the output contains the line "procedure.aip:34: error unavailable_key: progress is read in log but not every path to it produces it"

  @UHD-017
  Scenario: An answer only a pass of a For before the loop wrote is gone when the loop is reached: the Until runs its body, and its keys stay available
    Given a procedure folder "polish" with procedure.aip:
      """
      Procedure polish "Check every part of a draft, then polish the whole draft until it is ready."

      Start "Input." {
        draft: string "The draft."
        parts: list "The parts of the draft."
        Next_Step each
      }

      For each Over parts As part, At_Most 9 {
        Task_Agent look "Is this part ready? {part}" {
          Read part
          Produce ready: true_or_false "Whether the part is ready."
          Continue
        }

        Next_Step polish
      }

      Loop polish Until ready, At_Most 3 {
        Task_Agent improve "Improve this draft: {draft}" {
          Read draft
          Produce draft: string "The improved draft."
          Produce changes: string "What was changed."
          Next_Step check
        }

        Task_Agent check "Is this draft ready? {draft}" {
          Read draft
          Produce ready: true_or_false "Whether the draft is ready."
          Continue
        }

        Next_Step report
      }

      Task_Agent report "Report what was changed in the draft." {
        Read changes
        Produce report: string "The report."
        Next_Step end
      }

      End "The draft and the report." {
        Read draft, report
      }
      """
    When I run "aipr validate polish"
    Then the exit code is 0
    And the output contains "ok polish: 6 steps"
