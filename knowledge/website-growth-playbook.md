---
title: "Playbook: analytics, structured data, SEO, QA and privacy for a web project"
retrieved: 2026-12-26
fresh_until: 2027-06-24
query: "steps for analytics, structured data, SEO, privacy and QA, reusable for any web project"
sources:
  - https://developers.google.com/search/docs/appearance/structured-data/search-gallery
  - https://developers.google.com/search/docs/fundamentals/ai-optimization-guide
  - https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites
tags: [guide, playbook, seo, schema, analytics, qa, privacy]
---

# Playbook: analytics, structured data, SEO, QA and privacy for a web project

## Summary

Our own guide, not a fetched page. It turns practical work on a bilingual website with a web app into steps for any project. The method lasts; recheck facts about Google, Mixpanel and Cloudflare after 30 days.

Use it in this order: 1 analytics, 2 structured data, 3 SEO and AI search, 4 privacy, 5 release and QA. Each part ends with a checklist.

## What is proven and what is not

**Proven in practice**
- The EU Mixpanel connector reads EU projects; the US one refuses.
- Breadcrumb items can be valid in Google despite the label "N/A".
- QA on the exact commit stops faulty releases before a visitor meets the faults.

**Not proven**
- That a list name removes "N/A". Only Google's next crawl can tell.
- Any SEO effect from a small sample. With a few hundred impressions, the order of work is judgement.
- The cause of a sudden drop in impressions. Check first whether a Google core update ran at that time.

---

## 1. Analytics: who really visits

### What we learned
- **Region matters.** Mixpanel has one MCP server per region. EU projects need `https://mcp-eu.mixpanel.com/mcp`. The US server can be connected and still refuse every query.
- **Two connectors with the same name clash.** Only one loaded. Our guess is that the equal names caused it. Removing the wrong one, then starting a new thread, solved it.
- **A running thread keeps its old connectors.** Start a new thread after you change one.
- **Consent-only tracking undercounts.** The website counts only people who accept. Visitors can reach the app from the website and still be missing from the website's numbers. Read such a number as a minimum.
- **Visitor IDs are not people.** One phone can show up as several IDs.

### Separate real people from noise
Sort every visitor ID into one of three groups, in this order:
1. **You and testers:** known accounts first, then logged-out visits that match your devices and places.
2. **Probably bots:** unlikely or missing location, one page opened, nothing done.
3. **Possibly real:** everything left. Look at source, actions and repeat visits, and merge IDs that look like one device.

On a young site most IDs can turn out to be your own visits and bots. Always call the result an estimate and say what would change it.

### Checklist
- [ ] The connector's region matches the project's region
- [ ] Only one connector per tool, in a thread started after the last change
- [ ] A separate test project, so tests never reach the real numbers
- [ ] You know which sites track only after consent, and the report says so
- [ ] Own use and bots taken out; the rest labelled as an estimate
- [ ] A baseline with dates written down, before any SEO work

---

## 2. Structured data (schema)

### The "Item name N/A" case
Search Console can list all breadcrumb items as "N/A" but valid. Each step has a name; the list as a whole has none. Google does not ask for a name on the list, so the problem is cosmetic. You can add one anyway:

```json
{
  "@type": "BreadcrumbList",
  "name": "Guides",
  "itemListElement": [
    { "@type": "ListItem", "position": 1, "name": "Home", "item": "https://example.com/" },
    { "@type": "ListItem", "position": 2, "name": "Guides", "item": "https://example.com/guides/" }
  ]
}
```

**Lesson:** open one item and read the crawled code before you fix anything. Separate "invalid" from "looks odd". Do not report it as fixed before Google recrawls.

### What to add

