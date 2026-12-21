---
name: reviewer-chain
description: "Have a second model review a change before it lands, then check each of its findings against the code. Works on a commit, a range or what is staged, in any of your repos. Use on 'review this change', 'review my last commit', 'review before landing', 'get a second opinion on this code', '/reviewer-chain'. It does not replace the tests. Not for reviewing a plan (project-review)."
license: MIT
---

# Review a Change

A model reads its own code with the same blind spots it wrote it with. So another one reviews it, with read tools only.
Which models, and in which order, is in `scripts/model-chains.toml` and nowhere else.

## Step 1: what to review, and who wrote it

- **Repo:** your session's repo, unless the owner names another.
- **Target:** what the owner names. Otherwise `staged` if something is staged, else `HEAD`. A branch is `main..HEAD`.
- **Author:** the model family that wrote the code. It is `claude` for what you wrote yourself. `coder-chain.py` prints the
  family for a draft. The review skips models of that family.

## Step 2: run it in the background

Put the text of the issue and its slices into a file outside the repo. The reviewer then also reports where the change
departs from it. The code and this file go to the provider of the model that answers, so no private data goes in.

```bash
python3 scripts/reviewer-chain.py <repo> <target> --author <family> --context <file>
```

Start it with the Bash tool's `run_in_background`, never with `&` or `nohup`. The commit guard blocks any other start. It
takes 5 to 20 minutes for each model it tries. Go on with other work; you are told when it ends.

| Exit code | Meaning |
|---|---|
| 0 | A reviewer answered. The output names it and the file with the findings |
| 2 | Wrong repo or target, or nothing to review |
| 76 | No reviewer was left: each failed, or was of the author's family. Ask the owner what to do. Do not put another model in its place |

Exit 76 is normal when you have only Claude and Claude wrote the code. The owner can allow a Claude model to review it: run
the same command without `--author`, and say so in the pull request.

## Step 3: check every finding

A finding is a claim. Open the file and the line it names, then decide:

- **Real:** fix it, with a test that would have caught it.
- **Real, but meant that way:** say why.
- **Wrong:** say what the code does instead.

Never pass the raw list on as a verdict, and never change code because of a finding you did not check. "No findings" does
not mean that the code is right. If the reviewer says that it could not check something, that part is not reviewed.

## Step 4: once more, or done

If you changed more than a few lines, review the new part. Write the findings of the last round and what you did about each
into a file and pass it with `--previous <file>`, so the reviewer checks the fixes and does not start from nothing. Go on while the findings are real bugs, up to four rounds. Stop
after two rounds that only argue about design, and take the simpler way.

Say in the pull request which model reviewed it, what it found and what you did about it.
