# Marketing strategy: vacuumadapter.com

**For:** Meloen Creations  
**Shop:** custom PETG vacuum hose adapters, Dutch default, English switch  
**Research date:** 31 December 2026 (Europe/Berlin)  
**Scope:** positioning, audience, offer, channels, pricing presentation, launch sequence, measurement, and extra domain names.

This document is a strategy, not a purchase order. No domains were bought. Nothing in the shop repository was changed.

---

## 1. Headline recommendation

Sell **one measured PETG adapter, printed in The Hague and shipped in the Netherlands**, to people whose hose or tool port is a few tenths of a millimetre off any catalogue size. Keep **vacuumadapter.com** as the only public shop. Buy a short list of extra names only as **301 redirects**. Do not open a second Dutch site, a plural English site, or a trademark domain.

The shop is already live. The marketing job now is to get the right Dutch workshop and household buyers to a configurator they can trust, then convert them with a clear price, a measuring guide, and a 30-day fit guarantee.

---

## 2. What was checked, and what was not

Primary sources used:

- Live site `https://vacuumadapter.com/` and related paths, plus redirects from `https://apps.meloencreations.com/vacuum` and `https://www.vacuumadapter.com/`.
- Studio page `https://meloencreations.com/`, which already links to vacuumadapter.com.
- Repository product, pricing, SEO, presets, glossary, legal terms, and blog copy.
- Competitor and marketplace pages that were fetched or returned by search: LST3D, WoodMetric, GEREED3D, Stofzakkie, bol.com, Marktplaats, Etsy, DustCoupler, FabParts, 3d-druckteile-nach-mass.de, They Make Things, Festool USA product page, Bosch Professional, Toolmax.
- Domain registry records: Verisign RDAP for `.com`, SIDN RDAP for `.nl`, Google Public DNS.

Not available, and therefore not invented:

- Search Console, Analytics, or paid keyword-volume data.
- Current Google or Bing rankings. Public search tools used here did **not** return pages from `vacuumadapter.com`. That is an observation about those tools on this date, not a claim that the site can never be indexed.
- Registrar checkout prices for the extra names. SIDN’s 2026 wholesale `.nl` fee and Verisign’s `.com` fee schedule are cited; retail prices vary by registrar and were not quoted from a live cart.
- WHOIS registrant names. `vacuumadapter.com` registrant details are privacy-redacted; the public RDAP country code is NL.
- `.eu` registry confirmation. Public DNS for `vacuumadapter.eu` returned NXDOMAIN, but EURid RDAP failed (HTTP 500, then TLS failure). Availability of that name is **not verified**.

Domain availability can change between this check and a registrar cart. Confirm again at purchase time.

---

## 3. Current public state of the shop

### Live URLs (checked 31 December 2026)

| URL | What it does today |
| --- | --- |
| `https://vacuumadapter.com/` | HTTP 200. Dutch configurator. Title: “Stofzuigeradapter op maat in PETG (32 mm, 35 mm, Festool D27, Dyson V6) — vacuumadapter.com”. Canonical `https://vacuumadapter.com/`. |
| `https://www.vacuumadapter.com/` | 301 to `https://vacuumadapter.com/`. |
| `http://vacuumadapter.com/` | 308 to HTTPS apex. |
| `https://vacuumadapter.com/?lang=en` | HTTP 200. English title, canonical, and `hreflang`. Visible headings in the first HTML response are still Dutch; JavaScript later swaps in English strings such as “Fits exactly. Even that one odd hose.” |
| `https://apps.meloencreations.com/vacuum` | 301 to `https://vacuumadapter.com/`. Same redirect for `/robots.txt` and `/sitemap.xml`. |
| `https://vacuumadapter.com/robots.txt` | Allows `/`, disallows `/admin`, `/api/`, `/orders/`, sitemap `https://vacuumadapter.com/sitemap.xml`. |
| `https://vacuumadapter.com/sitemap.xml` | 24 URLs: homepage, `/adapters`, `/meetgids`, `/blog`, four articles, and four legal pages, each in NL and EN, with hreflang. |
| `/blog`, `/adapters`, `/meetgids`, `/contact`, `/retour-en-pasgarantie` | HTTP 200. |
| `https://meloencreations.com/` | Studio homepage already presents VacuumAdapter and links to vacuumadapter.com. |

README and GLOSSARY in the repository still describe the shop as `apps.meloencreations.com/vacuum`. The live public URL is already vacuumadapter.com. Marketing copy, packing slips, and ads should use vacuumadapter.com only.

### Product facts that marketing may use

From the live shop, `presets.json`, glossary, terms, and SEO copy:

- Custom adapter: top end + bottom end, straight or bent, printed to order in PETG (stated as dimensionally stable to about 75 °C).
- Diameters in **0.1 mm** steps. Shop range used in SEO: 10–120 mm.
- Default print clearance **0.2 mm**, plus a **0.8 mm** lead-in chamfer.
- Phase 1 named connectors, both marked as H2D fit-tested in `presets.json`:
  - Festool CLEANTEC **D27** female socket (36.2 mm nominal bore). D36 is Phase 2 and must not be sold as a named connector yet.
  - **Dyson V6** male tip (34.1 mm OD, 30.7 mm groove) for V6 / DC35 / DC45 / DC52 / DC58 / DC59 only. Not for V7 and newer quick-release.
