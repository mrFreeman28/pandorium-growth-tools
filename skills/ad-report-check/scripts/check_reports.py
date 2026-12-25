#!/usr/bin/env python3
"""Reads ad and store report exports (CSV or TSV) and prints totals and rows to review as JSON.

Standard library only. It opens the files named on the command line, sends nothing anywhere and writes no files.
From a Shopify orders export it uses only order number, status, currency, dates and amounts.

python3 check_reports.py google.csv meta.csv shopify.csv [--max-cost 40] [--break-even-roas 2.5]
"""
import argparse
import csv
import io
import json
import re
import sys

NAMES = {
    "cost": ["cost", "amount spent", "spend"],
    "clicks": ["clicks", "link clicks", "clicks (all)"],
    "impressions": ["impr.", "impressions"],
    "conversions": ["conversions"],
    "value": ["conv. value", "conversion value", "purchases conversion value", "website purchases conversion value"],
    "purchases": ["purchases", "website purchases"],
    "results": ["results"],
    "result_type": ["result type", "result indicator"],
    "frequency": ["frequency"],
    "lost_budget": ["search lost is (budget)", "search lost top is (budget)"],
    "lost_rank": ["search lost is (rank)", "search lost top is (rank)"],
    "currency": ["currency code", "currency"],
    "status": ["campaign status", "campaign delivery", "ad set delivery", "ad delivery", "delivery status", "status"],
    "from": ["reporting starts"],
    "to": ["reporting ends"],
}
LABELS = ["search term", "search keyword", "keyword", "ad name", "ad set name", "ad group", "campaign name", "campaign"]
PARENTS = ["campaign name", "campaign", "ad set name", "ad group", "match type"]
SEGMENTS = ["day", "week", "month", "quarter", "year", "device", "age", "gender", "platform", "placement", "country", "region", "network", "conversion action", "hour of the day", "impression device"]


def read_rows(path):
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace")
    sample = "\n".join(text.splitlines()[:6])
    sep = max("\t,;", key=sample.count)
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=sep)]


def norm(h):
    return re.sub(r"\s+", " ", h.strip().lower())


def base(h):
    """'Amount spent (USD)' -> 'amount spent'."""
    return re.sub(r" \([a-z]{3}\)$", "", norm(h))


def number(s):
    """Returns a float, or None for a blank or '--'. Raises ValueError when the text is not a plain number."""
    s = s.replace("\u00a0", "").replace(" ", "").replace("%", "")
    s = re.sub(r"^(-?)(?:[A-Z]{1,3})?[$\u20ac\u00a3]", r"\1", s).lstrip(">")
    if s in ("", "-", "--", "\u2014") or s.startswith("<"):  # "< 10%" is not an exact figure
        return None
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    elif not re.fullmatch(r"-?\d*\.?\d+", s):
        raise ValueError(s)
    return float(s)


def find_header(rows):
    for i, r in enumerate(rows[:12]):
        b = [base(c) for c in r]
        if "financial status" in b and "name" in b:
            return i, "shopify_orders"
        if "net sales" in b or "total sales" in b:
            return i, "shopify_sales"
        if "amount spent" in b:
            return i, "meta"
        if "cost" in b and ("clicks" in b or "conversions" in b or "impr." in b):
            return i, "google"
    raise ValueError("No known header row. Expected a Google Ads, Meta Ads or Shopify export with English column names.")


def columns(head):
    b = [base(h) for h in head]
    col = {k: next((b.index(n) for n in ns if n in b), None) for k, ns in NAMES.items()}
    return b, {k: v for k, v in col.items() if v is not None}


def cell(r, i):
    return r[i] if i is not None and i < len(r) else ""


def r2(x):
    return None if x is None else round(x + 0.0, 2)


