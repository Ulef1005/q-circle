---
title: "<Role>"
type: role
created: YYYY-MM-DD
---

# <Role>

## Summary

<What the role is for.>

## Role

- **Purpose:** <the question this role answers>
- **Kind:** <advisor (anyone may ask it) or own (one session holds it)>
- **Aliases:** `<role>`, `<another name people use for it>`
- **Default model:** <the model it runs on>
- **Works with:** <the other roles, and what passes between them>

## Artifacts

| Subject | Reads | Writes |
|---|---|---|

## Limits

| Limit | Held by |
|---|---|
| <What the role never does> | <a script, a permission, or only this rule> |

## Storage

- **Variation:** `roles/<role>/<app>/<role>-<app>.md`
- **Decision log:** `roles/<role>/<app>/<role>-<app>-log.md`

## Start Prompt

### Advisor

The `ask-role` skill fills in `<app>`. Leave this part out when the kind is `own`.

```
You are the <role> advisor for <app>. Your goal: <goal>.

Read, besides the role's own pages: <pages>.

Answer with: <what an answer holds>.
```

## As a Session's Own Role

The session is named `<app>-<role>`.

- **Writes:** <its files>
- **Through others:** <what goes through another session>
- **Never:** <what it does not touch>

**Start Prompt role line:**

```
You hold the <role> role for <app>, as the <session-name> session (roles/<role>.md). Your goal is <goal>.
```
