---
title: "Google: Consent Mode guide"
retrieved: 2026-11-23
fresh_until: 2026-12-23
query: "Google: Consent Mode guide"
sources:
  - https://developers.google.com/tag-platform/security/guides/consent
tags: [consent, analytics, webfetch]
---

# Google: Consent Mode guide

## Summary

Four signals; default before config; update on choice; the site stores the choice.

## Full content (verbatim)

### Source: https://developers.google.com/tag-platform/security/guides/consent (retrieved 2026-11-23)

Fetched https://developers.google.com/tag-platform/security/guides/consent from a non-preapproved source (HTTP 200 OK, text/markdown, 25104 characters).
<fetched-web-content>
> This page is for developers who maintain their own consent solution on their
> website and want to integrate consent mode. For an introduction to consent mode,
> read [Consent mode overview](https://developers.google.com/tag-platform/devguides/privacy#consent_mode_overview). If you use a Consent Management Platform (CMP)
> to obtain user consent, learn more about
> [how to set up consent mode with a CMP](https://support.google.com/tagmanager/answer/14009343#web-consent).

You can implement consent mode in a basic or advanced way. Check your company's
guidelines to pick an implementation method and which defaults to set. Learn
more about [basic versus advanced consent mode](https://developers.google.com/tag-platform/security/concepts/consent-mode#basic-vs-advanced).

> [!CAUTION]
>
> **Important** : Consent mode was updated in November, 2023 and
> now contains two additional parameters. If you already use consent mode,
> [upgrade to consent mode v2](https://developers.google.com/tag-platform/security/guides/consent#upgrade-consent-v2).
>
>
> Learn more about [Updates to consent mode for traffic in European Economic Area (EEA)](https://support.google.com/tagmanager/answer/13695607).

<button value="advanced" default="">Advanced consent mode</button> <button value="basic">Basic consent mode</button>

## Before you begin

Take the following into consideration before implementing consent mode:

- If you use Tag Manager and want to maintain your own banner, the recommended
  approach is loading your banner through the Tag Manager container. To do so,
  you need to [create a consent mode template](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis). Alternatively, you can use a
  consent mode template from the [Community Template Gallery](https://tagmanager.google.com/gallery/#/?filter=consent&page=1).

- If you use gtag.js, make sure you have installed the Google tag on every
  page of your website. The consent mode code gets added to each page of your
  website.

## Set up consent mode

To set up consent mode, you need to:

1. Before a user grants consent: [Set the default
   consent state](https://developers.google.com/tag-platform/security/guides/consent#default-consent).
2. [Update the consent state](https://developers.google.com/tag-platform/security/guides/consent#update-consent) based on the user interaction with your consent settings.

<br />

> [!CAUTION]
>
> **Important** : Make sure that consent updates are tracked on the
> page where they occur, before any page transition.
>
>
> The Google tag takes actions, such as writing cookies or sending events, in
> response to the command to ensure future events will include the full
> measurement data.

### Set the default consent state

Set a default value for each [consent type](https://developers.google.com/tag-platform/security/concepts/consent-mode#consent-types) you are using. By default, no
consent mode values are set.

It is best practice to scope the default consent settings to the regions where
you are surfacing consent banners to your visitors. This helps with preserving
measurement in regions where consent banners are required and Google tags adjust
their behavior accordingly. You also prevent any loss of measurement where there
are no consent banners or consent banners don't apply. See [Region-specific
behavior](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis#regional-behavior).

### Tag Manager

When you use Google Tag Manager, create your own template using the Tag
Manager consent APIs. The following [example](https://github.com/googleanalytics/gtm-consent-mode-examples/tree/main/vendor-agnostic-google-template) is available to reference as a
starting point.

Use the Tag Manager-specific APIs for managing consent states
`setDefaultConsentState` and `updateConsentState`. The `gtagSet` API can be
used to optionally set the `ads_data_redaction` and URL passthrough settings
as appropriate.

> [!IMPORTANT]
> **Important:** gtag commands are queued after all other pending messages and may not be processed before the next event begins. Don't use `gtag('consent','update',...)` methods instead of `updateConsentState`. For more information, see [How data layer information is processed](https://developers.google.com/tag-platform/tag-manager/datalayer#how_data_layer_information_is_processed).

### gtag.js

To adjust the default measurement capabilities, call the `gtag('consent',
'default', ...)` command on every page of your site before any commands that
send measurement data (such as `config` or `event`).

For example, to set deny consent for all parameters by default:

    gtag('consent', 'default', {
      'ad_storage': 'denied',
      'ad_user_data': 'denied',
      'ad_personalization': 'denied',
      'analytics_storage': 'denied'
    });

### Optional: Integrate with asynchronous consent management platforms

If your banner loads asynchronously, it might not always run before your
Google tags. To handle such situations, specify `wait_for_update` along with
a millisecond value to control how long to wait before data is sent.

For example, to deny `ad_storage` on a particular page by default, but to
allow your CMP to update consent status, use `wait_for_update`. In the
following code, `ad_storage` defaults to `denied`, and the consent tool is
given 500 milliseconds to call `gtag('consent', 'update', ...)` before tags
fire:

      gtag('consent', 'default', {
        'ad_storage': 'denied',
        'wait_for_update': 500
      });

### Update consent state

### Tag Manager

When you use a consent mode template, the user consent should automatically
update when the user interacts with the banner.

If you build a consent mode template yourself, use the Tag Manager-specific
APIs for managing consent states `setDefaultConsentState` and
`updateConsentState`. The `gtagSet` API can be used to optionally set the
`ads_data_redaction` and URL passthrough settings as appropriate.

> [!IMPORTANT]
> **Important:** gtag commands are queued after all other pending messages and may not be processed before the next event begins. Don't use `gtag('consent','update',...)` methods instead of `updateConsentState`. For more information, see [How data layer information is processed](https://developers.google.com/tag-platform/tag-manager/datalayer#how_data_layer_information_is_processed) and [Tag Manager consent mode support](https://support.google.com/tagmanager/answer/10718549).

### gtag.js

To send the user's consent status, use the `update` command. Since consent
mode doesn't save consent choices, update the consent status as soon as a
user interacts with your consent management solution. After a user grants
consent, persist their choice and call the update command accordingly on
subsequent pages.

It is up to you to ensure the correct values are set for all consent types.
For full details on supported types, read the [API reference](https://developers.google.com/tag-platform/gtagjs/reference#consent).

The following code example shows how to update the consent status to
`granted` when user agrees to all options:

    <!-- Send consent updates when users interact with your consent banner -->
    <script>
    function allConsentGranted() {
      gtag('consent', 'update', {
        'ad_user_data': 'granted',
        'ad_personalization': 'granted',
        'ad_storage': 'granted',
        'analytics_storage': 'granted'
      });
    }
    </script>
    <!-- Invoke your consent function when a user interacts with your banner -->
    <body>
      ...
      <button onclick="allConsentGranted()">Accept all</button>
      ...
    </body>

### Change user consent choices

Users can change their consent preferences after their initial interaction. For
example, a user who initially granted consent might later decide to revoke it
through your website's settings panel.

### Tag Manager

If you use a consent mode template, the user's consent should update
automatically when the user interacts with your banner or settings panel.

If you build a consent mode template yourself, use the `updateConsentState`
API to update the consent state when a user confirms their new preferences.

### gtag.js

To update the consent state at any time, use the `update` command. This
command is used for any change in consent state, including changing from
`'granted'` to `'denied'`.

**Example: Revoking consent**

If a user has previously granted consent for `analytics_storage` and
`ad_storage`, but now wishes to deny consent, send an `update` call
reflecting their new choice:

    // User updates their settings to deny consent
    gtag('consent', 'update', {
      'analytics_storage': 'denied',
      'ad_storage': 'denied',
      'ad_user_data': 'denied',
      'ad_personalization': 'denied'
    });

**Implementation considerations:**

1. **Persistence:** Ensure the user's updated consent choices are persisted, such as in a first-party cookie or local storage, so that the correct state is set on subsequent page loads.
2. **Timing:** Call the update command as soon as the user confirms their new preferences in your site's consent settings interface.

## Implementation example

The following example sets multiple consent mode parameters to `denied` by
default. After a user indicates their consent choices, the relevant parameters
are updated to `granted`.

> [!NOTE]
> **Note:** The consent states set in the following examples are not definitive. You are responsible for making sure that default consent mode is set for each of your measurement products to match your organization's policy.

### Tag Manager

For sites using Tag Manager, we recommend using a CMP to handle updates of
visitor consent choices. CMPs provide templates in the [Community Template
Gallery](https://tagmanager.google.com/gallery/#/?filter=consent&page=1) to create a tag for managing consent mode.

> [!NOTE]
> **Note:** If you cannot use a provided template, you can create one yourself. See [Create a consent mode template](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis) for a full [implementation example](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis#implementation_example) using Tag Manager Consent APIs.

If using a template is not possible, you can instead update the code on your
page as follows. The order of the code here is vital. **If your consent code
is called out of order, consent defaults won't work.**

    <script>
      // Define dataLayer and the gtag function.
      window.dataLayer = window.dataLayer || [];
      function gtag(){dataLayer.push(arguments);}

      // Set default consent to 'denied' as a placeholder
      // Determine actual values based on your own requirements
      gtag('consent', 'default', {
        'ad_storage': 'denied',
        'ad_user_data': 'denied',
        'ad_personalization': 'denied',
        'analytics_storage': 'denied'
      });
    </script>

    <!-- Google Tag Manager -->
    <script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':
    new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],
    j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
    'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
    })(window,document,'script','dataLayer','GTM-XXXXXX');</script>
    <!-- End Google Tag Manager -->

    <!-- Send consent updates when users interact with your consent banner -->
    <script>
      function allConsentGranted() {
        gtag('consent', 'update', {
          'ad_user_data': 'granted',
          'ad_personalization': 'granted',
          'ad_storage': 'granted',
          'analytics_storage': 'granted'
        });
      }
    </script>
    <!-- Invoke your consent function when a user interacts with your banner -->
    <body>
      ...
      <button onclick="allConsentGranted()">Accept all</button>
      ...
    </body>

### gtag.js

The order of the code here is vital. **If your consent code is called out of
order, consent defaults won't work**. Depending on business requirements,
specifics may vary, but in general, code should run in the following order:

1. Load the Google tag. This is your default snippet code. The default
   snippet should be updated (see below) to include a call to
   `gtag('consent', 'default', ...)`.

2. Load your consent solution. If your consent solution loads
   asynchronously, see [Integrate with asynchronous consent management
   platforms](https://developers.google.com/tag-platform/security/guides/consent#async) for how to make sure this happens in the correct order.

3. If not handled by your consent solution, call `gtag('consent', 'update',
   ...)` after the user indicates consent.

    <script>
    // Define dataLayer and the gtag function.
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}

    // Set default consent to 'denied' as a placeholder
    // Determine actual values based on your own requirements
    gtag('consent', 'default', {
      'ad_storage': 'denied',
      'ad_user_data': 'denied',
      'ad_personalization': 'denied',
      'analytics_storage': 'denied'
    });
    </script>
    <!-- Google tag (gtag.js) -->
    <script async src="//www.googletagmanager.com/gtag/js?id=TAG_ID">
    </script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){dataLayer.push(arguments);}

      gtag('js', new Date());
      gtag('config', 'TAG_ID');
    </script>

    <!-- Send consent updates when users interact with your consent banner -->
    <script>
      function allConsentGranted() {
        gtag('consent', 'update', {
          'ad_user_data': 'granted',
          'ad_personalization': 'granted',
          'ad_storage': 'granted',
          'analytics_storage': 'granted'
        });
      }
    </script>
    <!-- Invoke your consent function when a user interacts with your banner -->
    <body>
      ...
      <button onclick="allConsentGranted()">Accept all</button>
      ...
    </body>

## Upgrade to consent mode v2

As a part of Google's ongoing commitment to a privacy-centric digital
advertising ecosystem, we are strengthening the enforcement of our [EU user
consent policy](https://www.google.com/about/company/user-consent-policy/).

Learn more about Google's [Updates to consent mode for traffic in European
Economic Area (EEA)](https://support.google.com/tagmanager/answer/13695607).

Consent mode users need to send two new parameters in addition to `ad_storage`
and `analytics_storage`:

| Field Name | Allowed Values | Description |
|---|---|---|
| ` ad_user_data ` | ` 'granted' | 'denied' ` | Sets consent for sending user data related to advertising to Google. |
| ` ad_personalization ` | ` 'granted' | 'denied' ` | Sets consent for personalized advertising. |

## More consent mode features

Advanced consent features include the ability to:

- [Set which Google services you share data with](https://support.google.com/tagmanager/answer/12131703#CPS-selection&zippy=%2Cmanage-data-use-across-google-services) using the Google tag UI.
- Set behavior for a geographic region.
- Pass ad click, client ID, and session ID information in URLs when users have not granted consent for cookies.
- Fully redact (remove) ad information when users deny consent for ad cookies.

### Region-specific behavior

To set default consent states that apply to visitors from particular areas,
specify a region (according to [ISO 3166-2](https://en.wikipedia.org/wiki/ISO_3166-2#current-codes)) in your gtag consent default
command. Using region values lets you to comply with regional regulations.

You can set defaults for specific regions, and then set a different default for
all other regions. A gtag consent default command without a region parameter
sets the default for all visitors not covered by another region-specific
command.

### Tag Manager

If you are using a template to create your tag, it may have the controls to
set region-specific behaviour. If you are building a template tag on your
own, see [Create a consent mode template](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis) for more information on setting
[region-specific behavior](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis#regional-behavior).

### gtag.js

The following example sets `analytics_storage` to `denied` for users from
Spain and Alaska, and sets `ad_storage` to `denied` for all users.

> [!NOTE]
> **Note:** This is an example. You are responsible for making sure that consent mode is set for each of your measurement products to match your organization's policy.

```javascript
  gtag('consent', 'default', {
    'analytics_storage': 'denied',
    'region': ['ES', 'US-AK']
  });

  gtag('consent', 'default', {
    'ad_storage': 'denied'
  });
```

#### Most specific parameter takes precedence

If two default consent commands occur on the same page with values for a region
and subregion, the one with a more specific region will take effect. For
example, if you have `ad_storage` set to `granted` for the region US and
`ad_storage` set to `denied` for the region US-CA, a visitor from California
will have the more specific US-CA setting take effect. For this example, that
would mean a visitor from US-CA would have `ad_storage` set to `denied`.

| Region | `ad_storage` | Behavior |
|---|---|---|
| US | `'granted'` | Applies to users in the US that are *not* in CA |
| US-CA | `'denied'` | Applies to users US-CA |
| Unspecified | `'granted'` | Uses the default value of `'granted'`. In the example, applies to visitors that aren't in the US or in US-CA |

<br />

### Pass through ad click, client ID, and session ID information in URLs

When a user lands on your website after clicking an ad, information about the ad
may be appended to your landing page URLs as a query parameter. In order to
improve key event accuracy, this information is usually stored in first-party
cookies on your domain.

However, if `ad_storage` is set to `denied`, this information won't be stored
locally. To improve ad click measurement quality when `ad_storage` is `denied`,
you can optionally elect to pass information about ad clicks through URL
parameters across pages using URL passthrough.

Similarly, if `analytics_storage` is set to `denied`, URL passthrough can be
used to send event and session-based analytics (including key events) without
cookies across pages.

The following conditions must be met in order to use URL passthrough:

- Your Google tag or destination tag is consent-aware and present on the page.
- The advertiser has enabled the URL passthrough feature.
- Consent mode is implemented on the page.
- The outgoing link refers to the same domain as the current page's domain.
- A GCLID or DCLID is present in the URL (Google Ads and Floodlight tags only)

### Tag Manager

If you are using a template to create your tag, it may have the controls to
set URL passthrough. If you are building a template tag on your own, see
[Create a consent mode template](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis) for more information on setting [URL
passthrough](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis#url-passthrough) using the `gtagSet` custom template API.

Or, you can use the following options to set it in your destination tags,
Google tag, or Conversion Linker tag.

#### For **destination tags** and the **Google tag**:

1. In your workspace, open the **Tags** menu.
2. Edit an existing **Google tag** or **destination tag**, or create a new one.
3. In the **Configuration** settings, add a new parameter:
   - **Name** : `url_passthrough`
   - **Value** : `true`
4. **Save** the tag and publish the container.

> [!NOTE]
> **Note:** You must set URL passthrough consistently across your Google tags and destination tags.

#### For **Google Ads** and **Floodlight** tags connected through a Google tag:

To enable this capability, create (or use an existing) [conversion linker](https://support.google.com/tagmanager/answer/7549390)
tag and ensure **Enable linking on all page URLs** is checked. See [basic
setup](https://support.google.com/tagmanager/answer/7549390#basic) for instructions on how to create a conversion linker tag.

Alternatively, you can set the `url_passthrough` parameter to `true` on
every page of your site before the GTM install snippet.

    window.dataLayer = window.dataLayer || [];
    function gtag(){window.dataLayer.push(arguments);}
    gtag('set', 'url_passthrough', true);

### gtag.js

To enable this capability, set the `url_passthrough` parameter to `true`.
Add the following command to the default snippet before any `config`
commands:

    gtag('set', 'url_passthrough', true);

When using URL passthrough, a few query parameters may be appended to links as
users navigate through pages on your website:

- `gclid`
- `dclid`
- `gclsrc`
- `_gl`
- `wbraid`

For best results, ensure that:

1. Redirects on your site pass all the preceding query parameters.
2. Your analytics tools ignore these parameters in page URLs.
3. These parameters don't interfere with your site behavior.

> [!NOTE]
> **Note:** If your website uses query parameters to control site content or navigation, test that these parameters don't interfere with your site's behavior.

### Redact ads data

When `ad_storage` is `denied`, new cookies won't be set for advertising
purposes. Additionally, third-party cookies previously set on google.com and
doubleclick.net won't be used except for spam and fraud purposes. Data sent
to Google will still include the full page URL, including any ad click
information in the URL parameters.

### Tag Manager

If you are using a template to create your tag, it may have the controls to
further redact ads data. If you are building a template tag on your own, see
[Create a consent mode template](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis) for more information on [redacting ads
data](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis#redact_ads_data).

### gtag.js

To further redact your ads data when `ad_storage` is `denied`, set
`ads_data_redaction` to `true`.

    gtag('set', 'ads_data_redaction', true);

When `ads_data_redaction` is `true` and `ad_storage` is `denied`, ad click
identifiers sent in network requests by Google Ads and Floodlight tags will
be redacted. Network requests will also be sent through a domain without
third-party cookies, such as pagead2.googlesyndication.com.

> [!NOTE]
> **Note:** The `ads_data_redaction` parameter will have no effect when `ad_storage` is `granted`, or if the `gtag('consent')` command is not being used.

## Common issues

Review the following common issues encountered during implementation.

### Consent isn't updated on a transition page

When you implement advanced consent mode, you should call an update command on
the page where the user grants consent.

When a page loads with consent denied and then reloads with consent granted
after a consent change, Google tags may lose key data points from the
original page. Any subsequent reports may be incomplete.

For example, in Google Analytics, many sessions with consent could be missing a
session_start event.

To avoid this issue, call the update command whenever a user's consent state
changes.

### Consent updated immediately before page reload

In some cases, when a consent type updates from denied to granted, Google
tags may send measurements based on this update. If the update command
is called as the page unloads, the browser may cancel this network traffic
before it completes. Any subsequent reports may be incomplete.

If possible, ensure that update commands are logged well before the page
unloads.

## Next steps

- [Verify consent mode works](https://developers.google.com/tag-platform/security/guides/consent-debugging#start-debugging)

## Legacy tag controls

If you use legacy tags, such as ga.js, analytics.js, or conversion.js, update to
gtag.js or Google Tag Manager.

To learn more about other legacy tag's privacy controls, see the following
documentation:

- [Google Analytics](https://support.google.com/analytics/answer/9019185)
- [Google Ads](https://support.google.com/google-ads/answer/9606827)
- [Campaign Manager](https://support.google.com/campaignmanager/topic/6228828)

## Related links

- [Tag Manager consent APIs](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis)
- [Google tag consent APIs](https://developers.google.com/tag-platform/gtagjs/reference)
- [Create a consent mode template](https://developers.google.com/tag-platform/tag-manager/templates/consent-apis)
- [Community Template Gallery](https://tagmanager.google.com/gallery/#/?filter=consent&page=1)
- [Tag Manager consent mode support](https://support.google.com/tagmanager/answer/10718549)
- [Configure consent mode with Google Analytics](https://support.google.com/analytics/answer/10270783)
</fetched-web-content>