def ads(path, rows, h, kind, max_cost, be_roas):
    b, col = columns(rows[h])
    out = {"file": path, "type": kind, "notes": []}
    if len(set(b)) != len(b):
        out["notes"].append("Some columns appear twice. The first one was used.")
    label = next((b.index(n) for n in LABELS if n in b), None)
    if label is None:
        raise ValueError("No campaign, ad or search term column.")
    out["level"] = b[label]
    parents = [b.index(n) for n in PARENTS if n in b and b.index(n) != label]
    split = [s for s in SEGMENTS if s in b]
    if split:
        out["notes"].append("The report is split by " + ", ".join(split) + ". Those rows were added together. Frequency and impression share were skipped.")
    cur = {cell(r, col["currency"]) for r in rows[h + 1:] if cell(r, col.get("currency"))} if "currency" in col else set()
    spend_head = next((norm(x) for x in rows[h] if base(x) == "amount spent"), "")
    m = re.search(r"\(([a-z]{3})\)$", spend_head)
    if m:
        cur.add(m.group(1).upper())
    cur.discard("--")
    if len(cur) > 1:
        raise ValueError("The report mixes currencies: " + ", ".join(sorted(cur)) + ". Export one currency at a time.")
    out["currency"] = next(iter(cur), None)
    dates = [" ".join(c for c in r if c) for r in rows[:h] if re.search(r"\b20\d\d\b", " ".join(r))][:1]
    if "from" in col and "to" in col:
        dates = sorted({cell(r, col["from"]) + " to " + cell(r, col["to"]) for r in rows[h + 1:] if cell(r, col["from"])})[:3]
    out["dates"] = dates
    groups, skipped = {}, 0
    for r in rows[h + 1:]:
        name = cell(r, label)
        if not any(r):
            continue
        if any(re.match(r"total(:|$)", c, re.I) for c in r[:3]) or name in ("", "--"):
            skipped += 1
            continue
        rt = cell(r, col.get("result_type"))
        g = groups.setdefault((name,) + tuple(cell(r, p) for p in parents) + (rt,), {"name": name, "within": " / ".join(x for x in (cell(r, p) for p in parents) if x), "result_type": rt or None, "rows": 0})
        g["rows"] += 1
        if cell(r, col.get("status")):
            g["status"] = cell(r, col["status"])
        for k in ("cost", "clicks", "impressions", "conversions", "value", "purchases", "results", "frequency", "lost_budget", "lost_rank"):
            if k in col:
                v = number(cell(r, col[k]))
                if v is not None:
                    g[k] = g.get(k, 0) + v
    items = list(groups.values())
    if not items:
        raise ValueError("The report has a header but no rows.")
    if skipped:
        out["notes"].append(f"Total or unnamed rows left out: {skipped}.")
    # What counts as a conversion. Purchases win when the report has any; mixed Meta result types are never added up.
    types = {i["result_type"] for i in items if i.get("results")}
    if kind == "google":
        key = "conversions" if "conversions" in col else None
    elif any(i.get("purchases") for i in items):
        key = "purchases"
    elif "results" in col and len(types) <= 1 and (types != {None} or "result_type" in col):
        key = "results"
    else:
        key = "results" if "results" in col else None
        if key and "result_type" not in col:
            out["notes"].append("The report does not say what a result is. Check that every row uses the same one before comparing them.")
        elif key:
            out["notes"].append("Results are of different types (" + ", ".join(sorted(str(t) for t in types)) + "). They were not added up.")
    mixed = kind == "meta" and key == "results" and len(types) > 1
    if key == "purchases":
        other = [i for i in items if not i.get("purchases") and i.get("results") and "purchase" not in str(i["result_type"]).lower()]
        for i in other:
            i["other_goal"] = True
        if other:
            out["other_goals"] = [{"name": i["name"], "result_type": i["result_type"], "results": r2(i["results"]), "spend": r2(i.get("cost", 0))} for i in other][:10]
            out["notes"].append("Rows with another goal than purchases are listed under other_goals and not judged by purchases.")
    cost = sum(i.get("cost", 0) for i in items)
    goal_cost = sum(i.get("cost", 0) for i in items if not i.get("other_goal"))
    conv = sum(i.get(key, 0) for i in items) if key and not mixed else None
    value = sum(i.get("value", 0) for i in items) if "value" in col else None
    if value == 0:
        value = None
    out["counted"] = key and (key if not mixed else "results, mixed types")
    out["totals"] = {"spend": r2(cost), "conversions": r2(conv), "cost_per_conversion": r2(goal_cost / conv) if conv else None, "platform_value": r2(value), "platform_roas": r2(value / cost) if value and cost else None}
    if key is None:
        out["notes"].append("There is no conversions or results column, so waste cannot be judged.")
    elif conv == 0:
        out["notes"].append("No conversions at all. Check tracking before you call any of this spend wasted.")
    limit, basis = None, None
    if max_cost:
        limit, basis = max_cost, "the most the user can pay"
    elif conv:
        limit, basis = goal_cost / conv * 2, "twice the average cost per conversion in this report"
    out["limit"] = {"amount": r2(limit), "basis": basis}
    zero, small, dear, low = [], [], [], []
    for i in items if key else []:
        if i.get("other_goal"):
            continue
        c, n = i.get("cost", 0), i.get(key, 0)
        row = {k: i[k] for k in ("name", "within", "status", "result_type") if i.get(k)}
        row.update(spend=r2(c), conversions=r2(n))
        if limit and n == 0 and c >= limit:
            zero.append(row)
        elif n == 0 and c > 0:
            small.append(row)
        elif limit and n > 0 and c / n > limit:
            row["cost_per_conversion"] = r2(c / n)
            row["few_conversions"] = n < 5
            dear.append(row)
        if be_roas and value and c and n > 0 and i.get("value", 0) / c < be_roas:
            low.append(dict(row, platform_roas=r2(i.get("value", 0) / c), few_conversions=n < 5))
    by = lambda x: -x["spend"]
    for n, l in (("no_conversions", zero), ("no_conversions_under_limit" if limit else "no_conversions_no_limit", small), ("over_limit", dear), ("under_break_even_roas", low)):
        out[n] = {"count": len(l), "spend": r2(sum(x["spend"] for x in l)), "rows": sorted(l, key=by)[:10]}
    if zero and cost:
        out["no_conversions"]["share_of_spend_pct"] = round(out["no_conversions"]["spend"] / cost * 100, 1)
    if not split:
        out["lost_to_budget"] = [{"name": i["name"], "lost_pct": r2(i["lost_budget"]), "conversions": r2(i.get("conversions"))} for i in sorted(items, key=lambda x: -x.get("lost_budget", 0)) if i.get("lost_budget", 0) >= 10][:5]
        out["high_frequency"] = [{"name": i["name"], "frequency": r2(i["frequency"]), "spend": r2(i.get("cost", 0))} for i in items if i.get("frequency", 0) >= 4][:5]
    return out


