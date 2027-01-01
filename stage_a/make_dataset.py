import random
import pandas as pd

random.seed(42)
districts = ["North", "South", "East", "West"]
call_types = ["Burglary", "Traffic", "Assault", "Cyber Fraud"]

rows = []
for i in range(1, 101):
    dist = random.choice(districts)
    ctype = random.choice(call_types)
    prio = 3 if ctype == "Cyber Fraud" else random.choice([1, 2, 3])
    resp = round(random.uniform(5.0, 18.5), 1)

    # Plant 5 clear Critical SLA Breaches (Priority 1 or 2 with response_min > 20)
    if i in (19, 29, 42, 77, 83):
        prio = random.choice([1, 2])
        dist = "South" if i in (19, 77) else ("North" if i == 29 else dist)
        resp = round(random.uniform(22.0, 30.5), 1)

    units = random.randint(2, 5) if ctype in ("Assault", "Burglary") else random.randint(1, 3)
    rows.append({
        "case_id": f"CAD-{1000 + i}",
        "district": dist,
        "call_type": ctype,
        "priority": prio,
        "response_min": resp,
        "units_sent": units,
    })

df = pd.DataFrame(rows)
df.to_csv("police_calls.csv", index=False)
breaches = df[(df["priority"].isin([1, 2])) & (df["response_min"] > 20)]
print(f"Created police_calls.csv ({len(df)} rows) | Planted SLA breaches: {list(breaches['case_id'])}")
