# Security Policy

## Supported versions

Latest published release: **v0.4.1 alpha** (pre-1.0.0). The default branch contains post-release security fixes documented in [Security review](docs/security-review.md); these are not included in the immutable v0.4.1 tag. Use only reviewed, fully pinned commits. TIG is not a security boundary or production-ready certification.

## Reporting a vulnerability

Please do not publish exploitable vulnerability details in a public issue.

If GitHub private vulnerability reporting is enabled for this repository, use the repository's **Security** tab to submit a private report. If it is not enabled, contact the maintainer through the GitHub profile and ask for a private channel before sharing technical details.

Include, where possible:

- the affected commit, version, or workflow;
- the impact and conditions required to reproduce the issue;
- a minimal proof of concept that does not expose real secrets or user data;
- any suggested mitigation.

Please allow reasonable time for investigation and a fix before making details public.

## Scope

Security reports are especially relevant to:

- unsafe handling of untrusted unified diff input;
- path or file handling vulnerabilities;
- unintended execution of scanned code or project dependencies;
- unexpected network transmission of scanned source code;
- vulnerabilities in the package or its GitHub Actions workflow.

Test Integrity Guard is designed to analyze diffs locally. It should not execute changed project code, install dependencies from the scanned project, or upload scanned source code.