def shop_orders(path, rows, h):
    b = [base(x) for x in rows[h]]
    ix = {k: b.index(k) if k in b else None for k in ("name", "financial status", "currency", "subtotal", "total", "refunded amount", "cancelled at", "created at")}
    if ix["subtotal"] is None or ix["total"] is None:
        raise ValueError("The orders export has no Subtotal or Total column.")
    seen, notes = {}, []
    for r in rows[h + 1:]:
        n = cell(r, ix["name"])
        # Extra line items repeat the order number and leave the order fields blank.
        if n and n not in seen and cell(r, ix["total"]) != "":
            seen[n] = r
    cur = {cell(r, ix["currency"]) for r in seen.values()} - {""}
    if len(cur) > 1:
        raise ValueError("The orders use several currencies: " + ", ".join(sorted(cur)))
    paid, left, sub, ref = 0, 0, 0.0, 0.0
    for r in seen.values():
        st = cell(r, ix["financial status"]).lower()
        if cell(r, ix["cancelled at"]) or st not in ("paid", "partially_refunded", "refunded", "partially_paid"):
            left += 1
            continue
        paid += 1
        sub += number(cell(r, ix["subtotal"])) or 0
        ref += number(cell(r, ix["refunded amount"])) or 0
    if left:
        notes.append(f"Left out {left} orders that were cancelled, voided, pending or unpaid.")
    if not paid:
        raise ValueError("No paid orders in this export.")
    notes.append("Sales are order subtotals after discounts, less refunds. Refunds can include tax and shipping, so the result can be slightly low.")
    dates = sorted(cell(r, ix["created at"])[:10] for r in seen.values() if cell(r, ix["created at"]))
    return {"file": path, "type": "shopify_orders", "currency": next(iter(cur), None), "first_order": dates[0] if dates else None, "last_order": dates[-1] if dates else None, "totals": {"orders": paid, "sales": r2(sub - ref), "refunds": r2(ref), "refund_pct": round(ref / sub * 100, 1) if sub else None, "average_order": r2(sub / paid)}, "notes": notes}


