# Proposed mapping response format: required source-column entries

**Current status, D29:** The owner separately authorized exactly one M02 pilot using this unchanged outbound candidate. The single-entry packet ran once and stopped: provider schema accepted, ten columns present, column 10 explicitly null and nine business pairs correct. The model's ambiguous=true flag for the extra column differs from the reference. The new draft awaits human review; no mapping approval was supplied. Original failed/rejected M02 evidence and scores remain unchanged. No broader batch was resumed.

**D28 proposal history:** Prepared locally on 2026-12-26 after the owner rejected actual M02-1, before any authorization of this changed outbound format. The prompt/schema has a separate wire hash. The ignored D28 preview remains byte-for-byte unchanged; D29's authorization and actual pilot evidence are stored separately in runs/phase5bc-m02-pilot-D29.

## Actual failure and preserved evidence

M02 returned nine suggestions for ten source columns. It listed column 10 in unmapped_columns but omitted that column's explicit null suggestion. The original JSON Schema accepts this because suggestions is an unconstrained array of generic suggestion objects. The unchanged application validator requires every exact source column, and correctly rejected the whole response. The owner explicitly rejected it for this reason; the existing mapping-review command recorded the decision without producing an approved mapping.

All nine returned field suggestions agree with the independently preserved source layout. That diagnostic comparison is distinct from whole-response usability. Under the frozen scorer the entire malformed M02 draft contributes nine misses; its scores are not revised. Response bytes, raw provider evidence, usage, previous attempts and ledger entries remain intact. Attempt 003's processing remains unknown, and the USD 0.9405 conservative reservation remains untouched.

## Proposed outbound changes

Keep the same model, endpoint, synthetic request input, role/canonical dictionary, no-tools/store-false settings, token bounds, prices and shared budget. Change only the mapping instructions, response format name and JSON Schema. The candidate protocol is version 2, kind mapping_response_by_column, mapping_version mapping-by-column-v2-candidate. Original v1 wire construction remains unchanged.

Replace the generic suggestions array with a required object keyed by physical source column. For M02 its required keys are column_1 through column_10; additionalProperties is false. Every key has one required suggestion object. Bind source_column and source_name to that exact column using single-value enums. Require all existing suggestion fields, including canonical_field, which remains role-compatible or explicitly null. Blank worksheet positions retain their physical indices rather than being renumbered.

Illustrative column-10 entry, **offline example only**, not a repaired or new actual model response:

```json
{
  "column_10": {
    "source_column": 10,
    "source_name": "=UNTRUSTED() <script>note</script>",
    "canonical_field": null,
    "evidence": ["Extra literal source header with no canonical target in this layout."],
    "ambiguous": false,
    "alternatives": [],
    "confidence": null
  }
}
```

The added instruction says to return exactly one complete entry under every required column_N key, including extras; never omit canonical_field; and never treat an entry in unmapped_columns as a replacement for a suggestion. Spreadsheet text remains untrusted data. Requiring an array length alone would not prevent duplicate identities or the wrong set of columns. Required object keys plus fixed identity enums address those structural defects; duplicate JSON keys remain rejected by the existing parser.

Keep unmapped_columns and unmapped_fields explicit. The offline normalizer checks the complete exact key/identity set, changes object entries to the existing ordered suggestion list and invokes the unchanged strict application validator. It never invents an entry, supplies a missing null, chooses a canonical field, edits a supplied suggestion or grants approval. Schema-valid but inconsistent cross-field inventories remain invalid. Correctness, ambiguity and human approval remain separate checks.

## Exact local preview and budget implications

The ignored local folder runs/phase5bc-mapping-format-proposal-D28 contains request.json, outbound_candidate.json, response_schema_candidate.json and proposal_manifest.json. The preview covers **M02 only**; it is not an executable/authorized packet. The new wire digest is `sha256:884e9d92d22275d06b54f47658751e927acb4eb6cd254274f9af1ded2b23c928`, versus original M02 digest `sha256:3e60232c17d2f92bc5d9001b306389660dc1179fab4efd00561d5d6cd3512faa`. Both include exact instructions/schema/settings and synthetic input.

The existing local tokenizer estimate, including its 1024-token allowance, rises from **2326 to 4724 input tokens**, below the existing 10000-token input limit. Output remains capped at 3000 tokens. These are estimates, not provider usage or charges. Any later approved executable packet must share the original ledger, USD 2 pre-tax total cap and 40-attempt cap. A submitted attempt would still require the existing USD 0.3135 conservative reservation before settlement. No new attempt or reservation was created. Current estimated costs plus reservations remain USD 0.94732125, leaving USD 1.05267875.

## Offline checks and limits

Under D28 the candidate was offline only. Under D29 its exact wire construction and normalization moved to src/actucheck/provider_mapping_v2.py, with compatibility exports retained at evaluation/mapping_format_candidate.py. OpenAIResponseProvider selects it only for a separately authorized by_column_v2 packet; original v1 wire_request remains unchanged. Regression tests cover the old omission, all seven prepared mapping layouts, missing/extra entries, duplicate/wrong identities, absent canonical_field/null or ambiguity, incompatible fields, boolean column indices, duplicate JSON keys, cross-field unmapped inconsistencies, blank header gaps, object ordering and unchanged original wire construction. Installed-SDK HTTP mocks verify full provider integration and separate raw/normalized evidence, stale authorization rejection and durable single-pilot bounds. Mocks remain explicitly offline evidence.

D28's offline checks did not establish provider acceptance or live reliability. D29 subsequently checked current official documentation and obtained one actual accepted response; that single result does not establish repeated-output reliability or broad quality. The strict original validator, financial behavior, dictionary and independent expectations remain unchanged. No other packet or model call is authorized by the pilot decision. All Phase 5, Phase 4, blind, D16/D18 and release gates remain in force.
