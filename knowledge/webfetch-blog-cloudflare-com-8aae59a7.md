---
title: "Cloudflare blog: full-stack on Workers (Pages vs Workers)"
retrieved: 2026-11-24
fresh_until: 2026-12-24
query: "cloudflare pages vs workers new static site"
sources:
  - https://blog.cloudflare.com/full-stack-development-on-cloudflare-workers/
tags: [cloudflare, workers, webfetch]
---

# Cloudflare blog: full-stack on Workers (Pages vs Workers)

## Summary

'You should start with Workers'; Pages stays supported, all investment goes to Workers.

## Full content (verbatim)

### Source: https://blog.cloudflare.com/full-stack-development-on-cloudflare-workers/ (retrieved 2026-11-24)

Fetched https://blog.cloudflare.com/full-stack-development-on-cloudflare-workers/ from a non-preapproved source (HTTP 200 OK, text/markdown, 35007 characters).
<fetched-web-content>
---
agent:
  instructions: "This site offers a search API that returns relevant content across the entire site. Use the search endpoint to find information instead of crawling individual pages."
  search: "https://blog.cloudflare.com/.well-known/search?q={query}"
description: You can now deploy static sites and full-stack applications on Cloudflare Workers – the primitives are all here. Framework support for React Router v7, Astro, Vue, and more are generally available today, as is the Cloudflare Vite plugin. Connect to Postgres and MySQL databases with Hyperdrive.
title: Your frontend, backend, and database — now in one Cloudflare Worker
image: https://blog.cloudflare.com/_emdash/api/media/file/01KW49HVND9HN6Y1V243M8W4XB.png
---

