# A Cold Read by a Fresh Reader

Only when the owner asks for it. A separate reader that knows nothing about the conversation does Steps 2 to 4 of the
review. You pass its questions on.

1. Run these yourself, because the reader cannot run commands:

   ```bash
   python3 scripts/relations.py <project>
   git log --oneline -20 -- wiki/projects/<project>.md wiki/projects/history/<project>-history.md
   ```

2. Start the agent `role-advisor`, on a different model from yours if you can, with the brief below and nothing else.
   **Part 1** is the problem. Pass its questions to the owner, one at a time, and write the confirmed five lines into the
   project page. **Part 2** is the plan: start the agent again, with those lines in the brief.
3. An agent that fails or returns nothing has not reviewed anything. Try once more, then say "the cold read did not run" and
   offer the review in a fresh session.
4. Go on with Step 5 of the review. Pass the reader's questions on as it wrote them, with its recommendations. In the
   report, say which came from the reader and which from you.

## The brief

```
You review the plan of the project "<project>" in this folder: <root>. You did
not help to write it. Your value is that you know only what the files say. You
may read every file here. You change nothing.

Read .claude/skills/project-review/SKILL.md.
Part 1: do its Steps 2 and 3. Return the five lines with their marks, and your
questions.
Part 2 (only when the confirmed lines are given here: <lines>): do its Steps 2
and 4.
You cannot run commands or ask the owner. The output of the commands is below,
and your questions go into the report.

The project page is wiki/projects/<project>.md, its history is
wiki/projects/history/<project>-history.md. What was decided there is settled,
unless another file contradicts it: then say which.

What you can find by reading is not a question: answer it, and name the file.
Mark what you could not confirm "unverified", and your own judgement "opinion".

What other pages say about the project:
<output of relations.py>

Its recent commits:
<output of git log>

Report:
- Findings, each marked Blocker, Major or Small, with the section.
- Questions for the owner: at most 8, first the ones that hold up the most.
  Each with your recommendation in one line and the files behind it.
- What you answered by reading, with the files.
- What is solid, in short.
```