- 12 presets in three groups: Workshop, Household, Cordless. Several presets tell the buyer to measure, or require a measurement before checkout.
- Optional bend (−90° to 90°), flush edge, stopper ridge, wall thickness 2.0–4.0 mm.
- Free personal-use STL / OpenSCAD download, optional, not behind email.
- Prices include 21% VAT:
  - straight adapter **€16.95**
  - bend, flush edge, or stopper **€21.95**
  - extra identical copy **€11.95**
  - PostNL in NL **€6.95**, free from **€45.00**
- **30-day fit guarantee:** free reprint and reship if the delivered part differs from the ordered measurements; subsidized reprint **€9.95 + €6.95** if the customer measured wrong.
- Checkout: iDEAL | Wero via Mollie. Delivery currently **Netherlands only**.
- Custom-made goods: statutory 14-day withdrawal does not apply (terms cite Article 6:230p(f) BW). The fit guarantee is the commercial remedy.
- Legal line that must stay on every public surface: compatible part, not an official Festool / Dyson / Miele / Numatic / Kärcher / Bosch / Makita / Philips / Shark product; suction and dust extraction only.

Seller on the live site: MeloenCreations, Loosduinseweg 495a, 2571 AG Den Haag, KvK 42138346, btw NL004447993B36, `contact@meloencreations.com`.

### Domain registration of the live brand

Verisign RDAP for `VACUUMADAPTER.COM`:

- Status: active
- Registrar: InterNetX GmbH (IANA 151)
- Registered: 22 December 2026, 08:26 Europe/Berlin
- Expires: 22 December 2027, 08:26 Europe/Berlin
- Nameservers: `ns3.stratoserver.net`, `ns4.stratoserver.net`
- Public DNS A record: `87.106.4.117`
- `www` is a CNAME to the apex
- No MX records were returned for the apex on this date
- DNSSEC: not signed

The brand domain is already owned and serving the shop. The open question is which **extra** names to add as redirects.

### Live issues that affect marketing before spend

These are observed on the live site. They are listed because ads and English SEO will waste money until they are fixed. This strategy does not change the repository.

1. **English homepage is not server-rendered in English.** `?lang=en` has an English title and canonical, but the first HTML still shows Dutch H1/H2 and Dutch buttons such as “Schuift eroverheen”. Blog English pages are translated in the HTML. English search snippets and no-JS crawlers will see mixed language on the most important URL.
2. **Shipping is NL-only.** English pages still need to say that in the first screen. International English traffic cannot check out today.
3. **No mail on the brand domain** was visible in public DNS. Customer mail currently uses `@meloencreations.com`. That is acceptable at launch; a later `contact@vacuumadapter.com` is optional and separate from extra web domains.
4. **Search visibility is unproven.** Sitemap and robots exist. Public search tools used in this research did not return vacuumadapter.com pages. Submit the sitemap in Google Search Console and Bing Webmaster Tools; do not buy rankings.

---

## 4. Market and search intent

No keyword volumes were available. Intent is inferred from live result pages, not from invented traffic numbers.

### Three different Dutch jobs hide under “adapter”

| Searcher job | What they type (observed language) | What currently ranks / sells | Fit for this shop |
| --- | --- | --- | --- |
| Cheap household reducer | stofzuigeradapter, verloop 32 mm 35 mm, reduceerring | Stofzakkie rings from €1.67–€2.95; SQOON 32→35 at €4.99; Dyson V6→32 mm around €4.95–€6.99 | Weak. These buyers want a €3 part tomorrow. Compete only when the cheap ring failed or the size is not 32/35. |
| Tool dust extraction | stofzuigadapter, stofafzuigadapter, Festool D27 adapter | Makita/Bosch OEM adapters at Toolmax and Bosch; Festool D27 sleeves; 3D-printed D27 parts on Marktplaats at €6.50–€15; WoodMetric / GEREED3D from €7.95–€9.50 | Strong. This is the workshop buyer. |
| Measured custom adapter | stofzuigeradapter op maat | LST3D custom adapter in PLA Matte, pasgarantie, ships NL; WoodMetric configurable reducer at €9.50; EU print shops from about €6.49–€19+ | Strong. Direct category. |

“Stofzuigadapter” is used by tool brands and dealers (Bosch Professional, Makita listings, Toolmax “Stofafzuig adapters”). “Stofzuigeradapter” is the household and shop wording already used in this site’s Dutch title. Both belong in Dutch copy. The domain `stofzuigadapter.nl` matches the tool-trade spelling; `stofzuigeradapter.nl` matches the household spelling. Neither replaces the brand domain.

English intent splits the same way:

- Catalogue: “Festool D27 adapter”, “Dyson V6 adapter”, “32mm to 35mm vacuum adapter”
- Custom: “custom vacuum hose adapter”, “made to measure”
- Free files: Printables / MakerWorld parametric adapters, including D27 models

