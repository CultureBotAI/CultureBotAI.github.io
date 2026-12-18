# Fleet #663, 2026-12-12. Read one persisted paired Chrome receipt and
# emit baseline/candidate medians plus observed limits. Run: jq -f THIS RECEIPT.
def distribution:
  sort as $v | ($v | length) as $n |
  {min: $v[0], median: (($v[(($n - 1) / 2 | floor)] + $v[($n / 2 | floor)]) / 2), max: $v[-1]};
if .canary != null then error("use a paired receipt") else
  {adapter, scope, summaries: [.trials | group_by(.variant)[] | . as $samples |
    {variant: $samples[0].variant, count: length,
     firstResultBytes: (map(.firstResult.bytes) | distribution),
     firstResultMs: (map(.firstResult.ms) | distribution),
     readyBytes: (map(.ready.bytes) | distribution), readyMs: (map(.ready.ms) | distribution),
     queries: ([.[] | .queries[]] | group_by(.value) | map({
       value: .[0].value, matches: .[0].matched, domMs: (map(.toMatchingDOM) | distribution),
       nextFrameMs: (map(.toNextFrame) | distribution)
     }))}]} end
