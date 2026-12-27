# ADR 0003: Stay in Python, with the command line and files as the interface for R users

- Status: accepted
- Date: 2026-12-27
- Deciders: Sean Davis

## Context

scip-r analyzes R code, but it is written in Python and offers a command
line and a Python API. Most people who would want to ask questions about R
packages work in R, so this can look like the wrong language. The question
was whether to move the core into a shared library and expose it in both R
and Python.

What bears on it:

- **The static pass needs no R.** It reads packages without installing or
  running them, which is what makes a sweep of a whole repository possible
  ([ADR 0001](0001-r-based-resolution.md) keeps R in an optional second
  pass).
- **Its results are files**: SCIP indexes, Parquet, DuckDB and JSON. R reads
  the last three with `arrow`, `duckdb` and `jsonlite`, with no Python in
  the session.
- **The users so far are pipelines.** The main one,
  [bioc-package-builder](https://github.com/seandavi/bioc-package-builder),
  is in Python and also uses the Python API.
- **Speed is not a problem.** The 2,384 software packages of Bioconductor
  3.23 took 207 seconds with 8 workers
  ([RESULTS.md](../../benchmarks/RESULTS.md)).
- **Installation is.** It needs git and a C compiler, because the R grammar
  is not on PyPI ([#36](https://github.com/seandavi/scip-r/issues/36)).

No R user has asked for an R interface yet.

## Decision

1. scip-r stays a Python program. **The command line and the files it
   writes are the interface** for every other language, R included. The
   columns in [parquet-schema.md](../parquet-schema.md) are what R users
   build on.
2. Make it easy to use from R as it is: fix the installation first (#36),
   then document how to run it and read its output from R.
3. If R users ask for more, the next step is a **thin R package** that runs
   the command and returns data frames, with a few functions such as
   `scip_index()`, `scip_diff()` and `scip_label()`. It mirrors the
   commands. Analysis stays in dplyr or SQL, and no logic is written twice.

## Alternatives considered

- **A shared library (Rust or C++) with R and Python bindings.** Rejected.
  It means rewriting the parser, then keeping two sets of bindings, two
  release processes and compiled builds for every platform, and designing an
  API for each language, because a good one in R looks different from a good
  one in Python. The usual reason for that cost is speed, which is not
  needed.
- **A rewrite in R**, on the `treesitter` and `treesitter.r` packages.
  Rejected. It would be a second parser to keep in step with the first, or
  would replace it and make every pipeline need R.
- **A thin R package now.** Put off, not rejected. It is cheap to add later,
  nobody has asked, and it would have the same installation problem until
  #36 is solved.

## Consequences

- There is one parser, one release process and one place to fix a bug.
- The output files are a public interface: a change to a column or to how
  symbols are spelled affects users in every language, and belongs in the
  changelog.
- R users have to install a Python tool. `uv` makes that a single command
  once #36 is done, but it remains an unfamiliar step for some.
- Nothing can call the parser from inside an R session or an editor without
  starting a process.

Look at this again if scip-r has to run inside a live R session or an
editor, if speed becomes a limit, or if R users become the main audience and
a thin package turns out not to be enough.
