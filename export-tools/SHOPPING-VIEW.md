# Shopping sub-view (encrypted-only)

This extends the existing Day plan / Map / Planning share with a third Shopping view. It uses the same encrypted document and unlock; it adds no service, purchasing workflow, geolocation request or persistent wishlist state.

## Reproduce the exporter change

The authoritative editable generator is the local itinerary app's `scripts/export_share.py`. The app is not an independent Git checkout. `shopping-view.patch` is an incremental patch against the exporter already carrying the earlier public-JSON, fieldguide and group-plan changes (the version in use at Pages commit `34804de7968886a0f3a24c0bfb99a776a7ff479e`). Apply only if the functions/tab are not already present:

```sh
cd /path/to/itinerary-app
patch -p1 < /path/to/pages/export-tools/shopping-view.patch
ITINERARY_APP="$PWD" python3 -B -m unittest discover -s /path/to/pages/export-tools -p 'test_shopping_view.py'
```

Native trip data stays local; no private trip source, share key, booking identifiers or contact metadata is committed here. Existing safe exported group-plan metadata is unchanged.

## Native schema: `trip.shoppingList`

```json
{
  "schemaVersion": 1,
  "items": [{
    "id": "scissors",
    "target": "CANARY EL kitchen scissors",
    "area": "Kappabashi",
    "day": "2027-02-05",
    "status": "planned",
    "budget": "Local price unverified",
    "guidance": "Curated shopping guidance only; never copy raw private notes.",
    "japaneseRequest": "CANARYのELキッチンハサミはありますか？",
    "shops": [{
      "placeRef": "existing-saved-place-id",
      "address": "Optional verified exact branch address, without mutating saved places",
      "sources": [{"label": "Official reference", "url": "https://example.org/shop"}]
    }]
  }]
}
```

- Required strings: id, target, area, status, guidance. IDs must be unique lowercase alphanumeric/hyphen strings. Optional strings: budget, Japanese request and day.
- Status is exactly `planned`, `conditional` or `unscheduled`. Planned means an existing browsing slot, not stock, a purchase or a booking. Planned/conditional entries require a valid day within trip dates. Unscheduled entries can omit day; Mugen-an does so and remains explicitly closed Thursday, with Monday unapproved.
- At most 100 entries, 10 shops per entry, 10 source references per shop. Every shop must resolve to a saved place and have sources. Source URLs permit HTTP/HTTPS only, without embedded credentials or fragments. Invalid data raises before export replaces files. Privacy flags on items, shops and places exclude them; unknown metadata is not rendered.
- The renderer reads only the fields above plus saved shop name, address and existing Maps identity; it does not derive a shopping list from notes. Each actual shop has independent Maps search and current-location directions (no fixed origin), carrying a known Place ID when available. Links are external references, not copied/rehosted pictures.
- All displayed strings are escaped. Japanese requests are native, closed-by-default disclosures. View buttons, shop actions and disclosures have 44px minimum touch targets; the selected day and traveler persist across views.

## Privacy / machine-readable choice

Shopping is **encrypted HTML only**. `public_itinerary_json()` intentionally ignores `shoppingList`; the existing schema-2 public JSON remains **byte-identical**, not a second public shopping inventory. JSON's field allowlist and the encryption/unlock implementation are unchanged. Re-export HTML and JSON together and verify the latter's bytes stay equal.

## Preservation and tests

`fixtures/shopping-preservation.json` records the approved source immediately before this feature: visits, group metadata, saved-place file and public JSON hashes. It does not replace the older group-only fixture. All 81 visit objects (including times and alternatives), group metadata and all 47 existing photo assets remain unchanged. The old group suite's historic visit digest already failed before Shopping; it is intentionally not weakened.

`test_shopping_view.py` covers tab/rendering, native schema failure cases, privacy exclusions, ignored freeform metadata, HTML escaping, current-location Maps, exact-address overrides, fixture encryption, encrypted-only shopping and native preservation. Use disposable keys for fixture unlock checks. Publishing uses the existing key in memory, never printed or committed.

Browser checks: `shopping_browser_checks.js` is an in-page assertion harness after unlock. Run it on the selected Shopping page, resize to 320/390/1280, and review screenshots. It checks exact targets, Maps identities, touch targets, overflow, disclosure behavior, view switching and selected day/traveler persistence. Live checks must use the actual newly fetched encrypted page, not a local decrypted substitute.
