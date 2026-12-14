# Input provenance

- `fib_array.cairo` is an unchanged copy of `examples/fib_array.cairo`
  from starkware-libs/cairo as present in the local isolated compiler at
  16cd0d6e568ca5f4fca6442813e1cf7173016d7b. The associated upstream
  license is retained in `LICENSE.apache-2.0`. To refresh from that tree,
  copy both files together.

```sh
cp workspace/uporder/examples/fib_array.cairo rounds/userreplay/
cp workspace/uporder/LICENSE rounds/userreplay/LICENSE.apache-2.0
```

- `consumer`, `division` and `hash` use the existing challenge
  files at `workloads/consumer/src/lib.cairo`, `workloads/division.cairo`
  and `workloads/hash.cairo`. The input bodies are compiled unchanged.
- `invoice.cairo` is an independent example for this replay.
- Both ordered pairs of numeric images and the separately named Sierra
  output in `programs.json.gz` are generated locally from these sources.
  Reproduce with `python3 rounds/userreplay/inputs_user.py` using the
  pinned release compilers. Capturing over a retained archive requires
  exact agreement.
