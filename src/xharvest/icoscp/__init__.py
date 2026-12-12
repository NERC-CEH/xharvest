"""List and download archives from the ICOS Carbon Portal.

A service package (ADR 4): it fetches, and standardises nothing. Each product is a
module, with an `archives` function that lists the current archive of each
station and a `fetch` that downloads them:

- `fluxnet`: the FLUXNET release, standardised by `xharvest.fluxnet`;
- `etc_l2`: ICOS ecosystem stations' ETC L2 archives, standardised by
  `xharvest.icos_etc`.

Neither needs credentials. Both need the `icoscp` extra:
`pip install "xharvest[icoscp] @ git+https://github.com/NERC-CEH/xharvest"`.
"""

from . import etc_l2, fluxnet
from ._archives import Archive

__all__ = ["Archive", "etc_l2", "fluxnet"]
