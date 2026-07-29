#!/bin/bash
set -e

TOKEN=$(curl -s http://localhost:8001/api/auth/login -X POST -H "Content-Type: application/json" -d '{"wecom_userid":"admin","password":"admin123"}' | python -c "import sys,json; print(json.load(sys.stdin)['token'])")

echo "### Reject prev_level test ###"
R2_ID=$(curl -s -X POST http://localhost:8001/api/orders -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"customer_name":"PrevLevelTest","amount":200}' | python -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "  R2 ID: $R2_ID"

# Advance 2 times: node 1 -> node 2 L1 -> node 2 L2
curl -s -X POST "http://localhost:8001/api/orders/$R2_ID/approve" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"action":"approve"}' > /dev/null
curl -s -X POST "http://localhost:8001/api/orders/$R2_ID/approve" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"action":"approve"}' > /dev/null

echo "  Position (should be node 2 L2):"
curl -s "http://localhost:8001/api/orders/$R2_ID/level" -H "Authorization: Bearer $TOKEN" | python -c "
import sys, json
d = json.load(sys.stdin)
print('    node=' + str(d['node_id']) + ' level=' + str(d['level_id']) + ' order=' + str(d['level_order']))
"

echo ""
echo "  Reject target=prev_level (should go back to node 2 L1):"
curl -s -X POST "http://localhost:8001/api/orders/$R2_ID/approve" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"action":"reject","reject_target":"prev_level"}' -w "[HTTP %{http_code}]\n" | tail -1
curl -s "http://localhost:8001/api/orders/$R2_ID/level" -H "Authorization: Bearer $TOKEN" | python -c "
import sys, json
d = json.load(sys.stdin)
print('    node=' + str(d['node_id']) + ' level=' + str(d['level_id']) + ' order=' + str(d['level_order']) + ' status=' + d['level_status'])
"