English buyers who own a printer are served by the free STL. English buyers who want a printed part cannot currently be shipped outside NL. English SEO is still worth doing for Dutch bilingual users, Belgian/Dutch-border searchers who can receive NL shipping only if they have an NL address, and later expansion. Paid English acquisition should wait until shipping exists or ads are geo-fenced to the Netherlands.

### Competitor map (prices as published on the cited pages)

**Made-to-measure print shops in or near NL**

- **LST3D** (`lst3d.nl/stofzuigeradapter-op-maat`): custom hose-to-tool adapter, round or rectangular machine end, PLA Matte, fit guarantee, iDEAL, shipping from €4.55, pickup in Vasse. This is the closest Dutch peer for “op maat”.
- **WoodMetric**: Festool-side adapters and a two-end reducer at **€9.50**, PETG or TPU, custom taper by message. Also listed on Marktplaats (for example Festool CLEANTEC to Starmix at €9.50).
- **GEREED3D**: model-specific Festool D27 to OF1010 at **€7.95**, cites Marktplaats reviews.
- **3DShaped** on Marktplaats: D27 adapters at **€6.50–€15**.

**Household catalogue shops**

- Stofzakkie, DeStofzuigerzak, Stofzuigerhuis, bol.com: cheap 32/35 rings and Dyson tips. Next-day promises. Price floor far below €16.95.

**Official / OEM**

- Festool D 27 connecting / reducing sleeves sold through dealers. Search snippets for one Leeuwarden dealer showed D27 sleeves around €22; that page returned 403 when fetched directly, so treat the dealer price as unconfirmed. Festool USA’s product page describes the D 27 DM-AS/CT sleeve with bayonet and bypass, without a fetched retail price.
- Bosch Professional stofzuigadapter for circular saws: €6.15 incl. VAT on the Bosch NL page.

**International custom print**

- DustCoupler: configurator, free files, printed parts shipped in the **US**.
- FabParts (Germany): PETG/PLA adapters from **€14.80**, 3–5 working days.
- 3d-druckteile-nach-mass.de: configurator from **€6.49**.
- They Make Things (Warsaw): dust adapters **€19–29**.
- Etsy: Festool D27 adapters commonly about **$9–$30**; made-to-measure PETG listings around **$18–$30**.
- US builders such as GulpDust and DuffAM serve inch-size shop-vac buyers, not NL PostNL checkout.

**Free file ecosystems**

Printables, MakerWorld, FittedPrints, and OpenSCAD generators. These are substitutes for people who already own a printer. The shop’s free STL is the right answer for that group; do not paywall it.

### What this shop can own

LST3D already occupies “op maat” in Dutch results for that phrase, in PLA, with a rectangular option this shop does not offer. WoodMetric and Marktplaats sellers occupy cheap Festool-adjacent prints. Household shops occupy 32/35 rings.

vacuumadapter.com can own the combination that those offers do not combine on one page:

1. Live configurator with 0.1 mm entry and a measuring guide.
2. Fit-tested CLEANTEC D27 socket and Dyson V6 tip.
3. PETG rather than PLA, with a stated heat limit.
4. VAT-inclusive price visible before email or account.
5. Free STL for people who print themselves.
6. 30-day fit guarantee with a cheap remake if the customer measured wrong.
7. Dutch default plus English, iDEAL, PostNL, KvK in The Hague.

Do not claim “only shop in the Netherlands”. LST3D, WoodMetric, and Marktplaats sellers are already selling.

---

## 5. Positioning

**Positioning line (NL):**  
Stofzuigeradapter op maat, tot op 0,1 mm, in slagvast PETG. Voor slangen en machinepoorten die nét niet passen. Geprint in Den Haag, 30 dagen pasgarantie.

**Positioning line (EN):**  
Custom vacuum hose adapter to 0.1 mm in tough PETG. For hoses and tool ports that miss every catalogue size. Printed in The Hague. Ships in the Netherlands. 30-day fit guarantee.

**Category:** measured workshop and household hose coupling, not a universal rubber cone and not a Festool OEM sleeve.

**Proof points, in this order:**

1. You enter the millimetres you measured.
2. Named ends that were physically fit-tested: CLEANTEC D27 socket; Dyson V6 tip for the listed models only.
3. PETG, 0.2 mm clearance, 0.8 mm lead-in.
4. Price from €16.95 including VAT, visible immediately.
5. If our print is off your ordered size, reprint and ship free within 30 days.
6. Compatible part, not an official brand product. Dust extraction only.

**Against the cheap ring:** a €2 ring is the right product when both ends are standard 32 or 35 mm and a friction fit is enough. This shop is for the leftover cases: tapered cuffs, odd sander ports, D27 bayonet to a non-Festool machine, Dyson V6 to a measured household wand, a bend or stopper.

**Against LST3D:** same “measure both ends” job. Difference to state factually: PETG vs their PLA Matte; 0.1 mm configurator; D27 and Dyson V6 named ends; free STL; The Hague vs Vasse. Do not attack their rectangular option; this Phase 1 shop does not offer square or rectangular ends. If a buyer needs a rectangular port, say so and do not stretch the claim.

**Against OEM Festool:** official sleeves exist for Festool-to-Festool work. This shop is for Festool hose to a measured non-Festool port, with the compatibility disclaimer.

