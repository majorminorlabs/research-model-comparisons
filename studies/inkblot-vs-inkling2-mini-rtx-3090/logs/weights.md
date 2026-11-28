# Model artifact provenance


No public Inkblot GGUF matching this recipe was found. Both arms used the same source-to-GGUF pipeline at the pinned llama.cpp b12810 commit `ca123ba76311290ec6ab041dd2058fed8d9f03d2`:

```sh
python3 engine/llama.cpp/convert_hf_to_gguf.py models/${ARM}-source --outfile models/gguf/${ARM}-f16.gguf --outtype f16
engine/llama.cpp/build/bin/llama-quantize models/gguf/${ARM}-f16.gguf models/gguf/${ARM}-Q4_K_M.gguf Q4_K_M
```

Source checkpoints downloaded from `thinkingmachines/Inkling-2-Mini` revision `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` and `Ex0bit/Inkblot-2-mini` revision `fb0b924f46a74331e34ce4f4288177f9dc0383c8`:

| Arm | Source file | Bytes | SHA-256 |
|---|---|---:|---|
| Base | `model-00001-of-00001.safetensors` | 19,526,019,168 | `65e60f51aa1284d4fb022584908c315270334d991828bb774af60584523539d1` |
| Inkblot | `model-00001-of-00001.safetensors` | 19,526,019,168 | `59312c8841614cff95b6531cd259235d0175b09220aed84eddeae8f3ed354b58` |
| Both | `mtp.safetensors` | 635,801,416 | `7c3b651317f01f73bcf4e1dceba66ef8b7e1a1eac6bc171e882e690a4b10a1d2` |

Remote SHA-256 manifest for source snapshots (including metadata): `logs/remote/remote/source-hashes.sha256`. Full conversion output manifest: `logs/remote/remote/gguf-hashes.sha256`. Used Q4_K_M GGUF SHA-256 values: base `e5b1fcd398333f533c7ffcb36062d6a77aa52329f45fe317a89839b55aab9416`; Inkblot `58ecaf1b2f1e3c27de7bd45d87fda01dc4cff8700f0275e266edeffd3dfd33df`. The converter made FP16 GGUFs first; both Q4_K_M outputs were produced by the same quantizer command. Each quantizer reported 24/704 tensors using fallback quantization; raw conversion/quantization output remains in the worker logs. Local artifact byte counts and post-transfer verification are recorded after collection.

| Source repo @ revision | Generated GGUF filename | Bytes | SHA-256 |
|---|---|---:|---|
| `thinkingmachines/Inkling-2-Mini` @ `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` | `base-f16.gguf` | 52,226,509,568 | `3787c4eae96270e94ad03e88f32cb74b1d844179cacf8968dbf204e199139444` |
| `thinkingmachines/Inkling-2-Mini` @ `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` | `base-Q4_K_M.gguf` | 17,478,094,208 | `e5b1fcd398333f533c7ffcb36062d6a77aa52329f45fe317a89839b55aab9416` |
| `Ex0bit/Inkblot-2-mini` @ `fb0b924f46a74331e34ce4f4288177f9dc0383c8` | `inkblot-f16.gguf` | 52,226,509,856 | `66e79d33f776fff282e5afd50a665f3527ac55919a055f3c273b1d944a3aa582` |
| `Ex0bit/Inkblot-2-mini` @ `fb0b924f46a74331e34ce4f4288177f9dc0383c8` | `inkblot-Q4_K_M.gguf` | 17,478,094,496 | `58ecaf1b2f1e3c27de7bd45d87fda01dc4cff8700f0275e266edeffd3dfd33df` |

## IQ3_S addition: downloaded artifacts and local verification

All IQ3 artifacts were downloaded/produced on the RTX 3090 24GB study system. The DASLab source and draft use `ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF` revision `f0da1097633dd7c2f5733e4077cff861be122245`. The base source and conversion were from `thinkingmachines/Inkling-2-Mini` revision `c9d028302cd0f035fdf8e7e91f089a4ce94d2195`; Inkblot source and conversion from `Ex0bit/Inkblot-2-mini` revision `fb0b924f46a74331e34ce4f4288177f9dc0383c8`. Commands used the pinned llama.cpp b12810 conversion and `llama-quantize ... IQ3_S` recipe for both generic arms; DASLab GSQ-RCO remains its separate non-uniform encoding.

| Source repo @ revision | File | Bytes | SHA-256 |
|---|---|---:|---|
| ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF @ `f0da1097633dd7c2f5733e4077cff861be122245` | `Inkling-2-Mini-GSQ-RCO-IQ3_S.gguf` | 11,425,259,648 | `8a3515374c3cd9b65a1677b17e805bb1e32df8e98756e5f0d2fe1837d62aa4cb` |
| Thinking Machines/Inkling-2-Mini @ `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` | `base-iq3-f16.gguf` | 52,226,509,568 | `9f9183d744dd9fb8152efe0e3ea717709896d3661150bd44bcde4d690be5aa5a` |
| Thinking Machines/Inkling-2-Mini @ `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` | `base-llama-IQ3_S.gguf` | 12,609,611,264 | `2f3023d94dbf0b6fbf9fcf0f64fdff3b7425aa9d61c6b9412cf9f353661df5ff` |
| Ex0bit/Inkblot-2-mini @ `fb0b924f46a74331e34ce4f4288177f9dc0383c8` | `inkblot-iq3-f16.gguf` | 52,226,509,856 | `9f4d629fa109c8af61ee8fb66a61eec3ec7fc345496f3021fd98e2b9e0245df2` |
| Ex0bit/Inkblot-2-mini @ `fb0b924f46a74331e34ce4f4288177f9dc0383c8` | `inkblot-llama-IQ3_S.gguf` | 12,609,611,552 | `325ac457ded7fcbc32163ca7acd674a0efbd28d425f547f4d1cea463ecc62217` |
| ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF @ `f0da1097633dd7c2f5733e4077cff861be122245` | `dspark-Inkling-2-Mini-Q8_0.gguf` | 404,128,576 | `7cca0010feae71c25c8530b202e05fd9d1eae09f635ae4f5f31b9f20470e8c48` |
| Thinking Machines/Inkling-2-Mini @ `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` | `model-00001-of-00001.safetensors` | 19,526,019,168 | `65e60f51aa1284d4fb022584908c315270334d991828bb774af60584523539d1` |
| Ex0bit/Inkblot-2-mini @ `fb0b924f46a74331e34ce4f4288177f9dc0383c8` | `model-00001-of-00001.safetensors` | 19,526,019,168 | `59312c8841614cff95b6531cd259235d0175b09220aed84eddeae8f3ed354b58` |
| Both source checkpoints | `mtp.safetensors` | 635,801,416 | `7c3b651317f01f73bcf4e1dceba66ef8b7e1a1eac6bc171e882e690a4b10a1d2` |

Conversion/quantization recipe for the matched generic arms:

```sh
python3 engine/llama.cpp/convert_hf_to_gguf.py models/source/${ARM} --outfile models/gguf/${ARM}-iq3-f16.gguf --outtype f16
engine/llama.cpp/build/bin/llama-quantize models/gguf/${ARM}-iq3-f16.gguf models/gguf/${ARM}-llama-IQ3_S.gguf IQ3_S
```


