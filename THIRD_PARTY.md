# Software from others

BuildRight itself is in this repository. It is built with the open-source software below, each under its own licence.

## In the web app
| Software | Licence |
|---|---|
| React, React DOM | MIT |
| three.js, @react-three/fiber | MIT |
| zustand | MIT |
| PDF.js (`pdfjs-dist`), reads uploaded PDF pages | Apache-2.0 |
| Tesseract.js and Tesseract, with its English language data, reads printed letters | Apache-2.0 |

## In the server, and inside BuildRight.exe
| Software | Licence |
|---|---|
| Python | PSF-2.0 |
| FastAPI, Pydantic, SQLAlchemy, PyJWT, PyYAML, anyio, h11, email-validator (Unlicense) | MIT, except where noted |
| Starlette, Uvicorn, Click, idna, python-dotenv | BSD-3-Clause |
| NumPy | BSD-3-Clause, with parts under 0BSD, MIT, Zlib and CC0-1.0 |
| ezdxf, fontTools, pyparsing | MIT |
| Pillow | MIT-CMU |
| ReportLab | BSD |
| bcrypt, opentelemetry-api | Apache-2.0 |
| dnspython | ISC |
| typing_extensions | PSF-2.0 |

PostgreSQL servers also use psycopg2 (LGPL with exceptions) and Alembic (MIT). `BuildRight.exe` is made with Go (BSD-3-Clause), golang.org/x/sys (BSD-3-Clause)
and github.com/ulikunitz/xz (BSD-3-Clause). The licence texts of the Python packages are inside the program folder, in `site/*.dist-info`.