**Voice:** workshop manual. Millimetres, photos of calipers, no “revolutionary fit”. The live homepage line “Past precies. Ook op die ene rare slang.” already matches this.

---

## 6. Audience

Priority is order of likely paid conversion in the current NL-only shop, not a traffic forecast.

### A. Workshop / dust-extraction buyer (primary)

- Owns a Festool CT extractor with D27 hose, or a 32/35 mm workshop hose (Bosch GAS, Kärcher WD/MV plain cuff, Makita).
- Tool port is oval, tapered, or a few tenths off.
- Has or will buy a caliper.
- Finds the shop via “Festool D27 adapter”, “schuurmachine stofzuiger aansluiten”, Marktplaats, or a makerspace.

Message: D27 socket on one end, your measured port on the other. Measure 15 mm back on a taper. PETG for a warm garage. Not D36 until that connector is fit-tested and published.

### B. Household mismatch buyer (secondary)

- New vacuum, old parquet brush, 32 vs 35 mm, Henry vs Miele.
- Often starts at bol.com or Stofzakkie.
- Comes here after a cheap ring leaked or a click-lock was required.

Message: presets for Miele 35, Henry 32, Philips, 32-to-35, with a clear note that Miele click-lock and Kärcher Clip 2.0 are not copied. Measure both ends. If a €3 ring already fits, they do not need this shop.

### C. Dyson V6 / DC owner (narrow, high intent)

- Wants 32 mm accessories on V6, DC35, DC45, DC52, DC58, DC59.
- Catalogue tips already sell for about €5.
- This shop wins when the other end is not 32 mm, or when they want a measured custom wand size.

Message: V6 tip only. Newer Dyson quick-release does not latch. Say that above the fold on any Dyson page.

### D. Maker with a printer (acquisition, not the P&L)

- Wants STL, already uses Printables.
- Free download is the product. Some later order a print, a second copy, or a reprint.

Message: download remains free and optional. Never gate it behind email.

### E. Trade / small workshop repeat buyer

- Several identical adapters for a crew or a tool wall.
- Extra copies at €11.95; free shipping from €45.

Message: quantity and the €45 threshold, on the cart, in both languages.

**Out of audience for now:** buyers outside NL; anyone needing D36, Dyson V7+, Miele click-lock, Kärcher Clip 2.0, antistatic certified hose, or compressed air / hot exhaust.

---

## 7. Offer

Keep the commercial offer identical to the live shop. Marketing should present it, not invent bundles that checkout cannot fulfil.

**Core offer**

- One custom PETG adapter, configured on vacuumadapter.com.
- Starting points: 12 presets, plus the `/adapters` combination directory.
- Buyer still measures. Presets are starting values, not a promise that a brand name is enough.

**Risk reversal**

- 30-day fit guarantee as defined in the terms.
- Measuring guide at `/meetgids` with photos.
- Subsidized remake if the customer measured wrong: €9.95 + shipping. Say this before checkout so it does not feel like a trap.

**Maker offer**

- Free personal-use STL, rate-limited, no email gate.
- Personal use only; commercial reprint needs permission (terms).

**What not to add yet**

- Fake “from €9.95” pricing. Live price is €16.95 / €21.95.
- EU shipping promises.
- D36, V7+, or rectangular ports.
- Email capture in exchange for price or STL.
- Official-brand language or Festool green trade dress.

**Optional later, after fit tests and shipping work:** D36 socket; more named connectors; BE/DE shipping. Each named connector stays unpublished until a physical H2D fit test passes.

---

## 8. Pricing presentation

The live prices are already coherent. Presentation should make the **landed** price obvious, because €16.95 plus €6.95 shipping is €23.90, which is the number a household buyer compares with a €3 ring.

**Always show, in NL and EN:**

- Product price including 21% VAT.
- Shipping €6.95, free from €45.00.
- NL-only delivery.
- Extra identical adapter €11.95.
- Complex options +€5.00 once (€21.95), including when bend, flush edge, and stopper are combined.

**Frame the price against the job, not against the €2 ring:**

- Workshop: compare with a failed tape joint, a lost workday, or an OEM sleeve that only fits Festool tools.
- Household: compare with buying a second brush set, after noting that a standard 32/35 ring is cheaper when it fits.
- Quantity: two identical adapters = €16.95 + €11.95 = €28.90, still under the €45 free-shipping line; three identical straight adapters = €16.95 + €11.95 + €11.95 = €40.85; add one more or a complex option to cross €45. Put that arithmetic on the cart, not in ads as a fake discount.

**Do not:**

- Hide VAT.
- Advertise “free shipping” without the €45 condition.
- Lead household ads with €16.95 as if it were a 32/35 ring.
- Discount the first order to chase catalogue shoppers. The cost of a wrong-fit reprint is already in the guarantee.

**Reprint pricing as a trust feature:** shop error = free; measurement error = €9.95 + €6.95. That is cheaper than a full new order and shows the shop expects measurement mistakes.

---

## 9. Channels

Dutch first. English content stays live, with ads geo-limited to the Netherlands until shipping expands.

### 9.1 SEO, Dutch

Goal: be findable for measured and workshop queries, not for every “stofzuigeradapter” query owned by catalogue shops.

