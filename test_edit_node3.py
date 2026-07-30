#!/usr/bin/env python3
"""Re-test edit_node API after is_active fix."""
import json
import urllib.request
import urllib.error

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

# 1. 编辑节点 5：只保留 L1（应软删除 L2）
print("=== 测试 1: 编辑节点 5 只保留 L1（应软删除 L2）===")
status, tree = call("GET", "/api/admin/config/node-tree")
node5 = next(n for n in tree["nodes"] if n["node_id"] == 5)
print(f"  编辑前节点5 active 级别:")
for lv in node5["levels"]:
    print(f"    L{lv['level_order']} id={lv['id']} v{lv['version']} name='{lv['name']}'")

# 提交只保留 L1
l1 = node5["levels"][0]
body = {
    "levels": [
        {"level_id": l1["id"], "level_order": 1, "name": "Only Quality Lead", "approval_mode": "parallel", "required_count": 1, "approver_user_ids": [3]},
    ]
}
status, result = call("POST", "/api/admin/config/nodes/5/edit", body)
print(f"  HTTP {status}")
new_node5 = next(n for n in result["nodes"] if n["node_id"] == 5)
print(f"  编辑后节点5 active 级别:")
for lv in new_node5["levels"]:
    print(f"    L{lv['level_order']} id={lv['id']} v{lv['version']} name='{lv['name']}'")

# 2. 数据库验证：L2 应该是 is_active=0
print("\n=== 数据库验证 ===")
import subprocess
out = subprocess.run(
    ["docker", "exec", "damo-mysql", "mysql", "-udamo", "-pdamo123", "damo",
     "-e", "SELECT id, level_order, version, name, is_active FROM node_approval_levels WHERE node_id=5 ORDER BY level_order, version;"],
    capture_output=True, text=True
)
print(out.stdout)

# 3. 创建新订单，验证进入时跳过软删除的级别
print("=== 测试 3: 创建新订单，应跳过 L2（已软删除）===")
status, order = call("POST", "/api/orders", {"customer_name": "SkipSoftDeleted", "amount": 100})
print(f"  订单创建 HTTP {status}, id={order.get('id')}")
oid = order["id"]
# 该订单应该进入节点 1 (因为 status='pending', current_node_id=1)
status, lv_info = call("GET", f"/api/orders/{oid}/level")
print(f"  订单 {oid} 进入: {lv_info}")

# 4. 推进订单到节点 5，看是否跳过已软删除的 L2
print("\n=== 推进订单到节点 5，看是否走 L1→下一节点（跳过 L2）===")
# 需要先推进节点 1-4
node5_id_path = "1->2->3->4->5"
for step in range(15):
    status, lv_info = call("GET", f"/api/orders/{oid}/level")
    if lv_info and lv_info.get("node_id") == 5:
        print(f"  到达节点 5: {lv_info}")
        break
    # 推进
    status, _ = call("POST", f"/api/orders/{oid}/approve", {"action": "approve"})
    if status != 200:
        print(f"  推进失败 step {step}: HTTP {status}")
        break

# 5. 编辑节点 5：再加回 L2（应创建新 L2 v1）
print("\n=== 测试 4: 编辑节点 5 加回 L2 ===")
status, tree = call("GET", "/api/admin/config/node-tree")
node5 = next(n for n in tree["nodes"] if n["node_id"] == 5)
l1 = node5["levels"][0]
body = {
    "levels": [
        {"level_id": l1["id"], "level_order": 1, "name": "Quality Lead v2", "approval_mode": "parallel", "required_count": 1, "approver_user_ids": [3, 4]},
        {"level_id": 0, "level_order": 2, "name": "Final Check v2", "approval_mode": "sequential", "required_count": 1, "approver_user_ids": [4]},
    ]
}
status, result = call("POST", "/api/admin/config/nodes/5/edit", body)
print(f"  HTTP {status}")
new_node5 = next(n for n in result["nodes"] if n["node_id"] == 5)
print(f"  编辑后节点5 active 级别:")
for lv in new_node5["levels"]:
    a = [x["user_name"] for x in lv["approvers"]]
    print(f"    L{lv['level_order']} v{lv['version']} {lv['approval_mode']} approvers={a}")
