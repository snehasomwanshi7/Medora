# Web Application Firewall (WAF) & Enterprise DDoS Protection Guide

Production architectural documentation for deploying Cloudflare WAF or Google Cloud Armor to protect the **Doctor Appointment & Discovery Platform** against Layer 3/4 volumetric DDoS attacks, Layer 7 application flooding, SQL Injection (SQLi), and Cross-Site Scripting (XSS).

---

## 1. Google Cloud Armor WAF Configuration (GCP / Kubernetes / Cloud Run)

### Key Rules Strategy
Google Cloud Armor runs at the edge of Google Cloud HTTP(S) Load Balancers to filter bad traffic before it reaches your backend services.

#### Terraform Configuration Snippet (`cloud_armor_waf.tf`):
```hcl
resource "google_compute_security_policy" "doctor_platform_waf" {
  name        = "doctor-platform-sec-policy"
  description = "Enterprise WAF Policy for DDoS, SQLi, and XSS Protection"

  # Rule 1: Block SQL Injection (OWASP Core Rule Set - sqli-v33-stable)
  rule {
    action   = "deny(403)"
    priority = 1000
    match {
      expr {
        expression = "evaluatePreconfiguredExpr('sqli-v33-stable')"
      }
    }
    description = "Block SQL Injection Attack Vectors"
  }

  # Rule 2: Block Cross-Site Scripting (OWASP Core Rule Set - xss-v33-stable)
  rule {
    action   = "deny(403)"
    priority = 1001
    match {
      expr {
        expression = "evaluatePreconfiguredExpr('xss-v33-stable')"
      }
    }
    description = "Block XSS Attack Vectors"
  }

  # Rule 3: Application-level Rate Limiting for Login & Auth Routes
  rule {
    action   = "rate_based_ban"
    priority = 2000
    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"

      # Max 10 requests per 1 minute window per IP for auth paths
      rate_limit_threshold {
        count        = 10
        interval_sec = 60
      }
      ban_threshold {
        count        = 30
        interval_sec = 60
      }
      ban_duration_sec = 600 # 10-minute IP Ban
    }
    description = "Rate Limit Sensitive Auth Endpoints"
  }

  # Default Rule: Allow legitimate traffic
  rule {
    action   = "allow"
    priority = 2147483647
    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
    description = "Default Allow Rule"
  }
}
```

---

## 2. Cloudflare WAF Rule Configuration

If using Cloudflare DNS/Proxy, configure the following Cloudflare Rules in the Cloudflare Security Dashboard:

### A. Volumetric & Rate Limiting Rules
- **Rule Name**: `Auth Rate Limiting`
- **Expression**: `(http.request.uri.path eq "/api/auth/login")`
- **Rate Limit**: Max 5 requests per 1 minute per IP address.
- **Action**: Block for 10 minutes (`429 Too Many Requests`).

### B. Managed OWASP Threat Protection
- **Enable**: Cloudflare Managed Ruleset (OWASP Core Rules).
- **Paranoia Level**: Level 2 (High Strictness).
- **Action**: Block HTTP requests matching SQLi, XSS, RCE, or Protocol Violations.

### C. Bot Management & Threat Score
- **Rule Name**: `Block Automated Attack Bots`
- **Expression**: `(cf.threat_score gt 40) or (cf.client.bot)`
- **Action**: Managed Challenge / CAPTCHA before allowing request access.

---

## 3. Summary of Multilayered Defense Stack

| Defense Layer | Threat Category | Implemented Mechanism |
| :--- | :--- | :--- |
| **Edge / WAF (Cloudflare/GCP)** | Volumetric L3/L4 DDoS & Bot Floods | Edge SYN flood filtering & IP Ban Rules |
| **FastAPI Middleware** | Application L7 Floods & Credential Stuffing | `RateLimiterMiddleware` (5 req/min on `/api/auth/login`) |
| **FastAPI Middleware** | Resource Exhaustion (OOM attacks) | `MaxBodySizeMiddleware` (2MB JSON, 5MB Upload cap) |
| **PostgreSQL & ORM** | SQL Injection (SQLi) | Strict query parameterization (`$1`, `$2`) |
| **FastAPI Security Headers** | Cross-Site Scripting (XSS) & Clickjacking | CSP, `X-XSS-Protection`, `nosniff`, `SameSite=Strict` |
| **React Frontend** | Client DOM XSS | Input Sanitization (`sanitizeText`) & No `dangerouslySetInnerHTML` |
