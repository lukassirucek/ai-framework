---
title: "Cloudflare Pages vs Workers Builds Deploy and Preview Commands"
retrieved: 2026-10-27
fresh_until: 2027-01-25
query: "Deploy command Preview command site:cloudflare.com"
sources:
  - https://developers.cloudflare.com/pages/configuration/build-configuration/
  - https://developers.cloudflare.com/workers/wrangler/commands/
tags: [cloudflare, pages, workers, deploy, hosting]
---

# Cloudflare Pages vs Workers Builds Deploy and Preview Commands

### Cloudflare Pages vs Workers Build Commands
- In Cloudflare Pages (for static websites like `example.com` in `website/`):
  - Setup: Workers & Pages -> Create Application -> Pages tab -> Connect to Git.
  - Framework preset: None
  - Build command: (leave completely blank)
  - Build output directory: `website`
  - There are NO Deploy Command or Preview Command fields in the standard Pages setup.
- In Cloudflare Workers Builds (if Workers was selected instead of Pages):
  - The wizard asks for:
    - Deploy command: `npx wrangler deploy` (or `npx wrangler pages deploy website`)
    - Preview command: `npx wrangler preview` (or `npx wrangler pages deploy website`)
  - However, for static sites without server-side compute, Cloudflare Pages is the native and simpler product.
