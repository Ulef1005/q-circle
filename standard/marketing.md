---
title: "Marketing"
type: standard
---

# Marketing

## Summary

Stage 10 of the [q-circle standard](app-standard.md), optional. It applies to an app that has a marketing campaign: a measure, channels and outreach, released or not. The plan's moving parts are data in one file per app. Six phases run in order, each started on the owner's yes. Agents draft, the owner posts. The [marketing role](../roles/marketing.md) does the work; [Website](website.md) and [SEO](seo.md) apply only to an app with its own domain.

## The plan file

1. **One plan file per app:** `roles/marketing/<app>/marketing-<app>-plan.toml`. It is TOML, read with the standard library.
   - Its `app` key is the app's short name, and its `page` key names the app's campaign document, `roles/marketing/<app>/marketing-<app>-campaign.md`. That document links the file.
   - It is data, not a page: no frontmatter, not indexed, never published.
   - The folder may also hold `marketing-<app>-keywords.toml`, the SEO keyword clusters. The check only parses it. Any other `.toml` name in the folder is reported as a misnamed plan.
2. **Only what no API holds.** The file records what people did: posts, messages, listings, creator and site contacts, outside users. Releases, stars, traffic, issues and Discussions are read from GitHub when needed and never copied in.
3. **Tables.** Every row has a stable `id`, a TOML `date`, a `status`, a `url` where a public one exists, and a free-text `note`. A row names other rows by `id` only.

| Table | Holds |
|---|---|
| `[[channel]]` | The calendar: week, channel, rules checked |
| `[[event]]` | Something that went out or came back, with its `channel` and a `kind`: post, message, listing-live, mail, reply, coverage, site (a relaunch or major change of the public site) |
| `[[contact]]` | A creator, site or partner: `name`, `kind`, `lang`, `public_url`, `route` (email, form, forum, discord, none), `contacted`, `follow_up_due`, `outcome` |
| `[[outside_user]]` | A person other than the owner known to run the app: `handle`, `evidence` (the link), `channel` when known (`unknown` is allowed), and `counted` |

`counted` is set only by the owner: whether a person counts toward the measure is the owner's decision. `contact` and `outside_user` rows may also hold the personal fields `email`, `phone` and `address`.

4. **Personal data never goes public.**
   - The personal fields are `email`, `phone`, `address`, and every `note` of a contact or an outside user.
   - They never reach a public or exported surface: a page with `publish: true`, a public repo or remote, the generated tables, a website, a listing or a post. If your repo is public, keep personal fields out of the plan file.
   - A tool that sends a model data from the file may send the shape, counts, dates, kinds, statuses and the `name` or `handle` of a row. It never sends `email`, `phone`, `address` or a `note`. It carries a test that its model input holds none of them.
   - The marketing advisor may read the whole file. It never copies a personal field or a note into a text meant for the public.
5. **Who writes, who reads.** Only the session that holds the marketing role for the app writes the file, or else the app session, by hand. A fact the owner reports ("the post is up") is entered in `note` with the owner's words. A reply by email is summarised in `note`, never pasted whole.
6. **Generated tables, one way.** `scripts/marketing-tables.py <app>` writes the calendar, contact log and outside-user tables into the campaign document, between `<!-- generated: marketing/<app> <table> -->` and `<!-- /generated -->`. The blocks are named `calendar`, `contacts` and `outside-users`.
   - It writes only non-personal columns. Calendar: week, channel, rules checked, posted, result. Contact log: name, kind, lang, route, contacted, follow-up, outcome. Outside users: handle, date, channel, evidence, counted.
   - Data flows from the file to the page, never back. A hand edit between the markers is lost at the next run.
   - `--check` exits non-zero when the page differs from what the file would write.
