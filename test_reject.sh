#!/bin/bash
set -e

TOKEN=$(curl -s http://localhost:8001/api/auth/login -X POST -H "Content-Type: application/json" -d '{"wecom_userid":"admin","password":"admin123"}' | python -c "import sys,json; print(json.load(sys.stdin)['token'])")

echo "### Reject tests ###"
R1_ID=$(curl -s -X POST http://localhost:8001/api/orders -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"customer_name":"RejectTest","amount":100}' | python -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "  R1 ID: $R1_ID"

# Advance 2 times to node 2 L1 -> L2
curl -s -X POST "http://localhost:8001/api/orders/$R1_ID/approve" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"action":"approve"}' > /dev/null
curl -s -X POST "http://localhost:8001/api/orders/$R1_ID/approve" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"action":"approve"}' > /dev/null

echo "  Position (should be node 2 L2):"
curl -s "http://localhost:8001/api/orders/$R1_ID/level" -H "Authorization: Bearer $TOKEN" | python -c "
import sys, json
d = json.load(sys.stdin)
print('    node=' + str(d['node_id']) + ' level=' + str(d['level_id']) + ' order=' + str(d['level_order']))
"

echo ""
echo "  Reject target=current_node_start (should go to node 2 L1):"
curl -s -X POST "http://localhost:8001/api/orders/$R1_ID/approve" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"action":"reject","reject_target":"current_node_start","comment":"reject"}' -w "[HTTP %{http_code}]\n" | tail -1
curl -s "http://localhost:8001/api/orders/$R1_ID/level" -H "Authorization: Bearer $TOKEN" | python -c "
import sys, json
d = json.load(sys.stdin)
print('    node=' + str(d['node_id']) + ' level=' + str(d['level_id']) + ' order=' + str(d['level_order']) + ' status=' + d['level_status'])
"

echo ""
echo "  Reject target=prev_node (L1 should go back to node 1):"
curl -s -X POST "http://localhost:8001/api/orders/$R1_ID/approve" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"action":"reject","reject_target":"prev_node"}' -w "[HTTP %{http_code}]\n" | tail -1
curl -s "http://localhost:8001/api/orders/$R1_ID/level" -H "Authorization: Bearer $TOKEN" | python -c "
import sys, json
d = json.load(sys.stdin)
print('    node=' + str(d['node_id']) + ' level=' + str(d['level_id']))
"

echo ""
echo "  Order history (rejects):"
docker exec damo-mysql mysql -udamo -pdamo123 damo -e "SELECT id, from_node, to_node, action, comment FROM order_history WHERE order_id = $R1_ID AND action = 'reject';" 2>&1 | grep -v "Warning"