| Type | Add it when | Note |
| :-- | :-- | :-- |
| BreadcrumbList | Every page below the home page | At least two steps, same as the visible trail |
| ProfilePage | A page is mainly about one person or organization | `mainEntity` with a name; dates with a time zone. A mixed About page is borderline |
| ImageObject | You own the images | `contentUrl` plus creator, credit, copyright or license. The "Licensable" badge needs `license` |
| VideoObject | A real video is on the page | Skip it otherwise |
| Organization, WebSite | Once per site | Helps Google understand the site; no report of its own |
| Article, Event, Recipe, Job posting and others | The content really is that | Check [Google's current list](https://developers.google.com/search/docs/appearance/structured-data/search-gallery) first |

### What to skip

| Type | Why |
| :-- | :-- |
| SoftwareApplication as a rich result | Needs a real rating or review. The plain markup does no harm |
| Product | Needs a price that visitors can see on the page |
| Extra schema "for AI" | [Google says none is needed](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide) |
| Invented ratings, reviews or prices | Never |

### What Google has retired
- **FAQ:** [no rich results since 7 May 2026](https://www.seroundtable.com/google-drops-faq-rich-results-41298.html). Existing markup is harmless.
- **June 2025:** [Book Actions, Course Info, Claim Review, Estimated Salary, Learning Video, Special Announcement, Vehicle Listing](https://searchengineland.com/google-to-drop-support-for-several-rich-result-types-to-simplify-the-search-results-page-456969). Google [later kept the Book Actions documentation](https://www.seroundtable.com/google-drops-support-structured-data-types-40386.html), because one feature still uses it.
- **November 2025:** [Practice problems](https://www.seroundtable.com/google-drops-support-structured-data-types-40386.html). Dataset markup counts only in Dataset Search.

### Checklist
- [ ] Read the Search Console report and the crawled code of one item
- [ ] Compare the live page, the production branch and main; they may differ
- [ ] Check each type against Google's current list, not against memory
- [ ] The markup says only what the visitor can see
- [ ] Every language version has names in its own language
- [ ] The build fails when a list has no name or an image has no entry
- [ ] Pages made by a script (not by the build) have breadcrumbs too
- [ ] Rich Results Test after release, Search Console again after about two weeks

---

## 3. SEO and AI search

### From query export to plan
1. **Export queries** from Search Console. Also read pages, countries, days, links, indexing and the AI report. The export hides rare queries, so it can cover only a part of all impressions.
2. **Judge the sample.** With few impressions, positions are weak signals. Say so in the plan.
3. **Group queries by intent** and note which page Google shows for each group.
4. **Find what people type.** Read Google's own suggestions, in each language. They show that a search exists, not how often.
5. **Look at the results pages.** What do the leaders offer that you don't? Does the AI answer name anyone?
6. **Audit the site and the code:** titles, canonical, robots.txt, language links, redirects, links between pages, and what Google sees without JavaScript.
7. **Rank the changes** by fit, competition, effort and confidence. Add a list of things to leave alone.
8. **Write exact texts** for every change, in every language.
9. **Build on a branch.** Release it. Measure after four and eight weeks, with equal periods.

### Which skills, in which order
Run the whole chain the first time. A second pass with the skills left out at first can change the order of work and bring new page ideas.

| Step | Skills |
| :-- | :-- |
| 1. Read the data | `search-console-data-review`, `search-console-opportunities` |
| 2. Find searches | `seo-keyword-research`, `keyword-clustering`, `keyword-intent` |
| 3. See the competition | `serp-analysis`, `content-gap-analysis`, `ai-overview-visibility` |
| 4. Audit the site | `seo-audit`, `technical-seo-code-audit`, `international-seo-audit`, `internal-link-planner` |
| 5. Explain a drop, if there is one | `core-update-check` |
| 6. Decide | `keyword-page-mapping`, `keyword-prioritization`, `seo-fix-plan` |
| 7. Write | `answer-first-rewrite` |
| Suggested extras | `structured-data-audit`, `canonical-redirect-audit`, `core-web-vitals-review`, `seo-content-review` |

With the plan, always list which skills ran in full, in part and not at all.

### Changes worth checking on any site

**Language redirects.** Redirect by browser language only on `/`. Every other address keeps its language. Otherwise someone with an English browser who clicks a result in another language lands on the English page. [Google advises against automatic language redirects](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites). Use separate addresses, hreflang and a visible switch. If you keep a redirect on `/`, make it a server-side 302, let bots through, and let a remembered choice win.

**Tool pages.** If people search for a tool, let them use it at once. The leading sites often open with a search field, while a weaker page only describes the tool. A pattern that works:
- A search field right under the heading, working without JavaScript
- One finished example always in the page text, so Google sees real output
- Result addresses set to `noindex`, so Google does not collect thin pages
- The typed word removed from address and title before analytics reads them
- A button to the product after the results
- Answers cached for a day, errors not cached

**Titles and first sentence.** Say what the thing is, in the words people search for. The first sentence should also work as a quote in an AI answer.

**The app's own page.** A single-page app often returns the same page for every address, even `/robots.txt`. Give it a real `robots.txt`, a canonical address, and a title in the page's language. Side effect: previews of shared links use the same title.

**Internal links.** Every important page needs a link from the text of another page, not only from the menu.

**New content.** Add a page when people search for the topic and you can offer something others lack. For example, show one sample in every variant you explain. State what is official and what is common practice.

**External links.** A new site has none. Ask relevant sites, experts, communities and directories once there is something useful to link to. The owner does this personally. Do not buy or swap links.

### Leave alone
- `llms.txt` and Markdown copies: Google ignores them. Keep them only for other tools.
- Mass pages for every word or query. [Google treats them as scaled content abuse](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide). Start with about 20 hand-picked pages, if any.
- Big changes because of one drop in a small sample.
- Broad searches owned by giants, and accidental queries.

### Checklist
- [ ] Baseline saved: impressions, clicks, pages, external links, AI impressions
- [ ] All skills in the table run, or the gaps named
- [ ] Deep pages do not redirect by language (test with another browser language and a Google referrer)
- [ ] Main tool page works at once, also without JavaScript
- [ ] One title, description, main heading and canonical address per page
- [ ] `robots.txt` returns text, not the app
- [ ] New pages are in the sitemap, linked from page text, and paired by language
- [ ] Search result pages are `noindex`
- [ ] Dates for the four- and eight-week checks are set

---

## 4. Privacy before you publish user content

A public page makes content findable in search engines. That is more than "shared in the app".

- [ ] The opt-in names the website, search engines and the author's name
- [ ] The privacy page and home page say the same, in every language
- [ ] The public endpoint returns only the fields you show: no e-mail, user ID or plan
- [ ] Titles, names and typed words do not reach analytics. **Check the page title and the address:** tools collect both by default
- [ ] You know how fast a withdrawn item disappears from the site, and that search engines take longer
- [ ] All of this is settled before the first public item
- [ ] Tests use invented texts and accounts

---

## 5. Release and QA

### What QA caught

| Fault | General lesson |
| :-- | :-- |
| Share, copy and language links on an item page pointed to the list | A page built from another page's template inherits its links. Check every place where a page names itself: canonical, share, copy, language switch, breadcrumbs, structured data, alternate formats |
| One title with an emoji cut in half broke the whole public list | One bad record must never break the others. Clean text where it enters (`toWellFormed()` in JavaScript) and cut by whole characters, not by `slice` |
| A wrong answer from the data source looked like "nothing published yet" | Tell "empty" from "broken". Broken returns 503 |
| Long words stretched the page on phones | Set `overflow-wrap` on user content |
| The sitemap was empty while there were no items | List the parent pages so it stays valid |
| Every request reads the whole catalogue | Test with 1,000 and 5,000 records before launch. Compare the time with the limit of your hosting plan; Cloudflare's free plan allows 10 ms of CPU time |

A fault like the cut emoji can sit in the first version and pass a round of QA. Test with odd data in the first round, not the third.

### Odd data to feed in
- Emoji, also cut in half; accents; right-to-left text; invisible characters
- HTML, quotes, `</script>`, `$&`
- Empty, missing, wrong type, very long, one word of 200 letters
- Impossible dates, duplicate IDs
- Data source down, slow, cut off, or answering 200 with an error inside
- 0, 1, one full page, one more than a full page, thousands

Put each bad record next to a good one, and check that the good one still works.

### Release rules that worked
- **QA tests the exact commit.** Any new commit needs a new pass.
- **Record failures too,** and have every report say what was not tested.
- **A new test must fail on the old code.** Otherwise it proves nothing.
- **Release small parts on their own.** A small fix can go out from the production branch while main holds a feature that needs an unreleased app version.
- **Release the data source first,** then the page that needs it.
- **Check the live site after deploy:** files equal to the build, new pages, 404s, redirects.
- **Watch release paths outside the gate.** A tool with its own publish button, such as AI Studio, can put a version live without a QA record.

### Working with a Claude session on the Mac
- It needs approval in **typed words in the thread**. Presses on a decision card did not reliably reach it.
- Ask once, for everything: "Record the QA results and publish version X, or the next version if QA fails and you fix it."
- After a stop (usage limit, sleep), first check what is finished and live, so no step runs twice.
- Two sessions in one folder: each adds only its own files.

### Checklist
- [ ] Automated checks and a manual test on the exact commit
- [ ] Odd data and large data tested in round one
- [ ] Tested against the real service, not only a stand-in
- [ ] Both languages, light and dark, phone and desktop, keyboard
- [ ] Consent accepted, declined and unanswered
- [ ] Typed approval that covers the follow-up version
- [ ] Live check done, release log written, open points listed

---

## Start on a new project

1. Connect the right analytics region and Search Console. Save a baseline.
2. Fix what blocks people and Google: redirects, robots.txt, canonical, titles.
3. Add the structured data that fits. Skip the rest.
4. Run the full SEO chain. Write one plan with exact texts and a "leave alone" list.
5. Build the page that lets people act at once, before writing more articles.
6. Settle the privacy points before any user content goes public.
7. Release through QA on the exact commit, with odd data in round one.
8. Get the first external links once there is something useful to link to.
9. Check after two weeks (schema) and after four and eight weeks (search). Update this guide with what proved true.