def shop_sales(path, rows, h):
    b = [base(x) for x in rows[h]]
    pick = "net sales" if "net sales" in b else "total sales"
    ks = [k for k in ("orders", "gross sales", "discounts", "returns", "net sales", "total sales") if k in b]
    body = [r for r in rows[h + 1:] if any(r)]
    total = [r for r in body if re.match(r"total|summary", r[0], re.I)]
    use = [r for r in body if r not in total]
    if not use:
        raise ValueError("The sales report has no rows.")
    s = {k: sum(number(cell(r, b.index(k))) or 0 for r in use) for k in ks}
    notes = []
    if pick == "total sales":
        notes.append("Only total sales is present. It can include tax and shipping, so the result can look better than it is.")
    return {"file": path, "type": "shopify_sales", "currency": None, "totals": dict({k.replace(" ", "_"): r2(v) for k, v in s.items()}, sales=r2(s[pick])), "notes": notes}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+")
    p.add_argument("--max-cost", type=float, help="most the user can pay for one conversion")
    p.add_argument("--break-even-roas", type=float)
    a = p.parse_args(argv)
    for v in (a.max_cost, a.break_even_roas):
        if v is not None and v <= 0:
            p.error("Limits must be above zero.")
    reports, errors = [], []
    for f in a.files:
        try:
            rows = read_rows(f)
            h, kind = find_header(rows)
            if kind in ("google", "meta"):
                reports.append(ads(f, rows, h, kind, a.max_cost, a.break_even_roas))
            else:
                reports.append((shop_orders if kind == "shopify_orders" else shop_sales)(f, rows, h))
        except ValueError as e:
            errors.append({"file": f, "problem": str(e) if " " in str(e) else f"Could not read '{e}' as a number. Export the report with English number format."})
        except OSError as e:
            errors.append({"file": f, "problem": e.strerror})
    out = {"reports": reports, "errors": errors}
    ad = [r for r in reports if r["type"] in ("google", "meta")]
    shop = [r for r in reports if r["type"].startswith("shopify")]
    if ad and shop:
        cur = {r["currency"] for r in ad + shop if r["currency"]}
        kinds = [r["type"] for r in ad]
        if len(shop) > 1:
            out["store_check"] = {"skipped": "Send one store report, not several, so sales are not counted twice."}
        elif len(cur) > 1:
            out["store_check"] = {"skipped": "The reports use different currencies: " + ", ".join(sorted(cur))}
        elif len(set(kinds)) < len(kinds):
            out["store_check"] = {"skipped": "Two reports come from the same ad platform, so spend could be counted twice."}
        else:
            spend, sales = sum(r["totals"]["spend"] for r in ad), shop[0]["totals"]["sales"]
            vals = [r["totals"]["platform_value"] for r in ad]
            out["store_check"] = {"ad_spend": r2(spend), "store_sales": sales, "store_sales_per_ad_dollar": r2(sales / spend) if spend else None, "claimed_by_platforms": r2(sum(vals)) if all(v is not None for v in vals) else None, "confirm_with_user": ["all reports cover the same dates"] + (["the store report uses " + next(iter(cur), "the same currency")] if not shop[0]["currency"] else [])}
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if reports else 1


if __name__ == "__main__":
    sys.exit(main())
