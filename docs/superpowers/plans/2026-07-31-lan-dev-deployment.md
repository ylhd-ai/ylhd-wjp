# LAN Development Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the existing development Compose stack on Windows so authenticated users on the same LAN can open the system.

**Architecture:** Keep the existing Vite development server as the LAN entry point on TCP 3000. Vite proxies `/api` to FastAPI inside the Compose network; MySQL and Redis continue using their existing named volumes.

**Tech Stack:** Windows, Docker Desktop, Docker Compose, Vue 3/Vite, FastAPI, MySQL 8, Redis 7

## Global Constraints

- Do not modify application code or `docker-compose.yml`.
- Use the existing JWT login flow.
- Use only the Windows private-network profile for LAN access.
- Treat this as a short-term development deployment, not a hardened production service.

---

### Task 1: Environment Preflight

**Files:**
- Read: `docker-compose.yml`
- Modify: none

**Interfaces:**
- Consumes: Docker Desktop and the existing Compose configuration.
- Produces: confirmed Docker availability and port availability.

- [ ] **Step 1: Confirm Docker Desktop is available**

Run:

```powershell
docker version
docker compose version
```

Expected: both commands return version information and the Docker server is reachable.

- [ ] **Step 2: Check required host ports**

Run:

```powershell
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
  Where-Object LocalPort -in 3000,3306,6379,8001,8080 |
  Select-Object LocalAddress,LocalPort,OwningProcess
```

Expected: ports are unused or already owned by this project's containers.

### Task 2: Start Existing Compose Stack

**Files:**
- Read: `docker-compose.yml`
- Modify: none

**Interfaces:**
- Consumes: successful Task 1 preflight.
- Produces: running `damo-*` containers.

- [ ] **Step 1: Build and start services**

Run:

```powershell
docker compose up -d --build
```

Expected: MySQL becomes healthy and frontend, backend, Redis, and Adminer start.

- [ ] **Step 2: Inspect container state**

Run:

```powershell
docker compose ps
```

Expected: all five services are running; MySQL reports healthy.

### Task 3: Verify Local and LAN Access

**Files:**
- Modify: none

**Interfaces:**
- Consumes: running Compose services.
- Produces: verified local endpoints and the LAN URL for users.

- [ ] **Step 1: Verify backend health through the frontend proxy**

Run:

```powershell
Invoke-RestMethod http://127.0.0.1:3000/api/health
```

Expected: JSON containing `"status": "ok"`.

- [ ] **Step 2: Verify the login page**

Run:

```powershell
$response = Invoke-WebRequest http://127.0.0.1:3000/login -UseBasicParsing
$response.StatusCode
```

Expected: `200`.

- [ ] **Step 3: Determine the LAN URL**

Run:

```powershell
Get-NetIPConfiguration |
  Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" } |
  Select-Object InterfaceAlias,@{Name="IPv4";Expression={$_.IPv4Address.IPAddress}}
```

Expected: the active LAN IPv4 address; users access `http://<IPv4>:3000`.

### Task 4: Check Windows Firewall Scope

**Files:**
- Modify: none unless Windows requires an inbound rule.

**Interfaces:**
- Consumes: active LAN interface and TCP port 3000.
- Produces: TCP 3000 reachable on private networks without enabling public-network access.

- [ ] **Step 1: Inspect the active network profile**

Run:

```powershell
Get-NetConnectionProfile |
  Select-Object InterfaceAlias,NetworkCategory,IPv4Connectivity
```

Expected: the LAN interface uses the `Private` category.

- [ ] **Step 2: Inspect existing TCP 3000 firewall rules**

Run:

```powershell
Get-NetFirewallRule -Enabled True -Direction Inbound |
  Get-NetFirewallPortFilter |
  Where-Object LocalPort -eq 3000
```

Expected: an existing private-profile rule, or no matching rule. If no rule exists and another LAN device cannot connect, request administrator approval before creating one limited to TCP 3000 and the Private profile.

- [ ] **Step 3: Perform the client check**

From another device on the same LAN, open:

```text
http://<server-ip>:3000
```

Expected: the login page loads and a valid account can sign in.
