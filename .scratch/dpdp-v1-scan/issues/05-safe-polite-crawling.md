# 05: Safe, polite crawling

Spec: `../spec.md`

**What to build:** The crawler treats other people's sites with care, and sites it can't read produce an honest report instead of false findings.

**Blocked by:** 03 First real scan: C1 through the API

**Status:** ready-for-agent

- [ ] robots.txt is obeyed, and affected checks are not assessed with reason `robots`
- [ ] At most 10 pages are visited, at least 1 second apart by default; tests can shorten the delay
- [ ] The crawler identifies itself as `AnupalanBot/0.1`
- [ ] Addresses resolving to private, loopback or link-local networks are refused, including after redirects
- [ ] An unreachable site completes with every check not assessed (`unreachable`) and no findings
- [ ] Cookies and network requests are recorded as evidence but produce no findings