**Already in place:** Dutch titles, hreflang, sitemap, `/adapters`, `/meetgids`, four knowledge articles, Organization/Product/FAQ schema on the homepage.

**Do next, in order:**

1. Search Console + Bing Webmaster: verify vacuumadapter.com, submit `https://vacuumadapter.com/sitemap.xml`, inspect homepage, `/adapters`, `/meetgids`, and the hose-sizes article.
2. Keep one canonical host: `https://vacuumadapter.com/`. Extra domains only 301 here.
3. Give each high-intent job a crawlable page that already exists or can be grown from `/adapters` and the blog:
   - Festool CLEANTEC D27 to a measured tool port
   - 32 mm to 35 mm, with the “cheap ring vs measured adapter” distinction
   - Dyson V6 / DC35–DC59, with the V7 exclusion
   - How to measure slides-over vs slides-in
4. Use the Dutch words people actually use: stofzuigeradapter, stofzuigeradapter op maat, stofzuigadapter, verloopstuk, Festool D27 adapter, 32 mm 35 mm.
5. Internal links: every article CTA should open a real preset. (Blog data currently references some preset ids such as `miele-35-to-32` and `karcher-wd-35` that do not match `presets.json` ids `miele-35-plain` and `karcher-wd-mv-dn35`. Check those CTAs before promoting the articles.)
6. Earn links from pages that already mention the studio: meloencreations.com is done; add the same URL on invoices, packing slips, and any maker profiles.

**Dutch queries to write for (intent, not volume):**

- stofzuigeradapter op maat
- Festool D27 adapter schuurmachine / 32 mm / 35 mm
- stofzuigerslang past niet op machine
- 32 mm naar 35 mm past niet (after cheap ring)
- Dyson V6 adapter 32 mm — only with the model limit
- stofzuigerslang opmeten schuifmaat

**Queries to treat carefully:**

- bare “stofzuigeradapter” and “verloop 32 35”: catalogue intent, low conversion at this price.
- “stofzuigadapter” without “op maat”: often OEM tool-adapter intent.

### 9.2 SEO, English

Keep English URLs (`?lang=en`) and the English blog. Before any English campaign:

- Server-render the English homepage, same as the blog.
- Put “Ships within the Netherlands only” in the English hero or price block.
- Keep trademark disclaimers in English.

English pages can still help Dutch users who switch language, and they document the product for later EU shipping. They are not a reason to buy `vacuumadapters.com` as a second site.

`hreflang` already points NL to `/` and EN to `/?lang=en`. Extra domains must not get their own hreflang cluster.

### 9.3 Marketplaces

Marketplaces are discovery, not the brand home. Every listing points to vacuumadapter.com for custom sizes.

**Marktplaats (first marketplace):**

- Observed D27 listings at €6.50–€15 from 3DShaped, WoodMetric, and similar sellers.
- List a small set of **fit-tested starting configurations**, not 200 fake SKUs:
  - CLEANTEC D27 socket to a measured 32 mm or 35 mm tube, with “meet uw maat, wij printen op 0,1 mm”
  - Dyson V6 to 32 mm, with the model exclusion in the title
- Price at or near the shop price, including a note that shipping is PostNL €6.95.
- Photos: caliper, D27 twist-lock, finished PETG part. No Festool logo as if it were OEM.
- Custom millimetre orders: “configureer op vacuumadapter.com”.
- Do not list D36 or V7.

**bol.com / Amazon.nl:**

- Catalogue 32/35 and Dyson tips already sit at a few euros. A custom made-to-measure listing is operationally awkward (returns, size variants, “universal” expectations).
- Revisit only after Marktplaats and organic search produce fit-success data. If listed later, use a made-to-order flow, not a fake universal SKU.

**Etsy:**

- English custom PETG adapters already sell around $18–$30, often from US/EU makers.
- NL-only shipping makes Etsy a poor first channel. Revisit when EU shipping exists. The free STL should not be uploaded as a paid Etsy file.

### 9.4 Content

The knowledge base already has four articles (bags, HEPA, hose sizes, workshop vs household). The hose-sizes article is the commercial one. The others can attract adjacent search, but they should not become a general vacuum magazine.

**Next articles, each tied to a preset and the measuring guide:**

1. Festool D27 hose on a non-Festool sander: what the bayonet actually is, and why D27 is not “27.0 mm”.
2. Why a 32/35 ring fails: taper, oval ports, click-locks.
3. PETG vs PLA for a hose adapter in a warm shed (shop claim: PETG to about 75 °C; do not invent lab numbers).
4. Dyson V6 vs newer quick-release: how to tell which machine you have.
5. Worked measuring examples: Makita BO5041, Miele 35 mm wand, Henry 32 mm, with “measure yours”.

Publish NL and EN together. Keep the trademark and dust-only notices.

Short video later: 30 seconds of caliper, configurator, printed part clicking onto D27. Host on the site first; YouTube is optional.

### 9.5 Partnerships

Small, local, and specific. No paid “influencer kits” at this order value.

