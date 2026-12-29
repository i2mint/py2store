# About this build

This documentation was built on **2026-12-29 19:19 UTC** from commit 352fb5a on branch master, for **py2store 0.1.32** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.32) is behind the latest release on PyPI (0.1.33): `pip install py2store` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 352fb5adc289d38fb791abff1eb7f96647434d0c |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/py2store       |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/py2store                                                               |
| Run          | 52594827491                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 352fb5adc289d38fb791abff1eb7f96647434d0c (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.36  |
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

Latest release: 0.1.33, newer than the documented version (0.1.32).

## Reproduce

```bash
git clone https://github.com/i2mint/py2store && cd py2store
git checkout 352fb5adc289d38fb791abff1eb7f96647434d0c
pip install "epythet==0.2.36"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
