#!/usr/bin/env python3
"""Test edge cases of the edit_node API."""
import json
import urllib.request
import urllib.error

# login
req = urllib.request.Request(
    "http://localhost:8001/api/auth/login",
    data=json.dumps({"wecom_userid": "admin", "password": "admin123"}).encode(),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req) as r:
    token = json.loads(r.read())["token"]

def call(method, path, body=None):
    url = f"http://localhost:8001{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, method=method,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())

# Test 1: 编辑节点 5，删除 L2（应软删除）
print("=== 测试 1: 删除节点 5 的 L2（应软删除）===")
# 节点 5 当前 L1 v2 (id 是新生成的) + L2 v1
# 查当前 id
status, tree = call("GET", "/api/admin/config/node-tree")
node5 = next(n for n in tree["nodes"] if n["node_id"] == 5)
print(f"  编辑前节点5 级别:")
for lv in node5["levels"]:
    print(f"    L{lv['level_order']} id={lv['id']} v{lv['version']}")

# 提交只保留 L1 (id 是 node5['levels'][0]['id'])
body = {
    "levels": [
        {
            "level_id": node5["levels"][0]["id"],
            "level_order": 1,
            "name": "Only Level",
            "approval_mode": "parallel",
            "required_count": 1,
            "approver_user_ids": [3],
        }
    ]
}
status, result = call("POST", "/api/admin/config/nodes/5/edit", body)
print(f"  HTTP {status}")
if status == 200:
    new_node5 = next(n for n in result["nodes"] if n["node_id"] == 5)
    print(f"  编辑后节点5: {len(new_node5['levels'])} 个级别")
    for lv in new_node5["levels"]:
        print(f"    L{lv['level_order']} id={lv['id']} v{lv['version']} name='{lv['name']}'")

# Test 2: 提交空的 levels（应被拒绝）
print("\n=== 测试 2: 提交空的 levels（应被拒绝）===")
status, result = call("POST", "/api/admin/config/nodes/5/edit", {"levels": []})
print(f"  HTTP {status}: {result}")

# Test 3: 用户不存在（应被拒绝）
print("\n=== 测试 3: 用户 ID 999 不存在（应被拒绝）===")
body = {
    "levels": [
        {"level_id": 0, "level_order": 1, "name": "x", "approval_mode": "parallel", "required_count": 1, "approver_user_ids": [999]},
    ]
}
status, result = call("POST", "/api/admin/config/nodes/5/edit", body)
print(f"  HTTP {status}: {result}")

# Test 4: required_count 超过审批人数（应被拒绝）
print("\n=== 测试 4: required_count 超出审批人数（应被拒绝）===")
body = {
    "levels": [
        {"level_id": 0, "level_order": 1, "name": "x", "approval_mode": "parallel", "required_count": 5, "approver_user_ids": [3, 4]},
    ]
}
status, result = call("POST", "/api/admin/config/nodes/5/edit", body)
print(f"  HTTP {status}: {result}")