- The Hague / Zuid-Holland makerspaces and woodworking clubs: measuring evening, caliper, one printed sample.
- Independent tool repairers and Festool dealers who already get “my hose does not fit that sander”. Offer a referral card with vacuumadapter.com, not a wholesale discount that breaks €16.95.
- LST3D is a peer, not a partner to copy. Do not scrape their catalogue.
- meloencreations.com already links the shop. Keep that link on the apex brand.

Do not imply Festool, Dyson, or Makita endorsement.

### 9.6 Paid search and social

Start paid only after: Search Console is verified, English SSR is fixed if English ads run, conversion events fire on paid orders, and the measuring guide is one click from the ad landing URL.

**Dutch Google Ads, small budget, exact/phrase only:**

- festool d27 adapter
- stofzuigeradapter op maat
- stofzuigerslang adapter schuurmachine
- dyson v6 adapter (with ad text that excludes V7+)

Negative keywords: gratis, stl, marktplaats used, handleiding pdf, stofzuiger kopen, zakken, filter.

Landing: homepage or `/adapters`, never a blog post about vacuum bags.

**Skip at launch:** Performance Max, broad “stofzuigeradapter”, Meta catalogue ads for a €3-looking product, English ads outside NL.

**Retargeting:** only after consent (the site already gates GTM on opt-in). Cart abandon is less useful than “opened configurator, did not order” if that event exists; do not add tracking that bypasses consent.

### 9.7 Email

Transactional mail already exists (order confirmation, posted, contact). Use it.

- Confirmation: configuration millimetres, fit-guarantee rules, measuring reminder.
- Dispatch: PostNL, 30-day window start.
- Optional, after delivery: one mail asking whether the fit was right, with a link to the guarantee page. No newsletter until there is a real reason to write again.

Do not collect emails to reveal price or STL. Do not buy lists.

A branded mailbox on vacuumadapter.com can wait until MX is configured. Until then, keep `contact@meloencreations.com` consistent everywhere.

---

## 10. Launch sequence

The shop is already public. Treat this as a **go-to-market sequence**, not a first deploy.

### Stage 0 — Make the live shop safe to promote (before ads)

- Confirm every public link uses `https://vacuumadapter.com/`.
- Verify Search Console and submit the sitemap.
- Server-render English homepage copy.
- Check blog CTAs against real preset ids.
- Keep NL-only shipping visible on EN pages.
- Photograph three real printed parts: D27 to 32 mm, 35 to 32 mm, Dyson V6 to 32 mm. Use those photos in ads and Marktplaats.
- Decide extra domains (section 12) and set 301s before printing cards.

### Stage 1 — Dutch organic and local proof (first weeks)

- Publish or refresh the D27 and measuring articles.
- List 2–3 Marktplaats ads.
- Ask the first real buyers for fit photos, with permission.
- Watch fit-guarantee claims daily.

### Stage 2 — Workshop distribution

- Makerspace visit or club demo.
- Dealer/repair referral cards.
- Second content wave: Dyson model check, PETG vs PLA.

### Stage 3 — Paid Dutch search

- Exact-match campaigns only.
- Pause any query whose searchers wanted a €3 ring or a free STL and bounced.

### Stage 4 — Expand only after operations allow it

- EU shipping, then reconsider Etsy and English ads.
- D36 or other named connectors only after H2D fit tests.
- Brand mailbox on vacuumadapter.com if support volume justifies it.

Do not run Stage 3 while Stage 0 English or shipping copy is still wrong.

---

## 11. What to measure

Use Search Console for queries and coverage. Use consented analytics plus order data for conversion. Do not invent baselines; record the first 30 days as the baseline.

**Acquisition**

- Indexed URL count vs sitemap (24 URLs today).
- Queries that produced impressions: split catalogue vs “op maat” vs D27 vs Dyson.
- Clicks from meloencreations.com, Marktplaats, and ads, separately.

**Configurator**

- Sessions that open a preset vs fully custom.
- Share of sessions that open `/meetgids`.
- STL downloads vs paid orders (maker vs buyer).
- Language: NL vs EN sessions, and EN bounce if shipping copy is weak.

**Commerce**

- Orders, revenue including VAT, average order value.
- Straight vs complex mix.
- Quantity > 1 share.
- Free-shipping threshold hit rate.
- Payment method success (iDEAL).

**Fit and trust**

- Fit-guarantee claims per 100 orders.
- Split: shop print error vs customer measurement error.
- Reprint turnaround.
- Refunds / complaints.
- Named-connector orders (D27, Dyson V6) vs sized-tube only.

**Unit economics to watch (from shop rules, not from invented costs)**

- Reprint cost on shop-error claims.
- Support time on measurement questions.
- Marketplace fees vs direct orders.

**Decision rules**

- If most paid orders are D27 or odd workshop sizes, keep spend on workshop queries.
- If household 32/35 traffic does not convert, stop bidding on those terms; keep the preset for people who already failed with a ring.
- If EN traffic cannot check out, do not buy EN ads.
- If fit-error reprints cluster on one preset, fix the preset defaults or the measuring copy before buying more traffic.

---

## 12. Domain recommendation

### Direct answer

**Yes, buy a few extra domains — as redirects only — with conditions.**

Keep **vacuumadapter.com** as the primary brand domain. It is already registered, live, and used in SEO, watermarks, mail templates, and the studio site.

