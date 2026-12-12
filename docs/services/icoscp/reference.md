# ICOS Carbon Portal reference

## CLI

::: mkdocs-typer2
    :module: xharvest.cli.app
    :name: xharvest
    :command: icoscp
    :termynal: true
    :width: 80
    :prompt: ❯

Run `xharvest icoscp <product> <command> --help` for a command's options; they mirror the Python API below.

## Python API

::: xharvest.icoscp.Archive
    options:
      heading_level: 3

### FLUXNET release

::: xharvest.icoscp.fluxnet.archives
    options:
      heading_level: 4

::: xharvest.icoscp.fluxnet.fetch
    options:
      heading_level: 4

::: xharvest.icoscp.fluxnet.PRODUCT
    options:
      heading_level: 4

### ETC L2 archives

::: xharvest.icoscp.etc_l2.archives
    options:
      heading_level: 4

::: xharvest.icoscp.etc_l2.fetch
    options:
      heading_level: 4

::: xharvest.icoscp.etc_l2.PRODUCT
    options:
      heading_level: 4
