---
name: project-review
description: "Test a finished plan before the owner approves it: first whether the problem is clear, then whether the plan solves it, in an interview with one question at a time. Runs in a fresh session. Use on 'review project X', 'the plan is finished', 'poke holes in this plan', 'stress-test X', 'does X still make sense'. Not for opening a project (project-open) and not for code review (reviewer-chain)."
license: MIT
---

# Review a Project Plan

Read the plan as someone who knows only the page. Find where it is shaky. Ask the owner about those places, one question at
a time. You change nothing before the owner says so.

## Step 1: is your head empty?

This review works only in a fresh session. If this session wrote or discussed the plan, stop and say:

> "I helped with this plan, so I would be testing my own thinking and not the page. Type `/clear`, then
> `/project-review <project>`."

If a handoff of this project was shown when the session started, leave it aside: the page has to stand without it.

Do not go on "carefully". You would fill the gaps in the page from memory and not notice them. If the owner wants it
anyway, go on, and say in the report that the review did not start fresh.

**Or let a fresh reader do it.** When the owner asks for that, follow [cold-read.md](cold-read.md).

## Step 2: read before you ask

1. `CLAUDE.md` with the Read tool, the whole file. The start guard lets you write only after that.
2. The project page, in `wiki/projects/`, and its history page. What was decided there is settled, unless another page
   contradicts it.
3. Every page it links.
4. `wiki/index.md`, for other projects that overlap.
5. `python3 scripts/relations.py <project>`: what other pages say about it.

What you can find by reading is not a question. The owner's time goes only to decisions that are the owner's.

## Step 3: is the problem clear?

Do not judge the solution yet. From the page alone, write one line each:

- the problem
- who has it
- how we know that it is real
- what success looks like, and how it is measured
- what is not part of it

Mark each line **written** (name the section), **implied** (say where you take it from) or **missing**. A goal that only
names the solution ("build X") is not a problem.

Ask about what is not written, as in Step 5. This step is done when the owner confirms the five lines. That yes also covers
writing them into the Summary of the project page. Say so when you ask.

## Step 4: does the plan solve it?

Work this out without asking yet.

**Say it back.** For each phase, write in your own words what it builds and how it connects to the one before. A phase you
cannot say back is a blocker.

**Could someone build it?** For each phase: do I know what to build, where and how? Which choices are left open: a tool, a
data shape, what happens on an error, who decides? Each is a gap.

**Does something already do this?** Look for a phase that rebuilds what exists, a feature nobody needs yet, and a speed-up
of something nobody measured.

**What would an expert say?** Name the field the project belongs to, then answer as a top professional in it:

1. What would you do here that the plan does not do?
2. Which raw material would you start from: the data, the logs, the code, the first source?
3. Which methods and tools would you use?
4. What would show that the plan is right, other than its author or you?

Go deeper, not bigger: do not ask for more scope. When you name a standard practice, say where it comes from, or mark it
"general knowledge, not checked".

**How does it fail?** The five most likely ways that no check in the plan would catch, each with the check that would.

**Then look for:**
- a phase without a way to tell that it is done
- a later phase that needs something no earlier one makes
- an open question that is answered elsewhere, or that holds up everything else
- the Summary and the phases saying different things

Put what you found in order: first what holds up the most, not what comes first on the page.

## Step 5: the interview

**One question per turn.** Name the phase or line it is about. Give the answer you recommend with a one-line reason, worded
so that "yes" accepts it. Then wait.

After each answer, look at your list again. An answer often settles other questions: drop those. Stop when nothing that
holds up other work is open, or when the owner says it is enough. Do not invent questions to look thorough.

## Step 6: the report

1. Sum up what you both agreed on in two or three sentences, and what is still open. Ask whether it is right.
2. **What is solid:** short.
3. **What is not:** each marked **Blocker** (the plan cannot be approved with it), **Major** (fix it before its phase starts)
   or **Small**, with the section.
4. **What to change:** from the answers in the interview, nothing new.

Then ask whether to put it into the project page. On a yes, write only what was settled, and put the dated entry with the
owner's words on the history page.

Approving the plan is a separate yes. A review never moves a project from `planned` to `active`.

**Bringing it to main.** Commit the changed pages by name in this session's worktree. This session is not in the session list, so
`clearance.py` answers `wait`: tell the owner to have the wiki-agent bring the branch to main.
