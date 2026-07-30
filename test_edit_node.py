#!/usr/bin/env python3
"""Test the edit_node API."""
import json
import urllib.request
import urllib.error

# 1. login
req = urllib.request.Request(
    "http://localhost:8001/api/auth/login",
    data=json.dumps({"wecom_userid": "admin", "password": "admin123"}).encode(),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req) as r:
    token = json.loads(r.read())["token"]

print(f"Token: {token[:30]}...")

# 2. test edit node 5
body = {
    "levels": [
        {"level_id": 5, "level_order": 1, "name": "Quality Lead", "approval_mode": "parallel", "required_count": 1, "approver_user_ids": [3, 4]},
        {"level_id": 0, "level_order": 2, "name": "Final Check", "approval_mode": "sequential", "required_count": 1, "approver_user_ids": [4]},
    ]
}

req = urllib.request.Request(
    "http://localhost:8001/api/admin/config/nodes/5/edit",
    data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
)
try:
    with urllib.request.urlopen(req) as r:
        result = json.loads(r.read())
        for n in result["nodes"]:
            if n["node_id"] == 5:
                print(f"Node 5: {len(n['levels'])} active levels")
                for lv in n["levels"]:
                    approvers = [a["user_name"] for a in lv["approvers"]]
                    print(f"  L{lv['level_order']} v{lv['version']} {lv['approval_mode']}/req={lv['required_count']} approvers={approvers}")
except urllib.error.HTTPError as e:
    print(f"HTTP {e.code}: {e.read().decode()}")
