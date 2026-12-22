# Marketing skills (coreyhaines31/marketingskills) — when to use which

Installed by Lukas on 2026-12-12 (his Mac, user level); carried into the AI Framework 2026-12-15. Every agent uses the matching skill when the task fits (Lukas: "ensure we use them when it makes sense"). Skills read the shared context `context/skill-context/product-marketing.md` (`rules/working-habits.md`, `context/skill-paths.md`): keep it current (skill `product-marketing`).

Cloud sessions and project threads may not have them installed: read the skill's `SKILL.md` from https://github.com/coreyhaines31/marketingskills/tree/main/skills/<name> and follow it.

## Project rules win over the skills
- Site language first, written natively (`rules/working-habits.md`). The skills are English/US-SaaS oriented: adapt, never translate word for word.
- No invented facts, numbers, customers or testimonials (`rules/working-habits.md`); claims need evidence.
- Nothing sent, posted, launched or published without Lukas's OK (`rules/repos-and-releases.md`): emails, ads, outreach and posts stay drafts.
- Name competitors on a site only where `docs/decisions.md` allows it; otherwise compare categories (`competitors` skill for category pages or internal sheets).
- Internal figures marked *(internal)* in `context/skill-context/product-marketing.md` (`rules/working-habits.md`, `context/skill-paths.md`) never go public (`rules/client-data-privacy.md`).

## Map: task → skill → owner agent
| Task in this project | Skill(s) | Agent |
| :-- | :-- | :-- |
| Positioning, ICP, messaging context | `product-marketing`, `customer-research` | strategist, marketing-seo |
| Site structure, nav, URLs (`docs/ia/`) | `site-architecture` | ux-visual-designer, marketing-seo |
| Page copy (site language first) | `copywriting`, `copy-editing` | marketing-seo |
| One page per integration / use case / industry | `programmatic-seo` | marketing-seo, web-dev |
| SEO health, keywords, AI search | `seo-audit`, `ai-seo`, `link-building`, `directory-submissions` | marketing-seo |
| Structured data | `schema` | web-dev, tech-lead |
| Public price page, packages | `pricing`, `offers` | strategist |
| Category comparison / switching pages | `competitors`, `competitor-profiling` | marketing-seo, researcher |
| Demo form, landing pages | `cro`, `signup`, `popups` (avoid popups unless asked) | ux-visual-designer, web-dev |
| Analytics and conversion tracking | `analytics`, `conversion-tracking`, `attribution`, `ab-testing` | tech-lead, web-dev |
| Retention, win-back, proactive support | `churn-prevention`, `emails` (drafts only) | strategist, marketing-seo |
| New-market or launch test | `launch`, `ads`, `ad-creative`, `marketing-plan` | strategist, marketing-seo |
| Sales material for the client's team | `sales-enablement`, `revops`, `prospecting`, `cold-email` (drafts only) | strategist |
| Case studies, PR, social, video | `content-strategy`, `public-relations`, `social`, `video` | marketing-seo |
| Quick sanity check of a marketing decision | `marketing-council`, `marketing-psychology` | strategist |

Rarely needed (use when a project fits): `aso`, `paywalls`, `onboarding`, `referrals`, `sms`, `influencer-marketing`, `community-marketing`, `free-tools`, `lead-magnets`, `events`, `co-marketing`, `image`, `marketing-loops`, `marketing-ideas`, `reverse-engineer-marketing`.