7. **Removing a row is a deletion:** ask first. A finished or dropped item changes its `status` instead.
8. **The check** (`check_tree` in `scripts/marketing-tables.py`, run over your files by the tests of the repo check). It is clean before any personal field is filled in.
   - **Errors:** a personal value inside a generated block or on a `publish: true` page; an email address or phone number inside a generated block; a `publish: true` page that links a plan file; a personal field as a column of a generated table; a file that does not parse; a row without `id`, `date` or `status`; a duplicate `id`, or a reference to an `id` that does not exist; a `page` that does not resolve or does not link the file; a plan table with rows and no generated block on its page; a generated block that differs from the file.
   - **Warnings:** a post or message older than 14 days with no result; a follow-up past due; a `status`, `kind` or `route` outside the agreed set; an unknown key.
   - Judge by hand: `counted = true` with no owner decision recorded.
9. **Listings.** Before submitting to a directory or an awesome list, read its entry rules: age of the first release, licence, policy on machine-written entries. One well-known self-hosting list, for example, requires a first release more than four months old and bans machine-written submissions, so a person writes and submits it.

## The six phases

Each phase starts on the owner's approval. The owner may open a phase before the last gate closes. The open steps then continue in parallel and the early start is recorded.

| # | Phase | What happens | Gate |
|---|---|---|---|
| 1 | **Measure and landing surface** | The owner sets the measure. A baseline snapshot is taken before the first post. Positioning is written. The owner gets a checklist for the repo settings (topics, Discussions, social preview). An agent that has never seen the app cold-reads the README and landing page, and what fails is fixed. A first-try path a stranger finishes in five minutes (a demo or shipped sample data, then the install) is tested on a clean machine. A captioned walkthrough under two minutes on invented data. | Measure recorded in the owner's words; two weekly snapshots; settings done; cold read passes; try path and walkthrough linked |
| 2 | **Durable listings** | Directories, app stores and registries that keep working unattended. Rules read first. One a week. | Every planned listing submitted, or dropped with the reason |
| 3 | **The audience's own communities** | Forums and subreddits where the audience already talks. The narrowest and best informed first, the largest last, so the opening is tested before the biggest audience. Each post leads with one pain from the audience document, shows the walkthrough and links the demo before the install. The owner works the thread for two to three days. | Three community channels posted, feedback recorded, the opening rewritten at least once from it |
| 4 | **Personal outreach** | Creators, sites and partners, ranked by fit, not size. The owner writes each message, in their language, asks for an honest opinion and expects no coverage. No payment, no gifts. At most two a week; one follow-up after two weeks, then stop. The first message goes only after a phase 3 post has tested the pitch. | Ten contacted; every answer or silence recorded |
| 5 | **Launches** | The one-shot, broad channels (for a self-hosted app: a big self-hosting forum, Show HN, awesome lists). Each in its own week, citing traction from phases 3 and 4. Time gates such as project age go into the calendar. | Each posted, or skipped with the reason |
| 6 | **Dated review** | Compare the metrics with the measure on the date set in phase 1. Apply the stop rule (below). Otherwise run one more round on the single channel that brought the most real users. Product feedback goes to product. | Result recorded; the project completed, or a second round approved |

## Rules for every phase

