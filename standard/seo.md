---
title: "SEO"
type: standard
---

# SEO

## Summary

How an app's own website is built to be found: titles, descriptions, slugs, question pages, sitemap, canonical domain, structured data, internal links and other languages. It is the guidance behind the keyword report and the quarterly SEO review (rules 17 and 18 of [Marketing](marketing.md)) and extends the search part of [Website](website.md). It applies to an app with its own domain.

## Rules

1. **Titles and descriptions.** A page title is at most 60 characters including the site suffix. It names what the page is and for whom, and leads with what a searcher types. A meta description is one or two plain sentences that say what the visitor gets. The social preview carries the same wording.
2. **Slugs.** Short, lower case, hyphenated, in the page's language. Never changed once published: a change needs a redirect.
3. **Question pages.** A page answers one question that a user asks, for anyone and not only for the app's users, and ends in the demo or the matching docs page. Each page has one keyword cluster, one intent and one feature it ends in, taken from the keyword report. No page claims a feature the app has not shipped.
4. **Names and marks of others.** A third party's trademark is allowed only as the app's own setting says. The setting lives in the app's positioning document, under its names and rights section, and answers three questions:
   - the allowed wording (for example the brand name only as an adjective, with the registered mark each time);
   - where it may not appear: the site's own URLs, the app's name, logo, category line and images (links to the brand owner's pages are allowed);
   - the disclaimer on the page.
   Compatibility is stated as "works with", never "official" or "the only tool".
5. **Sitemap and robots.** One root sitemap index that lists every public page, a `robots.txt` that points to it, a 404 page, and the canonical domain only: no second host serves the same pages.
6. **Canonicals.** Every built page, stub and demo page names its own canonical URL on the canonical domain.
7. **Structured data.** `SoftwareApplication` JSON-LD on the home page. `FAQPage` markup no longer earns a Google rich result ([Google retired it](https://developers.google.com/search/updates#removing-faq-rich-result)), so do not add it for search. Existing markup on a real question and answer may stay.
8. **Internal links.** Docs pages link to the question page that matches them. Each question page links to its docs page and the demo. The home page links to every question page. No page is reachable only from the sitemap.
9. **Other languages.** A page in a second language has its own slug, title and description and a `hreflang` pair with the original. It is written by someone who writes that language: never machine-translated and left.
10. **Evidence.** Demand, ranking and difficulty claims are tagged [seen] (observed in a result), [snippet] (from a result's text) or [estimate] (a judgement, with its evidence named). No search volume or price per click is invented.

## Done When

- [ ] Every title is at most 60 characters and every description is written for the visitor
- [ ] Slugs are stable; a changed one has a redirect
- [ ] Each question page has one cluster, one intent and one ending, and claims only shipped features
- [ ] The names-and-rights setting is written and followed
- [ ] One sitemap index, `robots.txt`, a 404 page, one canonical domain, a canonical on every page
- [ ] `SoftwareApplication` JSON-LD on the home page, no `FAQPage` added for search
- [ ] Docs, question pages, demo and home page link to each other
- [ ] Each other-language page has its own slug, title, description and `hreflang`
- [ ] Every demand, ranking and difficulty claim is tagged
