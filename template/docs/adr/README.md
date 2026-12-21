# Architecture Decision Records

One file per decision that binds future work: the API contract, the data model, licence, scope, a dependency or a security rule. UI details and bug fixes do not get an ADR.

- **Write one** when the maintainer has made a decision that binds future work: copy [`0000-template.md`](0000-template.md) to `NNNN-kebab-title.md` with the next number and link it on the issue the decision affects. An issue whose work waits on a decision carries the label `waiting-on-owner`.
- **Never edit an accepted ADR's decision.** To change it, write a new ADR and set the old one's status to "superseded by NNNN".

| # | Decision | Status | Date |
|---|---|---|---|