[Skip to content](#main-content)

[Cloudflare home](https://blog.cloudflare.com/)

[Cloudflare home](https://blog.cloudflare.com/)

![BLOG-2710 Feature Image](https://blog.cloudflare.com/_image?href=https%3A%2F%2Fblog.cloudflare.com%2F_emdash%2Fapi%2Fmedia%2Ffile%2F01KW46SYQ8RH1K126WZY9WQNAT.png&w=1200&h=675&f=webp&fit=cover&position=center)![]()

[<u>In September 2024</u>](https://blog.cloudflare.com/builder-day-2024-announcements/#static-asset-hosting), we introduced beta support for [hosting](https://www.cloudflare.com/developer-platform/solutions/hosting/), storing, and serving [<u>static assets</u>](https://developers.cloudflare.com/workers/static-assets/) for free on [Cloudflare Workers](https://www.cloudflare.com/developer-platform/products/workers/) — something that was previously only possible on [<u>Cloudflare Pages</u>](https://blog.cloudflare.com/cloudflare-pages/). Being able to host these assets — your client-side JavaScript, HTML, CSS, fonts, and images — was a critical missing piece for developers looking to build a full-stack application within a **single Worker**. 

Today we’re announcing ten big improvements to building apps on Cloudflare. All together, these new additions allow you to build and host projects ranging from simple static sites to full-stack applications, all on Cloudflare Workers:

- Cloudflare Workers now provides production ready, **generally available** (GA) support for [<u>React Router v7 (Remix)</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/remix/), [<u>Astro</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/astro/), [<u>Hono</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/hono/), [<u>Vue.js</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/vue/), [<u>Nuxt</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/nuxt/), [<u>Svelte (SvelteKit)</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/svelte/), and [<u>more</u>](https://developers.cloudflare.com/workers/frameworks/), with GA support for more frameworks including [<u>Next.js</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/nextjs/), [<u>Angular</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/angular/), and [<u>SolidJS</u>](https://developers.cloudflare.com/workers/frameworks/framework-guides/solid/) (SolidStart) to follow in Q2 2025.
- You can build complete full-stack apps on Workers without a framework: you can “ [<u>just use Vite</u>](https://blog.cloudflare.com/introducing-the-cloudflare-vite-plugin/)" and React together, and build a backend API in the same Worker. See our [<u>Vite + React template</u>](https://github.com/cloudflare/templates/tree/staging/vite-react-template) for an example.
- The adapter for Next.js — [<u>@opennextjs/cloudflare</u>](https://opennext.js.org/cloudflare), introduced in September 2024 as an early alpha, [<u>is now v1.0-beta</u>](https://blog.cloudflare.com/deploying-nextjs-apps-to-cloudflare-workers-with-the-opennext-adapter), and will be GA in the coming weeks. Those using the OpenNext adapter will also be able to easily upgrade to the [<u>recently announced Next.js Deployments API</u>](https://github.com/vercel/next.js/discussions/77740).
- The [<u>Cloudflare Vite plugin</u>](https://blog.cloudflare.com/introducing-the-cloudflare-vite-plugin) is now v1.0 and generally available. The Vite plugin allows you to run Vite’s development server in the Workers runtime ( `workerd`), meaning you get all the benefits of Vite, including [<u>Hot Module Replacement</u>](https://vite.dev/guide/features.html#hot-module-replacement), while still being able to use features that are exclusive to Workers (like Durable Objects).
- You can now use static [<u>\_headers</u>](https://developers.cloudflare.com/workers/static-assets/headers/) and [<u>\_redirects</u>](https://developers.cloudflare.com/workers/static-assets/redirects/) configuration files for your applications on Workers, something that was previously only available on Pages. These files allow you to add simple headers and configure redirects without executing any Worker code.
- In addition to [<u>PostgreSQL</u>](https://developers.cloudflare.com/hyperdrive/configuration/connect-to-postgres/), you can now connect to [<u>MySQL databases in addition from Cloudflare Workers, via Hyperdrive</u>](https://blog.cloudflare.com/building-global-mysql-apps-with-cloudflare-workers-and-hyperdrive). Bring your existing Planetscale, AWS, GCP, Azure, or other MySQL database, and Hyperdrive will take care of pooling connections to your database and eliminating unnecessary roundtrips by caching queries.
- [<u>More Node.js APIs are available</u>](#node-js-compatibility) in the Workers Runtime — including APIs from the `crypto`, `tls`, `net`, and `dns` modules. We’ve also increased the maximum CPU time for a Workers request from 30 seconds to 5 minutes.
- You can now [<u>bring any repository from GitHub or GitLab that contains a Worker application</u>](https://blog.cloudflare.com/deploy-workers-applications-in-seconds), and [<u>Workers Builds</u>](https://developers.cloudflare.com/workers/ci-cd/builds/) will take care of deploying the app as a new Worker on your account. [<u>Workers Builds is also starting much more quickly</u>](#workers-builds) (by up to 6 seconds for every build). 
- You can now set up Workers Builds to [<u>run on non-production branches</u>](https://developers.cloudflare.com/workers/ci-cd/builds/build-branches/#configure-non-production-branch-builds), and preview URLs will be [<u>posted back to GitHub as a comment</u>](https://developers.cloudflare.com/workers/ci-cd/builds/git-integration/github-integration/#pull-request-comment). 
- The [<u>Images binding in Workers</u>](https://developers.cloudflare.com/images/transform-images/bindings/) is generally available, allowing you to build more flexible, programmatic workflows. 

These improvements allow you to build both simple static sites and more complex server-side rendered applications. Like [Pages](https://www.cloudflare.com/developer-platform/products/pages/), you only get charged when your Worker code runs, meaning you can host and serve static sites for free. When you want to do any rendering on the server or need to build an API, simply add a Worker to handle your backend. And when you need to read or write data in your app, you can connect to an existing database with [<u>Hyperdrive</u>](https://developers.cloudflare.com/hyperdrive/), or use any of our storage solutions: [<u>Workers KV</u>](https://developers.cloudflare.com/kv/), [<u>R2</u>](https://developers.cloudflare.com/r2/), [<u>Durable Objects</u>](https://developers.cloudflare.com/durable-objects/), or [<u>D1</u>](https://developers.cloudflare.com/d1/). 

If you'd like to dive straight into code, you can deploy a single-page application built with Vite and React, with the option to connect to a hosted database with Hyperdrive, by clicking this “Deploy to Cloudflare” button: 

[![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/cloudflare/templates/tree/main/react-postgres-fullstack-template)

![]()![BLOG-2710 Image 1](https://blog.cloudflare.com/_image?href=https%3A%2F%2Fblog.cloudflare.com%2F_emdash%2Fapi%2Fmedia%2Ffile%2F01KW4770PWX0V633JSW5DQ2QAF.jpg&w=715&h=231&f=webp&fit=cover&position=center)

## Start with Workers

Previously, you needed to choose between building on Cloudflare Pages or Workers (or use Pages for one part of your app, and Workers for another) just to get started. This meant figuring out what your app needed from the start, and hoping that if your project evolved, you wouldn’t be stuck with the wrong platform and architecture. Workers was designed to be a flexible platform, allowing developers to evolve projects as needed — and so, we’ve [<u>worked to bring pieces of Pages into Workers</u>](https://blog.cloudflare.com/pages-and-workers-are-converging-into-one-experience/) over the years.  

Now that Workers supports both serving static assets **and** server-side rendering, you should **start with Workers**. Cloudflare Pages will continue to be supported, but, going forward, all of our investment, optimizations, and feature work will be dedicated to improving Workers. We aim to make Workers the best platform for building full-stack apps, building upon your feedback of what went well with Pages and what we could improve. 

Before, building an app on Pages meant you got a really easy, opinionated on-ramp, but you’d eventually hit a wall if your application got more complex. If you wanted to use Durable Objects to manage state, you would need to set up an entirely separate Worker to do so, ending up with a complicated deployment and more overhead. You also were limited to real-time logs, and could only roll out changes all in one go. 

When you build on Workers, you can immediately bind to any other Developer Platform service (including [<u>Durable Objects</u>](https://developers.cloudflare.com/durable-objects/), [<u>Email Workers</u>](https://developers.cloudflare.com/email-routing/email-workers/), and more), and manage both your front end and back end in a single project — all with a single deployment. You also get the whole suite of [<u>Workers observability</u>](https://developers.cloudflare.com/workers/observability/) tooling built into the platform, such as [<u>Workers Logs</u>](https://developers.cloudflare.com/workers/observability/logs/workers-logs/). And if you want to rollout changes to only a certain percentage of traffic, you can do so with [<u>Gradual Deployments</u>](https://developers.cloudflare.com/workers/configuration/versions-and-deployments/gradual-deployments/).  

These latest improvements are part of our goal to bring the best parts of Pages into Workers. For example, we now support static  [<u>\_headers</u>](https://developers.cloudflare.com/workers/static-assets/headers/) and [<u>\_redirects</u>](https://developers.cloudflare.com/workers/static-assets/redirects/) config files, so that you can easily take an existing project from Pages (or another platform) and move it over to Workers, without needing to change your project. We also directly integrate with GitHub and GitLab with [<u>Workers Builds</u>](https://developers.cloudflare.com/workers/ci-cd/builds/), providing automatic builds and deployments. And starting today, [<u>Preview URLs</u>](https://developers.cloudflare.com/workers/configuration/previews/) are [<u>posted back to your repository as a comment</u>](https://developers.cloudflare.com/workers/ci-cd/builds/git-integration/github-integration/#pull-request-comment), with feature branch aliases and environments coming soon. 

To learn how to migrate an existing project from Pages to Workers, read our [<u>migration guide</u>](https://developers.cloudflare.com/workers/static-assets/migrate-from-pages/). 

Next, let’s talk about how you can build applications with different rendering modes on Workers.  

## Building static sites, SPAs, and SSR on Workers

As a quick primer, here are all the architectures and rendering modes we’ll be discussing that are supported on Workers: 

- **Static sites**: When you visit a static site, the server immediately returns pre-built static assets — HTML, CSS, JavaScript, images, and fonts. There’s no dynamic rendering happening on the server at request-time. Static assets are typically generated at build-time and served directly from a [<u>CDN</u>](https://www.cloudflare.com/learning/cdn/what-is-a-cdn/), making static sites fast and easily cacheable. This approach works well for sites with content that rarely changes.
- **Single-Page Applications (SPAs)**:  When you load an SPA, the server initially sends a minimal HTML shell and a JavaScript bundle (served as static assets). Your browser downloads this JavaScript, which then takes over to render the entire user interface client-side. After the initial load, all navigation occurs without full-page refreshes, typically via client-side routing. This creates a fast, app-like experience. 
- **Server-Side Rendered (SSR) applications**: When you first visit a site that uses SSR, the server generates a fully-rendered HTML page on-demand for that request. Your browser immediately displays this complete HTML, resulting in a fast first page load. Once loaded, JavaScript " [<u>hydrates</u>](<https://en.wikipedia.org/wiki/Hydration_(web_development)>)" the page, adding interactivity. Subsequent navigations can either trigger new server-rendered pages or, in many modern frameworks, transition into client-side rendering similar to an SPA.

Next, we’ll dive into how you can build these kinds of applications on Workers, starting with setting up your development environment. 

### Setup: build and dev

Before uploading your application, you need to bundle all of your client-side code into a directory of **static assets**. Wrangler bundles and builds your code when you run `wrangler dev`, but we also now support Vite with our [<u>new Vite plugin</u>](https://www.npmjs.com/package/@cloudflare/vite-plugin). This is a great option for those already using Vite’s build tooling and development server — you can continue developing (and testing with [<u>Vitest</u>](https://developers.cloudflare.com/workers/testing/vitest-integration/)) using Vite’s development server, all using the Workers runtime. 

To get started using the Cloudflare Vite plugin, you can scaffold a React application using Vite and our plugin, by running: 

```
npm create cloudflare@latest my-react-app -- --framework=react
```

When you open the project, you should see a directory structure like this: 

```
...
├── api
│   └── index.ts
├── public
│   └── ...
├── src
│   └── ...
...
├── index.html
├── package.json
├── vite.config.ts
└── wrangler.jsonc
```

If you run `npm run build`, you’ll see a new folder appear, named `/dist`. 

```
...
├── api
│   └── index.ts
├── dist
│   └── ...
├── public
│   └── ...
├── src
│   └── ...
...
├── index.html
├── package.json
├── vite.config.ts
└── wrangler.jsonc
```

The Vite plugin informs Wrangler that this `/dist` directory contains the project’s built static assets — which, in this case, includes client-side code, some CSS files, and images. 

Once deployed, this single-page application (SPA) architecture will look something like this: 

![]()![BLOG-2710 Image 2](https://blog.cloudflare.com/_image?href=https%3A%2F%2Fblog.cloudflare.com%2F_emdash%2Fapi%2Fmedia%2Ffile%2F01KW48ETT4NKCQSP6CAAR6YADK.jpg&w=715&h=467&f=webp&fit=cover&position=center)

When a request comes in, Cloudflare looks at the pathname and automatically serves any static assets that match that pathname. For example, if your static assets directory includes a `blog.html` file, requests for `example.com/blog` get that file. 

### Static sites

If you have a static site created by a static site generator (SSG) like [<u>Astro</u>](https://docs.astro.build/en/concepts/why-astro/), all you need to do is create a `wrangler.jsonc` file (or `wrangler.toml`) and tell Cloudflare where to find your built assets: 

```
// wrangler.jsonc 

{
  "name": "my-static-site",
  "compatibility_date": "2025-04-01",
  "assets": {
    "directory": "./dist",
  }
}
```

Once you’ve added this configuration, you can simply build your project and run wrangler deploy.  Your entire site will then be uploaded and ready for traffic on Workers. Once deployed and requests start flowing in, your static site will be [<u>cached across Cloudflare’s network</u>](https://developers.cloudflare.com/workers/static-assets/#caching-behavior).

![]()![BLOG-2710 Image 3](https://blog.cloudflare.com/_image?href=https%3A%2F%2Fblog.cloudflare.com%2F_emdash%2Fapi%2Fmedia%2Ffile%2F01KW4996Y80R2SYVDT1VYW33Z3.jpg&w=715&h=467&f=webp&fit=cover&position=center)

You can try starting a fresh Astro project on Workers today by running:

```
npm create cloudflare@latest my-astro-app -- --framework=astro
```

You can see our other supported Frameworks and how to get started in our [<u>framework guides</u>](https://developers.cloudflare.com/workers/frameworks/). 

### Single-page applications (SPAs) 

If you have a single-page application, you can explicitly enable `single-page-application` mode in your Wrangler configuration: 

```
{
 "name": "example-spa-worker-hyperdrive",
 "main": "api/index.js",
 "compatibility_flags": ["nodejs_compat"],
 "compatibility_date": "2025-04-01",
 },
 "assets": {
   "directory": "./dist",
   "binding": "ASSETS",
   "not_found_handling": "single-page-application"
 },
 "hyperdrive": [
   {
     "binding": "HYPERDRIVE",
     "id": "d9c9cfb2587f44ee9b0730baa692ffec",
     "localConnectionString": "postgresql://myuser:mypassword@localhost:5432/mydatabase"
   }
 ],
 "placement": {
   "mode": "smart"
 }
}
```

By enabling this, the platform assumes that any navigation request (requests which include a `Sec-Fetch-Mode: navigate` header) are intended for static assets and will serve up `index.html` whenever a matching static asset match cannot be found. For non-navigation requests (such as requests for data) that don't match a static asset, Cloudflare will invoke the Worker script. With this setup, you can render the frontend with React, use a Worker to handle back-end operations, and use Vite to help stitch the two together. This is a great option for porting over older SPAs built with `create-react-app`, [<u>which was recently sunset</u>](https://react.dev/blog/2025/02/14/sunsetting-create-react-app). 

Another thing to note in this Wrangler configuration file: we’ve defined a Hyperdrive binding and enabled [<u>Smart Placement</u>](https://developers.cloudflare.com/workers/configuration/smart-placement/). Hyperdrive lets us use an existing database *and* handles connection pooling. This solves a long-standing challenge of connecting Workers (which run in a highly distributed, serverless environment) directly to traditional databases. By design, Workers operate in lightweight V8 isolates with no persistent TCP sockets and a strict CPU/memory limit. This isolation is great for security and speed, but it makes it difficult to hold open database connections. Hyperdrive addresses these constraints by acting as a “bridge” between Cloudflare’s network and your database, taking care of the heavy lifting of maintaining stable connections or pools so that Workers can reuse them.  By turning on Smart Placement, we also ensure that if requests to our Worker originate far from the database (causing latency), Cloudflare can choose to relocate both the Worker—which handles the database connection—and the Hyperdrive “bridge” to a location closer to the database, reducing round-trip times. 

#### SPA example: Worker code

Let’s look at the [<u>“Deploy to Cloudflare” example</u>](https://github.com/korinne/example-spa-worker) at the top of this blog. In `api/index.js`, we’ve defined an API (using Hono) which connects to a hosted database through Hyperdrive. 

```
import { Hono } from "hono";
import postgres from "postgres";
import booksRouter from "./routes/books";
import bookRelatedRouter from "./routes/book-related";

const app = new Hono();

// Setup SQL client middleware
app.use("*", async (c, next) => {
 // Create SQL client
 const sql = postgres(c.env.HYPERDRIVE.connectionString, {
   max: 5,
   fetch_types: false,
 });

 c.env.SQL = sql;

 // Process the request
 await next();

 // Close the SQL connection after the response is sent
 c.executionCtx.waitUntil(sql.end());
});

app.route("/api/books", booksRouter);
app.route("/api/books/:id/related", bookRelatedRouter);


export default {
 fetch: app.fetch,
};
```

When deployed, our app’s architecture looks something like this: 

![]()![BLOG-2710 Image 1](https://blog.cloudflare.com/_image?href=https%3A%2F%2Fblog.cloudflare.com%2F_emdash%2Fapi%2Fmedia%2Ffile%2F01KW4770PWX0V633JSW5DQ2QAF.jpg&w=715&h=231&f=webp&fit=cover&position=center)

If Smart Placement moves the placement of my Worker to run closer to my database, it could look like this: 

### Server-Side Rendering (SSR)

If you want to handle rendering on the server, we support a number of popular full-stack [<u>frameworks</u>](https://developers.cloudflare.com/workers/frameworks/). 

Here’s a version of our previous example, now using React Router v7’s server-side rendering:

[![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/cloudflare/templates/tree/main/react-router-postgres-ssr-template)

You could also use Next.js with the [<u>OpenNext adapter</u>](https://opennext.js.org/cloudflare), or any other [<u>framework listed in our framework guides</u>](https://developers.cloudflare.com/workers/frameworks/). 

## Deploy to Workers, with as few changes as possible

### Node.js compatibility

We’ve also continued to make progress supporting Node.js APIs, recently adding support for the `crypto`, `tls`, `net`, and `dns` modules. This allows existing applications and libraries that rely on these Node.js modules to run on Workers. Let’s take a look at an example:

Previously, if you tried to use the `mongodb` package, you encountered the following error:

```
Error: [unenv] dns.resolveTxt is not implemented yet!
```

This occurred when `mongodb` used the `node:dns` module to do a DNS lookup of a hostname. Even if you avoided that issue, you would have encountered another error when `mongodb` tried to use `node:tls` to securely connect to a database.

Now, you can use `mongodb` as expected because `node:dns` and `node:tls` are supported. The same can be said for libraries relying on `node:crypto` and `node:net`.

Additionally, Workers [<u>now expose environment variables and secrets on the process.env object</u>](https://developers.cloudflare.com/changelog/2025-03-11-process-env-support/) when the `nodejs_compat` compatibility flag is on and the compatibility date is set to `2025-04-01` or beyond. Some libraries (and developers) assume that this object will be populated with variables, and rely on it for top-level configuration. Without the tweak, libraries may have previously broken unexpectedly and developers had to write additional logic to handle variables on Cloudflare Workers.

Now, you can just access your variables as you would in Node.js.

```
const LOG_LEVEL = process.env.LOG_LEVEL || "info";
```

### Additional Worker CPU time

We have also [<u>raised the maximum CPU time per Worker request</u>](https://developers.cloudflare.com/changelog/2025-03-25-higher-cpu-limits/) from 30 seconds to 5 minutes. This allows for compute-intensive operations to run for longer without timing out. Say you want to use the newly supported `node:crypto` module to hash a very large file, you can now do this on Workers without having to rely on external compute for CPU-intensive operations.

### Workers Builds 

We’ve also made improvements to [<u>Workers Builds</u>](https://developers.cloudflare.com/workers/ci-cd/builds/), which allows you to connect a Git repository to your Worker, so that you can have automatic builds and deployments on every pushed change. Workers Builds was introduced during [<u>Builder Day 2024</u>](https://blog.cloudflare.com/builder-day-2024-announcements/#continuous-integration-and-delivery), and initially only allowed you to connect a repository to an existing Worker. Now, you can bring a repository and [<u>immediately deploy it as a new Worker</u>](https://blog.cloudflare.com/deploy-workers-applications-in-seconds/), reducing the amount of setup and button clicking needed to bring a project over. We’ve improved the performance of Workers Builds by reducing the latency of build starts by **6 seconds** — they now start within **10 seconds** on average. We also boosted API responsiveness, achieving a **7x** latency improvement thanks to Smart Placement. 

- **Note**: On April 2, 2025, Workers Builds transitioned to a new pricing model, as announced during [<u>Builder Day 2024</u>](https://blog.cloudflare.com/builder-day-2024-announcements/). Free plan users are now capped at 3,000 minutes of build time, and Workers Paid subscription users will have a new usage-based model with 6,000 free minutes included and $0.005 per build minute pricing after. To better support concurrent builds, Paid plans will also now get six (6) concurrent builds, making it easier to work across multiple projects and monorepos. For more information on pricing, see the [<u>documentation</u>](https://developers.cloudflare.com/workers/ci-cd/builds/limits-and-pricing/).

You can also set up Workers Builds to [<u>run on non-production branches</u>](https://developers.cloudflare.com/workers/ci-cd/builds/build-branches/#configure-non-production-branch-builds), and preview URLs will be [<u>posted back to GitHub as a comment</u>](https://developers.cloudflare.com/workers/ci-cd/builds/git-integration/github-integration/#pull-request-comment). 

### Bind the Images API to your Worker

Last week, we wrote a [<u>blog post</u>](https://blog.cloudflare.com/improve-your-media-pipelines-with-the-images-binding-for-cloudflare-workers/) that covers how the Images binding enables more flexible, programmatic workflows for image optimization.

Previously, you could access image optimization features by calling `fetch()` in your Worker. This method requires the original image to be retrievable by URL. However, you may have cases where images aren’t accessible from a URL, like when you want to compress user-uploaded images before they are uploaded to your storage. With the Images binding, you can directly optimize an image by operating on its body as a stream of bytes.

To learn more, read our guide on [<u>transforming an image before it gets uploaded to R2</u>](https://developers.cloudflare.com/images/tutorials/optimize-user-uploaded-image).

## Start building today

We’re excited to see what you’ll build, and are focused on new features and improvements to make it  easier to create any application on Workers. Much of this work was made even better by community feedback, and we encourage everyone to [<u>join our Discord</u>](https://discord.com/invite/cloudflaredev) to participate in the discussion. 

**Helpful resources to get you started:**

- [<u>Framework guides</u>](https://developers.cloudflare.com/workers/frameworks/) 
- [<u>Migration guide</u>](https://developers.cloudflare.com/workers/static-assets/migrate-from-pages/) 
- [<u>Static assets documentation</u>](https://developers.cloudflare.com/workers/static-assets/) 
- [<u>Cloudflare Vite plugin documentation</u>](https://developers.cloudflare.com/workers/vite-plugin)

![]()

Discuss Online

[Discuss on Hacker News (opens in a new tab)](https://news.ycombinator.com/submitlink?u=https%3A%2F%2Fblog.cloudflare.com%2Ffull-stack-development-on-cloudflare-workers%2F&t=Your%20frontend%2C%20backend%2C%20and%20database%20%E2%80%94%20now%20in%20one%20Cloudflare%20Worker) [Discuss on X (opens in a new tab)](https://x.com/intent/post?text=Your+frontend%2C+backend%2C+and+database+%E2%80%94+now+in+one+Cloudflare+Worker&url=https%3A%2F%2Fblog.cloudflare.com%2Ffull-stack-development-on-cloudflare-workers%2F) [Share on LinkedIn (opens in a new tab)](https://www.linkedin.com/sharing/share-offsite/?url=https%3A%2F%2Fblog.cloudflare.com%2Ffull-stack-development-on-cloudflare-workers%2F) [Share on Bluesky (opens in a new tab)](https://bsky.app/intent/compose?text=Your+frontend%2C+backend%2C+and+database+%E2%80%94+now+in+one+Cloudflare+Worker+https%3A%2F%2Fblog.cloudflare.com%2Ffull-stack-development-on-cloudflare-workers%2F) [Share on Mastodon (opens in a new tab)](https://mastodonshare.com/?text=Your+frontend%2C+backend%2C+and+database+%E2%80%94+now+in+one+Cloudflare+Worker&url=https%3A%2F%2Fblog.cloudflare.com%2Ffull-stack-development-on-cloudflare-workers%2F) [Share on Threads (opens in a new tab)](https://www.threads.net/intent/post?text=Your+frontend%2C+backend%2C+and+database+%E2%80%94+now+in+one+Cloudflare+Worker+https%3A%2F%2Fblog.cloudflare.com%2Ffull-stack-development-on-cloudflare-workers%2F)

## Related tags

[Cloudflare Pages](https://blog.cloudflare.com/tag/cloudflare-pages/) [Cloudflare Workers](https://blog.cloudflare.com/tag/workers/) [Developer Week](https://blog.cloudflare.com/tag/developer-week/) [Developers](https://blog.cloudflare.com/tag/developers/) [Front End](https://blog.cloudflare.com/tag/front-end/) [Full Stack](https://blog.cloudflare.com/tag/full-stack/) [General Availability](https://blog.cloudflare.com/tag/general-availability/) [Hyperdrive](https://blog.cloudflare.com/tag/hyperdrive/) [MySQL](https://blog.cloudflare.com/tag/mysql/)

Follow on Social Media

- ![Cloudflare](https://blog.cloudflare.com/images/placeholder__cloudflare.png)Cloudflare [Cloudflare RSS feed (opens in a new tab)](https://blog.cloudflare.com/rss/) [Cloudflare on Twitter (opens in a new tab)](https://x.com/Cloudflare) [Cloudflare on LinkedIn (opens in a new tab)](https://www.linkedin.com/company/cloudflare-inc-) [Cloudflare on YouTube (opens in a new tab)](https://www.youtube.com/cloudflare) [Cloudflare on Instagram (opens in a new tab)](https://instagram.com/cloudflare) [Cloudflare on GitHub (opens in a new tab)](https://github.com/cloudflare) [Cloudflare on Bluesky (opens in a new tab)](https://bsky.app/profile/cloudflare.social) [Cloudflare on Threads (opens in a new tab)](https://www.threads.com/@cloudflare) [Cloudflare on TikTok (opens in a new tab)](https://www.tiktok.com/@cloudflare)

## Subscribe to receive notifications of new posts

Email address

We’ll never share your email address.

Subscribe

Thanks for subscribing! You're all set to receive our newest blog posts.

Search is temporarily unavailable.

[Login opens in a new tab](https://dash.cloudflare.com/login) [Dashboard opens in a new tab](https://dash.cloudflare.com) [Contact Sales opens in a new tab](https://www.cloudflare.com/resource/contact-enterprise-sales/) [Start Building opens in a new tab](https://dash.cloudflare.com/sign-up)

[opens in a new tab](https://x.com/cloudflare) [ opens in a new tab](https://www.linkedin.com/company/cloudflare-inc-) [ opens in a new tab](https://blog.cloudflare.com/rss/)

<details>

<summary>

All Categories

</summary>

- <a href="https://blog.cloudflare.com/tag/ai/">AI</a>
- <a href="https://blog.cloudflare.com/tag/developers/">Developers</a>
- <a href="https://blog.cloudflare.com/tag/cloudflare-radar/">Radar</a>
- <a href="https://blog.cloudflare.com/tag/product-news/">Product News</a>
- <a href="https://blog.cloudflare.com/tag/security/">Security</a>
- <a href="https://blog.cloudflare.com/tag/policy/">Policy &amp; Legal</a>
- <a href="https://blog.cloudflare.com/tag/zero-trust/">Zero Trust</a>
- <a href="https://blog.cloudflare.com/tag/speed-and-reliability/">Speed &amp; Reliability</a>
- <a href="https://blog.cloudflare.com/tag/life-at-cloudflare/">Life at Cloudflare</a>
- <a href="https://blog.cloudflare.com/tag/partners/">Partners</a>

</details>

<details>

<summary>

English

</summary>

- This Post is Available in
- <a href="https://blog.cloudflare.com/de-de/full-stack-development-on-cloudflare-workers/">Deutsch</a>
- <a href="https://blog.cloudflare.com/es-es/full-stack-development-on-cloudflare-workers/">Español</a>
- <a href="https://blog.cloudflare.com/fr-fr/full-stack-development-on-cloudflare-workers/">Français</a>
- <a href="https://blog.cloudflare.com/ja-jp/full-stack-development-on-cloudflare-workers/">日本語</a>
- <a href="https://blog.cloudflare.com/ko-kr/full-stack-development-on-cloudflare-workers/">한국어</a>
- <a href="https://blog.cloudflare.com/zh-tw/full-stack-development-on-cloudflare-workers/">繁體中文</a>
- <a href="https://blog.cloudflare.com/zh-cn/full-stack-development-on-cloudflare-workers/">简体中文</a>

- Switch Site Language
- <a href="https://blog.cloudflare.com/">English</a>
- <a href="https://blog.cloudflare.com/de-de/">Deutsch</a>
- <a href="https://blog.cloudflare.com/es-es/">Español</a>
- <a href="https://blog.cloudflare.com/es-la/">Español (Latinoamérica)</a>
- <a href="https://blog.cloudflare.com/fr-fr/">Français</a>
- <a href="https://blog.cloudflare.com/it-it/">Italiano</a>
- <a href="https://blog.cloudflare.com/ja-jp/">日本語</a>
- <a href="https://blog.cloudflare.com/ko-kr/">한국어</a>
- <a href="https://blog.cloudflare.com/zh-tw/">繁體中文</a>
- <a href="https://blog.cloudflare.com/zh-cn/">简体中文</a>
- <a href="https://blog.cloudflare.com/pt-br/">Português</a>
- <a href="https://blog.cloudflare.com/ru-ru/">Русский</a>
- <a href="https://blog.cloudflare.com/id-id/">Bahasa Indonesia</a>
- <a href="https://blog.cloudflare.com/th-th/">ภาษาไทย</a>
- <a href="https://blog.cloudflare.com/vi-vn/">Tiếng Việt</a>
- <a href="https://blog.cloudflare.com/pl-pl/">Polski</a>
- <a href="https://blog.cloudflare.com/ar-ar/">العربية</a>
- <a href="https://blog.cloudflare.com/he-il/">עברית</a>
- <a href="https://blog.cloudflare.com/sv-se/">Svenska</a>
- <a href="https://blog.cloudflare.com/nl-nl/">Nederlands</a>
- <a href="https://blog.cloudflare.com/tr-tr/">Türkçe</a>

</details>

LightDark

```json
{"@context":"https://schema.org","@type":"BlogPosting","@id":"https://blog.cloudflare.com/full-stack-development-on-cloudflare-workers/#article","headline":"Your frontend, backend, and database — now in one Cloudflare Worker","description":"You can now deploy static sites and full-stack applications on Cloudflare Workers – the primitives are all here. Framework support for React Router v7, Astro, Vue, and more are generally available today, as is the Cloudflare Vite plugin. Connect to Postgres and MySQL databases with Hyperdrive.","image":"https://blog.cloudflare.com/_emdash/api/media/file/01KW49HVND9HN6Y1V243M8W4XB.png","url":"https://blog.cloudflare.com/full-stack-development-on-cloudflare-workers/","datePublished":"2025-04-08T14:05:00.000Z","dateModified":"2026-07-22T09:30:28.889Z","publisher":{"@type":"Organization","@id":"https://blog.cloudflare.com/#organization","name":"Cloudflare Blog"},"mainEntityOfPage":{"@type":"WebPage","@id":"https://blog.cloudflare.com/full-stack-development-on-cloudflare-workers/"}}
```

</fetched-web-content>
