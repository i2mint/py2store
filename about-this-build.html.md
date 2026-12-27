# About this build

This documentation was built on **2026-12-27 08:51 UTC** from commit 4b8d3a8 on branch master, for **py2store 0.1.31** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.31) is behind the latest release on PyPI (0.1.32): `pip install py2store` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 4b8d3a8f8fee13aefcb46a2c6e8217944f12ef88 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/py2store       |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/py2store                                                               |
| Run          | 52083829231                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 4b8d3a8f8fee13aefcb46a2c6e8217944f12ef88 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #87356b                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.1.32, newer than the documented version (0.1.31).

## Reproduce

```bash
git clone https://github.com/i2mint/py2store && cd py2store
git checkout 4b8d3a8f8fee13aefcb46a2c6e8217944f12ef88
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