1. **Agents draft, the owner acts.** Every post, reply, mail, listing and repo setting goes out from the owner's accounts. Agents prepare texts, checklists and code.
2. **Measure first.** No post before the measure and its stop rule are recorded. A campaign with no measure cannot be judged.
3. **Say what it is.** The first screen and every opening answer: what is it, for whom, and why not the tool they already use. An agent that has never seen the app tests it before any post.
4. **Claim only what has shipped.** Every claim is in the current release's README.
5. **One channel a week,** on the calendar in the plan file, so each result reads alone. When several things go out in one window, the calendar records it and no change is credited to one of them.
6. **One AI-disclosure line, the same everywhere.** It says how the app was built and, where the app itself calls a model, that it does.
7. **Titles say "free and open source",** never "private".
8. **Third-party names and rights.** The variation lists every foreign name, trademark and content source the app touches, the allowed wording and the disclaimer. Pictures and demos show the app's demo world only, never a person's own data.
9. **Read the channel's rules before submitting:** age, licence, self-promotion, AI policy. Record the date, the verdict and who read them. A subagent's reading stays "unverified" until the session re-reads it. Where machine-written entries are banned, the owner writes by hand. When a fetcher cannot load a page, the session may read it in a browser tool: read only, no login, no form, no vote, no post, in a new tab it closes afterwards. Otherwise the owner reads it and the session records the owner's reading in the owner's words.
10. **Feedback loop.** Every question or objection becomes a line in the feedback document. One that changes the product or the docs becomes a GitHub issue through the bot. The next opening is rewritten from the last thread's questions.
11. **Marketing has the last call on public wording:** the README, the public docs, the website, release notes and listing texts. The app session writes the change and sends it before merge. Marketing answers "ok" or names the lines to change. It judges claims (rule 4), names (rule 8) and third-party wording, not technical accuracy.
12. **Keep the owner's private life out.** No live instance, host name or personal detail in any public text.
13. **Judge a post on what its channel can show** (demo visits, questions, replies), not on installs. A self-hosted app sends nothing home, so no source shows installs.
14. **Visual brand: marketing briefs, design draws, the owner approves.** Logo, colour and type are the design role's. Marketing writes the brief: what the mark must say, who it is for, the references the owner named in the owner's words, the limits of rule 8, and what the competitors' marks already own. Marketing then checks each round against positioning, and in a row of the competitors' icons at 48 and 64 px, light and dark. Design tells the marketing session the same day, with the owner's words. Marketing records them in the decision log and updates the positioning's names section.
15. **A decision reaches every document.** When the owner decides, the marketing session corrects in the same change every marketing document that says otherwise, and moves the old text to that document's history page. At each phase gate it re-reads positioning, competitive and channels, and records the date of that reading in the campaign document.
16. **A brand or redesign milestone carries the public surfaces.** When an app with a website plans a brand or redesign milestone, the plan carries the site as its own issue with its own design round, because the screen frames do not cover the site's hero, tiles or inner pages. It also names the picture generator and a check for old image links in the README and docs pictures. The marketing session checks the plan for this before the milestone starts.
17. **An app with a website has an SEO keyword report,** `roles/marketing/<app>/marketing-<app>-seo-report.md`, written before the question pages are built. Per page: the keywords in English and the app's other languages, the intent, demand as an estimate with its evidence, who ranks, how hard it is, and the feature or docs page it ends in. Also the keyword clusters and a paid-search verdict. No invented volumes or prices per click. Every claim is tagged [seen], [snippet] or [estimate], and only shipped features appear. The pages follow [SEO](seo.md).
18. **A regular SEO and technical review,** each quarter, for an app with a website: Search Console impressions and queries (the owner sets Search Console up), indexing and sitemap errors, broken links, page speed and Core Web Vitals, titles and descriptions against the SEO guidance, and the keyword report refreshed. Findings go to product as issues. Bing's site scan has no API, so marketing runs it by hand in Bing Webmaster Tools each quarter and files its findings with the rest.

## The measure

The standard fixes the shape. The owner sets the numbers.

- **A date:** one review day, set in phase 1. A common choice is four months after the plan started.
- **Two targets:** one public count that an API returns (GitHub stars), and **outside users**: people other than the owner known to run the app, each with a link as evidence. They are the plan file's `outside_user` rows, and `counted` is the owner's alone.
- **A low bar on purpose.** A target needs a data source that exists and a bar that can be judged. 20 stars and 3 outside users is a fair first bar.
- **Tracked, not targets:** visits, demo opens, referrers, pulls.
- **Baseline and rhythm:** one snapshot before the first post, then the same snapshot every week, with the plan's events beside it.
- **Stop rule, decided with the measure:** below both targets on the date, active promotion stops, the durable listings stay, and the project moves to `completed` with the result. There is no open-ended pause.

## Done When

- [ ] The plan file parses, `page` resolves and the page links back
- [ ] The check is clean before any personal field is filled in
- [ ] Calendar, contact log and outside-user tables are generated and `--check` is clean
- [ ] The measure names the `outside_user` rows it counts
- [ ] No release, star or traffic figure is in the file
- [ ] An app with its own domain also meets [Website](website.md) and [SEO](seo.md)
