# Third-Party Licenses

NousViz's own code is MIT (see [LICENSE](LICENSE)). The packages below are installed from their official sources when NousViz is set up, and are not part of this repository. [NOTICE](NOTICE) lists them one by one.

## Frontend (apps/web/)

| License | Package Count |
|---------|--------------|
| MIT (including MIT-0) | ~370 |
| ISC | ~26 |
| Apache-2.0 | ~20 |
| BSD-2-Clause, BSD-3-Clause | ~7 |
| OFL-1.1 (fonts) | 4 |
| CC-BY-4.0, CC0-1.0, BlueOak-1.0.0 | 1 each, used only to build |

Key dependencies: React (MIT), Vite (MIT), Tailwind CSS (MIT), Lucide React (ISC), Recharts (MIT).

Fonts: Geist Mono, Instrument Sans, Inter and Manrope, under the SIL Open Font License 1.1 (OFL-1.1). Your own server sends them to its users.

## Backend (apps/api/)

| License | Package |
|---------|---------|
| MIT | FastAPI, Gunicorn, Pydantic, PyYAML, croniter, PyMySQL |
| BSD | Uvicorn, HTTPX, python-dotenv, Jinja2, Markdown |
| Apache-2.0 | bcrypt, cryptography (or BSD), python-multipart |
| LGPL-3.0-or-later (with exceptions) | psycopg2 (installed as psycopg2-binary) |
| PSF | Python standard library |

The `psycopg2-binary` wheel also bundles libpq (PostgreSQL License), OpenSSL (Apache-2.0), MIT Kerberos (MIT) and OpenLDAP (OpenLDAP Public License); see `psycopg2_binary.libs/` in the installed package.

The ClickHouse utility plugin downloads the ClickHouse server (Apache-2.0) when an operator installs it.

## ML Runtime utility (installed on demand)

Installed only when an operator installs the ML Runtime utility (`plugins/utilities/ml-runtime/`); not part of a default install.

| License | Package |
|---------|---------|
| MIT | LightGBM |
| BSD-3-Clause | scikit-learn, numpy, scipy, joblib, threadpoolctl |

## Full Dependency Lists

- **Frontend:** Run `npx license-checker --summary` in `apps/web/`
- **Backend:** Run `pip-licenses` with the virtualenv active

All third-party software is used under its original license terms. No modifications to third-party source code are included in this repository.