Buy these if a registrar cart still shows them available, then 301 every path to the same path on `https://vacuumadapter.com/`:

1. **stofzuigeradapter.nl** — first extra name. Correct Dutch product wording used in the live title.
2. **stofzuigadapter.nl** — the name asked about. Matches tool-trade spelling (“stofzuigadapter”) used by Bosch and dealers. Useful shorthand and mistype of the longer Dutch word.
3. **vacuumadapters.com** — the other name asked about. Plural typo of the live brand. Cheap insurance if the cart price is ordinary retail, not a premium aftermarket price.
4. **vacuumadapter.nl** — brand plus Dutch TLD. Helps type-in and local trust; still a redirect, not a second site.

Skip everything else unless a later, specific need appears.

### Checks on 31 December 2026

| Name | Registry / DNS result | Live site? | Recommendation |
| --- | --- | --- | --- |
| vacuumadapter.com | Verisign RDAP: active, registered 22 Dec 2026, InterNetX, STRATO NS, A 87.106.4.117 | Yes, the shop | **Primary. Keep.** |
| www.vacuumadapter.com | CNAME to apex, 301 to apex | Redirect already | Keep as-is. |
| stofzuigadapter.nl | SIDN RDAP HTTP 404, status `free`. Google DNS NS: NXDOMAIN (Status 3) | No | **Buy as redirect**, second to the longer Dutch name. |
| stofzuigeradapter.nl | SIDN RDAP HTTP 404, status `free`. Google DNS NS: NXDOMAIN | No | **Buy as redirect. Highest-value extra name.** |
| vacuumadapters.com | Verisign RDAP HTTP 404. Google DNS NS: NXDOMAIN | No | **Buy as redirect** if the price is a normal `.com` registration. |
| vacuumadapter.nl | SIDN RDAP HTTP 404, status `free`. Google DNS NS: NXDOMAIN | No | **Buy as redirect.** |
| stofzuigeradapter.com | Verisign RDAP HTTP 404. Google DNS NS: NXDOMAIN | No | Optional later. Lower priority than the `.nl` pair. |
| vacuum-adapter.com | Google DNS NS: NXDOMAIN. Verisign RDAP HTTP 404 | No | Optional typo catch. Skip if budget is tight. |
| vacuumadapter.eu | Google DNS NS: NXDOMAIN. EURid RDAP **not verified** (500 / TLS failure) | Unknown | **Skip for now.** Recheck only when EU shipping exists. |
| stofzuigeradapters.nl | SIDN RDAP status `free` | No | Skip. Plural of a redirect adds little. |
| vacuumadapters.nl | SIDN RDAP status `free` | No | Skip. |
| stofafzuigadapter.nl | SIDN RDAP status `free` | No | Skip unless workshop ads later prove this exact phrase converts. |
| cleantecadapter.nl | SIDN RDAP status `free` | No | **Avoid.** CLEANTEC is Festool’s name. |
| stofzuigadapters.nl | SIDN RDAP HTTP 429 (rate limit) on recheck; earlier Google DNS NS was NXDOMAIN | No | Treat as **unverified**. Not needed. |

SIDN status `free` means the registry reported the `.nl` name as free at lookup time. It is still not a completed purchase. Someone else can register it first.

### Why these, and why redirects

**Primary brand domain: vacuumadapter.com**

- Already live, already canonical, already on meloencreations.com.
- `.com` works for Dutch and English on one host, which matches the bilingual shop.
- Splitting Dutch onto `.nl` and English onto `.com` would split signals and duplicate the catalogue.

**stofzuigeradapter.nl**

- Matches the Dutch product noun on the live title.
- Dutch buyers trust `.nl` for a local webshop.
- Exact-match domains are a weak ranking lever on their own. The value is type-in, spoken URL, and keeping a competitor off the obvious Dutch name.
- Must 301 to vacuumadapter.com. A second Dutch site would compete with the brand.

**stofzuigadapter.nl**

- Shorter trade form. Bosch Professional titles a product “Stofzuigadapter”. Dealers use “stofzuigadapter” and “stofafzuigadapter”.
- People who hear the brand may drop “er”.
- Same rule: redirect only.
- If only one Dutch extra name is bought, buy **stofzuigeradapter.nl** first. Add stofzuigadapter.nl if both are still free and the yearly cost is small.

**vacuumadapters.com**

- Plural of the live brand. Common typing error.
- No live site was found. A 2008 forum post mentioned the email `vacuumadapters(at)cox.net`; that is not evidence of a current website.
- Worth a normal registration. Not worth a premium purchase, and not worth a second English shop.
- Tradeoff: small typo recovery vs yearly `.com` renewal. At this shop’s order value, one extra `.com` is reasonable; a portfolio of plurals is not.

**vacuumadapter.nl**

- Protects the brand in the Dutch TLD.
- Same redirect rule.

### How redirects should work

- HTTPS on every extra name.
- `301` (permanent) to the matching path on `https://vacuumadapter.com/`.
- Preserve query strings, including `?lang=en` and configurator parameters.
- `www` and apex both redirect.
- Do not serve a copy of the shop on the extra host.
- Do not put extra hosts in the sitemap or in hreflang.
- After redirects work, add the extra names as Search Console properties only to confirm they redirect; the sitemap stays on vacuumadapter.com.
- Optional: mail on extra domains is unnecessary. Keep one support address.

