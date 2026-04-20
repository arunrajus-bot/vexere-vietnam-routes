"""
Probe all Vexere city/district IDs in a wide range.
Discovers every location (province + district/city) in Vexere's inventory.
"""
import sys, requests, urllib3, json, re, time, csv
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0",
    "Accept-Language": "vi-VN,vi;q=0.9",
    "Referer": "https://vexere.com/",
})
SESSION.verify = False

def fetch(url, timeout=15):
    try:
        r = SESSION.get(url, timeout=timeout, verify=False)
        if r.status_code == 200 and len(r.text) > 2000:
            return r.text
    except Exception:
        pass
    return None

def parse_title(html):
    """Extract origin, destination and operator count from page title."""
    m = re.search(r'<title>([^<]+)</title>', html)
    if not m:
        return None, None, None, None
    title = m.group(1).strip()
    # Pattern: "Đặt vé xe từ ORIGIN đi DESTINATION N hãng xe | Vexere.com"
    m2 = re.search(r'từ (.+?) đi (.+?) (\d+) hãng xe', title)
    if m2:
        return title, m2.group(1).strip(), m2.group(2).strip(), int(m2.group(3))
    return title, None, None, None

def probe_range(start, end, origin_id=129, origin_name="Sài Gòn", delay=0.5):
    """Probe a range of destination IDs from a fixed origin."""
    results = {}
    total = end - start
    found = 0

    for loc_id in range(start, end + 1):
        url = f"https://vexere.com/vi-VN/ve-xe-khach-tu-x-di-x-{origin_id}t{loc_id}.html"
        html = fetch(url)
        if html:
            title, origin, dest, n_ops = parse_title(html)
            if title and dest:
                results[loc_id] = {
                    "id": loc_id,
                    "title": title,
                    "origin_shown": origin,
                    "destination": dest,
                    "operators": n_ops,
                }
                found += 1
                if n_ops and n_ops > 0:
                    print(f"  [ID {loc_id:5d}] {origin_name} → {dest} ({n_ops} ops)")
                elif found % 20 == 0:
                    print(f"  [ID {loc_id:5d}] {dest} (0 ops) [progress {loc_id-start}/{total}]")
        time.sleep(delay)

    return results

def main():
    print("=" * 70)
    print("VEXERE COMPREHENSIVE CITY/DISTRICT PROBE")
    print("=" * 70)

    all_locations = {}

    # Phase 1: Probe province range (already mostly known but verify)
    print("\n[PHASE 1] Probing province IDs 100-740...")
    phase1 = probe_range(100, 740, delay=0.45)
    all_locations.update(phase1)
    print(f"  Found {len(phase1)} valid locations in range 100-740")

    # Phase 2: Probe district/city range — based on known district IDs
    # Known: 2131, 2961, 21431, 23591, 23991, 24241, 24701, 25851
    # These suggest a 2000-30000 range for districts
    # Probe a sample to find the actual range used
    print("\n[PHASE 2] Probing district IDs 2000-3000 (sample)...")
    phase2_sample = probe_range(2000, 3000, delay=0.4)
    all_locations.update(phase2_sample)
    print(f"  Found {len(phase2_sample)} valid locations in range 2000-3000")

    # Phase 3: Probe higher district range based on known IDs
    print("\n[PHASE 3] Probing district IDs 20000-26000...")
    phase3 = probe_range(20000, 26000, delay=0.35)
    all_locations.update(phase3)
    print(f"  Found {len(phase3)} valid locations in range 20000-26000")

    # Compile results
    print("\n" + "=" * 70)
    print("ALL DISCOVERED LOCATIONS WITH ACTIVE ROUTES")
    print("=" * 70)

    active = {k: v for k, v in all_locations.items() if v.get("operators", 0) > 0}
    inactive = {k: v for k, v in all_locations.items() if v.get("operators", 0) == 0}

    print(f"\nTotal found: {len(all_locations)}")
    print(f"  With active bus operators: {len(active)}")
    print(f"  Listed but no current operators: {len(inactive)}")

    print("\n--- ACTIVE LOCATIONS ---")
    for lid, data in sorted(active.items(), key=lambda x: x[1]["destination"]):
        print(f"  ID {lid:6d}: {data['destination']:40s} ({data['operators']} operators)")

    # Save to CSV
    rows = list(all_locations.values())
    rows.sort(key=lambda x: x["destination"] if x["destination"] else "")

    with open("vexere_all_locations.csv", "w", encoding="utf-8-sig", newline='') as f:
        writer = csv.DictWriter(f, fieldnames=["id", "destination", "operators", "origin_shown", "title"])
        writer.writeheader()
        writer.writerows(rows)

    with open("vexere_all_locations.json", "w", encoding="utf-8") as f:
        json.dump({
            "total": len(all_locations),
            "active": len(active),
            "inactive": len(inactive),
            "locations": {str(k): v for k, v in sorted(all_locations.items())}
        }, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(rows)} locations to vexere_all_locations.csv")
    print("[DONE]")

if __name__ == "__main__":
    main()
