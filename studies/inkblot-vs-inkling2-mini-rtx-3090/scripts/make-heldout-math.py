#!/usr/bin/env python3
"""Create a fresh post-publication synthetic algebra test with exact integer keys."""
import json, random
from pathlib import Path

SEED=20261127074727
rng=random.Random(SEED)
rows=[]
for i in range(30):
    a=rng.randint(2,19); x=rng.randint(-25,25); b=rng.randint(-70,70); c=a*x+b
    rows.append({"id":f"LIN{i+1:02d}","category":"linear_equation","prompt":f"Solve for the integer x: {a}x + ({b}) = {c}. Return only the integer value of x.","answer":str(x)})
for i in range(30):
    r1=rng.randint(-20,20); r2=rng.randint(-20,20); s=r1+r2; p=r1*r2
    rows.append({"id":f"QUAD{i+1:02d}","category":"quadratic_roots_sum","prompt":f"Find the sum of the two roots, counting multiplicity, of x^2 - ({s})x + ({p}) = 0. Return only the integer sum.","answer":str(s)})
Path('suite/heldout_math.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows))
print(f"wrote {len(rows)} fresh problems; seed={SEED}")