### Cost, without inventing cart prices

- SIDN: 2026 wholesale `.nl` fee about **€4.38 per year excluding VAT**, charged to registrars. Retail is set by the registrar. [SIDN prices](https://www.sidn.nl/en/our-prices)
- Verisign: `.com` wholesale **US $10.97 per year** from 1 November 2026, excluding ICANN fee and registrar markup. [ICANN .com fee schedule](https://itp.cdn.icann.org/en/files/registry-agreements/com/com-fees-01-11-2026-en.pdf)
- Four extra names are a small yearly cost next to one reprint or one day of ads. The expensive mistake is running four indexable sites.

Confirm the registrar’s first-year and renewal price before paying. First-year promotions are irrelevant; judge the renewal.

### Main tradeoff

**Dutch findability and type-in vs one international brand.**

- `.nl` names match how Dutch buyers say the product and look local.
- `.com` is already the brand, the English URL, and the watermark on generated files.
- Redirects capture the Dutch names without splitting SEO.
- Extra `.com` plurals only catch typos.
- Cost stays low if the set stays small.
- Buying names that include CLEANTEC, Festool, or Dyson creates trademark risk and is out of scope.

### Names to avoid

- Any name that presents the shop as Festool, CLEANTEC, Dyson, or another OEM.
- A second live shop on `.nl` “for Dutch SEO”.
- Parking pages, affiliate pages, or “coming soon” on extra domains.
- Long keyword strings (`goedkope-stofzuigeradapter-op-maat.nl` and similar).

---

## 13. Practical copy rules

Use on ads, Marktplaats, and landing pages, in both languages:

- Compatible part. Not an official product of the listed brands.
- Suction and dust extraction only.
- Measure both ends. Presets are starting points.
- D27, not D36. Dyson V6 and listed DC models, not V7+.
- Miele plain 35 mm tube, click-lock not copied. Kärcher Clip 2.0 not supported.
- PETG, printed to order, NL shipping, 30-day fit guarantee.
- Price including VAT. STL download free and optional.
- URL: vacuumadapter.com.

---

## 14. Sources

Live shop and studio:

- https://vacuumadapter.com/
- https://vacuumadapter.com/?lang=en
- https://vacuumadapter.com/robots.txt
- https://vacuumadapter.com/sitemap.xml
- https://vacuumadapter.com/blog?lang=nl
- https://vacuumadapter.com/adapters?lang=nl
- https://apps.meloencreations.com/vacuum
- https://meloencreations.com/

Repository (read, not modified):

- `/agent/repos/festool-cleantec-adapter-tool/README.md`
- `/agent/repos/festool-cleantec-adapter-tool/GLOSSARY.md`
- `/agent/repos/festool-cleantec-adapter-tool/shop/seo.py`
- `/agent/repos/festool-cleantec-adapter-tool/presets.json`
- `/agent/repos/festool-cleantec-adapter-tool/shop/blog_data.py`
- `/agent/repos/festool-cleantec-adapter-tool/shop/domain.py`
- `/agent/repos/festool-cleantec-adapter-tool/shop/legal_views.py`

Market pages:

- https://www.lst3d.nl/stofzuigeradapter-op-maat
- https://woodmetric.nl/products/verloopstuk-voor-stofzuigerslang-kies-je-eigen-aansluitingen
- https://woodmetric.nl/products/festool-male-adapter-voor-stofzuigerslang-kies-je-aansluiting
- https://gereed3d.nl/products/festool-stofzuigeradapter-d27-naar-of1010
- https://www.stofzakkie.nl/onderdelen/adapters
- https://www.marktplaats.nl/q/d27+cleantec+adapter/
- https://www.bol.com/nl/nl/p/karzo-2-stuks-stofzuigeradapters-universele-32-mm-naar-35-mm-stofzuigerslangconverter-voor-het-omzetten-van-stofzuigeraansluitingen/9300000260320319
- https://www.etsy.com/search?q=festool+d27+adapter
- https://dustcoupler.com/
- https://fabparts.de/produkt/absaugadapter
- https://3d-druckteile-nach-mass.de/adapter
- https://theymakethings.com/
- https://www.bosch-professional.com/nl/nl/slangaansluitadapter-voor-handcirkelzagen-2868457-ocs-ac/
- https://www.toolmax.nl/categorie/3549/stofafzuig-adapters.html
- https://www.festoolusa.com/accessories/dust-extraction/suction-hoses-and-cleaning-accessories/connecting-sleeves/577162---d-27-dm-asct

Domain and fee sources:

- https://rdap.verisign.com/com/v1/domain/vacuumadapter.com
- https://rdap.registrar.internetx.com/domain/VACUUMADAPTER.COM
- https://rdap.sidn.nl/domain/stofzuigadapter.nl (and the other `.nl` names in the table)
- https://dns.google/resolve?name=vacuumadapter.com&type=A
- https://www.sidn.nl/en/our-prices
- https://itp.cdn.icann.org/en/files/registry-agreements/com/com-fees-01-11-2026-en.pdf
