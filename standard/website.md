---
title: "Website"
type: standard
---

# Website

## Summary

The website part of stage 10, [Marketing](marketing.md). It applies to an app with its own domain and follows [Open-source release](oss-release.md), whose optional public face is the small site this part grows into a product site. The site is static, built from the app's repo in CI, with real pictures, the legal pages your country requires and analytics only if the owner decides so. Titles, slugs and question pages follow [SEO](seo.md).

## Rules

1. **Ownership record.** The app page names the domain's registrar, the DNS and CDN account, the GitHub organisation and the person responsible. It holds no secret values: only the name of the password-manager item.
2. **Hosting.** A static site built from the app's repo in CI (for example GitHub Pages). The site's base address is a repo variable. The apex domain is canonical and `www` redirects to it. The demo and the docs live under the same domain.
3. **A CDN or proxy in front** (for example Cloudflare).
   - Encryption mode that verifies the origin certificate, HTTPS always, minimum TLS 1.2, automatic HTTPS rewrites.
   - DNS-only records first, so GitHub can issue its certificate. Switch the proxy on afterwards.
   - A response-header rule set: `nosniff`, `Referrer-Policy`, `Permissions-Policy`.
   - No cache-everything rule and no purge on deploy.
   - **HSTS** only after the first clean certificate renewal with the proxy on. Raise it in steps (1 day, 1 week, 1 month, 6 months), without subdomains and **without preload** before a clean year. To undo it, set `max-age` to 0 and keep HTTPS valid until the old value expires.
4. **Search.**
   - A root sitemap index and `robots.txt`, a 404 page, canonical links, Open Graph and Twitter tags. Titles, descriptions, slugs, question pages and other languages follow [SEO](seo.md).
   - `SoftwareApplication` JSON-LD (no `FAQPage` for search, see [SEO](seo.md)) and a changelog Atom feed.
   - A test that keeps `noindex` out of every page. `llms.txt` and `llms-full.txt` for assistants.
   - Google Search Console and Bing Webmaster Tools set up, the sitemap submitted, indexing requested for the home page.
5. **Analytics.**
   - Every tracker is named in a decision on the website project page: who decided, banner or no banner, and why. The owner decides. No agent adds a tracker.
   - A counter without cookies may be on every page of the website, once: marketing, 404, forwarding pages, docs and demo. The site build adds it; the app and the exported demo carry none. Any other tracker loads on the marketing, 404 and redirect pages only, never on `/docs/` or the demo.
   - **Consent Mode v2:** a default block that sets `ad_storage`, `ad_user_data`, `ad_personalization` and `analytics_storage` to denied runs before the tag manager loads. A "no banner" site uses cookieless pings only. If the legal footing in your country is unclear, keep it on the page as an open point until someone qualified has read the law.
   - The privacy page lists every tracker by name, what it stores and how to block it. Its wording needs the owner's written approval.
   - A CI test: a counter appears exactly once on every page. Any other tag appears once per marketing page and is absent from docs and demo, and the consent default comes first with exactly four denied signals.
   - After launch, check the vendor's realtime view and the browser for cookies before reporting it live.
6. **Canonicals.** Every built page, stub and app-demo page carries a canonical link. A stub names its target and a demo page names the demo entry. A test checks it. Search Console otherwise reports "Duplicate without user-selected canonical".
7. **Pictures.**
   - Captures of the built app on a demo world: public facts about real things, with their real pictures, never a person's own data. The pictures are credited in the footer, made by a script.
   - **Every capture fails on a missing-picture tile.** The detector knows every tile shape the app draws and is tested against the real world, not the invented one. No placeholder anywhere.
   - A 1200 x 630 social preview made by a script and approved by the owner in writing.
   - **Pictures are served as AVIF** with a WebP fallback, not PNG. AVIF at quality 55 saved about half of the size of the palette PNGs.
   - Before choosing screens, list every picture they need and get the pictures. Prefer screens that need only the primary pictures. The screenshot rules for the docs side are in [App docs screenshots](app-docs-screenshots.md).
8. **Contrast is checked per token on its real surface.** Muted text must reach 4.5:1 at body size.
9. **Legal.** An Impressum or legal notice where the law of your country requires one, a privacy notice that names every tracker (rule 5) and the picture hosting, and a trademark and affiliation disclaimer.
10. **Gates.** Each slice (shell, install, workflows, changelog and about, SEO) is one PR under the repo gate with a model review. The owner sees it on the live site before the next slice starts. A link check, the `noindex` test and the picture test run in CI.
11. **Handover.** The metrics funnel (visit, demo open, repo, star) goes into the weekly snapshot. Listings and backlinks are updated: they are the real SEO work. A report goes to the marketing session, which records the site's launch as an `event` of kind `site` in the plan file. The website project is marked completed.

## Done When

- [ ] The ownership record is on the app page
- [ ] The site builds in CI from the repo, on the canonical domain, with the proxy settings above
- [ ] Sitemap, `robots.txt`, canonicals, structured data and the `noindex` test are in place
- [ ] Every tracker is named in a decision, the consent test passes, the privacy page matches
- [ ] Pictures come from the script, no capture shows a missing-picture tile, the social preview is approved
- [ ] Contrast is checked per token
- [ ] The legal pages exist
- [ ] Each slice passed its gate and the owner saw it live
- [ ] The handover is done
