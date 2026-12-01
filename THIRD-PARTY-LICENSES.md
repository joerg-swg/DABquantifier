# Third-Party Licenses — DABquantifier

DABquantifier is distributed under the **GNU General Public License, version 3
or (at your option) any later version** (`GPL-3.0-or-later`). See `LICENSE` for
the full text.

This document lists the third-party components that are redistributed as part
of the DABquantifier binary distribution (the PyInstaller bundle) or that are
required at runtime, together with their licenses and the reason each is
compatible with GPL-3.0-or-later.

> **Note on the choice of licence.** DABquantifier links against
> `aicspylibczi`, which bundles ZEISS `libCZI` and is licensed
> `GPL-3.0-or-later`. The GPL is therefore not a free choice on our part: any
> distributed work that incorporates `aicspylibczi` must itself be distributed
> under the GPL. See §2b for the relationship between `aicspylibczi` and the
> LGPL-licensed `libCZI` it contains.

The complete, unmodified licence texts of all bundled components are included
in the `licenses/` directory of the binary distribution. Where a component ships
its own licence files (notably `openslide-bin`), those files are reproduced
verbatim and take precedence over the summary given here. Where a component
ships no licence text of its own, the upstream text is supplied from the
project's `licenses-manual/` directory — see §1b.

---

## 1. Direct Python dependencies

| Component | Licence (SPDX) | Compatible with GPL-3.0-or-later | Notes |
|---|---|---|---|
| [aicspylibczi](https://github.com/bioio-devs/aicspylibczi) | `GPL-3.0-or-later` | Yes — same licence | Statically links ZEISS `libCZI`; this is the component that requires DABquantifier to be GPL. See §2b. |
| [openslide-python](https://github.com/openslide/openslide-python) | `LGPL-2.1-only AND BSD-3-Clause AND MIT AND LicenseRef-Public-Domain` | Yes — see §2 and §2a | Used under the GPL option of LGPL-2.1 §3; §2a sets out an independent basis under LGPL-2.1 §6. |
| [openslide-bin](https://github.com/openslide/openslide-bin) (native OpenSlide libraries) | `LGPL-2.1-only` plus bundled components, see §3 | Yes — see §2, §2a and §3 | Ships the OpenSlide C library and its dependencies as binaries. |
| [NumPy](https://numpy.org/) | `BSD-3-Clause` plus permissive licences of bundled third-party code, `see licenses/numpy/` | Yes — permissive | |
| [pandas](https://pandas.pydata.org/) | `BSD-3-Clause` | Yes — permissive | |
| [scikit-image](https://scikit-image.org/) (`skimage.color`, `skimage.morphology`, `skimage.transform`) | `BSD-3-Clause` | Yes — permissive | |
| [Matplotlib](https://matplotlib.org/) (incl. `pyplot`, `ticker`, `patches`, `widgets`) | Matplotlib licence (BSD-compatible, PSF-derived) | Yes — permissive | Bundled fonts (STIX, BaKoMa, DejaVu, Computer Modern) are separately licensed under SIL OFL-1.1 / permissive terms; see `licenses/` in the distribution. |
| [matplotlib-scalebar](https://github.com/ppinard/matplotlib-scalebar) | `BSD-2-Clause` | Yes — permissive | |
| [Pillow](https://python-pillow.org/) (`PIL.Image`, `PIL.ImageDraw`, `PIL.ImageFont`) | `MIT-CMU` (HPND) | Yes — permissive | |
| [openpyxl](https://openpyxl.readthedocs.io/) | `MIT` | Yes — permissive | Not imported directly; required by pandas as the engine for reading and writing `.xlsx` files. |

### 1a. Transitive dependencies

The PyInstaller bundle contains not only the packages listed above but also
everything they depend on. Those components are redistributed too and their
licences must ship with the binary. At the time of writing this includes
`scipy`, `networkx`, `imageio`, `tifffile`, `lazy_loader`, `packaging`
(via scikit-image); `contourpy`, `cycler`, `fonttools`, `kiwisolver`,
`pyparsing`, `python-dateutil`, `six` (via matplotlib); `tzdata`
(via pandas); `et_xmlfile` (via openpyxl); and `importlib_metadata` together
with its own dependency `zipp`. The exact set differs between the Windows and
macOS builds, because some dependencies are platform- or Python-version
specific. All are BSD-, MIT-, or Apache-2.0-licensed and therefore compatible
with GPL-3.0-or-later.

Because this set changes whenever a dependency is upgraded, it is **not
maintained by hand**. `make_release_windows.py` and `make_release_mac.py`
resolve the full dependency closure at build time, copy each component's licence
files into `licenses/`, and write `licenses/INVENTORY.md` listing every bundled
component with its version, licence and the origin of the licence text. That
generated inventory — not this document — is the authoritative record for a
given release.

### 1b. Components whose distribution ships no licence text

A few packages do not record a licence file in their wheel metadata, and
Conda-installed packages frequently lose the record entirely. For these, the
unmodified upstream licence text is kept in the repository under

```
licenses-manual/<distribution name>/LICENSE
```

and the release scripts copy it into `licenses/<distribution name>/` whenever
the package itself provides nothing. The generated `licenses/INVENTORY.md`
marks such entries with `manual` in its *Source* column, so it stays visible
which texts came from the package and which were supplied by hand.

No package in the current build needs this. The mechanism is kept because the
situation changes with every dependency upgrade: if a build warns that no
licence file was found for a package, fetch the upstream text, place it in
`licenses-manual/<distribution name>/LICENSE`, and re-run the build before
publishing the release.

## 2. OpenSlide — use under the GPL option of LGPL-2.1 §3

OpenSlide, `openslide-python` and the native libraries shipped in
`openslide-bin` are licensed under the **GNU Lesser General Public License,
version 2.1 only** (without an "or later" clause). LGPL-2.1-only is not by
itself compatible with GPL-3.0.

Section 3 of the LGPL-2.1 resolves this. It reads, in relevant part:

> "You may opt to apply the terms of the ordinary GNU General Public License
> instead of this License to a given copy of the Library. To do this, you must
> alter all the notices that refer to this License, so that they refer to the
> ordinary GNU General Public License, version 2, instead of to this License.
> (If a newer version than version 2 of the ordinary GNU General Public License
> has appeared, then you can specify that version instead if you wish.)"

**We hereby exercise that option.** The copies of OpenSlide, `openslide-python`
and the LGPL-2.1-licensed native libraries redistributed as part of the
DABquantifier distribution are used, and are redistributed by us, under the
terms of the **GNU General Public License, version 3**.

This does not affect anyone else's rights: OpenSlide upstream remains available
under the LGPL-2.1 from its own authors, and recipients who obtain OpenSlide
from upstream are not bound by the choice made here.

The election made here names GPL version 3. DABquantifier's own code remains
available under `GPL-3.0-or-later`; a recipient who wishes to exercise that
option under a later version of the GPL can obtain OpenSlide from upstream
under the LGPL-2.1 and make the corresponding election for that version, as
section 3 of the LGPL-2.1 permits.

Section 2a sets out an independent basis on which these copies may be
redistributed, which does not depend on the election made here.

## 2a. OpenSlide — replacing the bundled library

Independently of the election made in §2, the conditions of LGPL-2.1 §6 are met
for the copies of OpenSlide redistributed with DABquantifier.

**The LGPL text accompanies the distribution**, in `licenses/openslide-bin/` and
`licenses/openslide-python/` of every release archive.

**OpenSlide is not linked into the executable.** `openslide-python` loads it at
run time through `ctypes`, so it is shipped as a separate shared library that
can be replaced without rebuilding DABquantifier:

| Platform | Path inside the release archive |
|---|---|
| Windows | `DABquantifier/_internal/openslide_bin/libopenslide-1.dll` |
| macOS | `DABquantifier.app/Contents/Frameworks/openslide_bin/libopenslide.1.dylib` |

Replacing that file with an ABI-compatible build of OpenSlide (soname
`libopenslide.1`) is sufficient; no relinking step is required.

**Everything that uses the library is distributed as source.** Both
DABquantifier itself and `openslide-python` are published as source code, so a
modified OpenSlide can be used with an unmodified DABquantifier.

**The libraries are redistributed unmodified**, and their complete source is
distributed alongside the binaries: the source archive of the exact
`openslide-bin` version used is attached to the release it belongs to, next to
the binary archives — see §7. It contains the build system together with the
sources of OpenSlide and all of its dependencies. Upstream, the same material is
published by the OpenSlide project at
<https://github.com/openslide/openslide-bin>. The version shipped with a given
release is recorded in `licenses/INVENTORY.md`.

## 2b. libCZI — statically linked

ZEISS `libCZI` is licensed `LGPL-3.0-or-later` and is offered by Carl Zeiss
Microscopy GmbH under a dual model, LGPL or commercial. It is **not** used here
under a commercial licence. `aicspylibczi` builds libCZI as a git submodule and
links it statically into its Python extension module, so it cannot be replaced
by substituting a file.

No LGPL relinking obligation arises from this. libCZI reaches DABquantifier
inside a work that is itself licensed `GPL-3.0-or-later` — `aicspylibczi` — and
the applicable obligation is therefore the GPL's: the complete corresponding
source must be available. It is:

| Component | Source |
|---|---|
| `aicspylibczi` | <https://github.com/bioio-devs/aicspylibczi> |
| ZEISS `libCZI` | <https://github.com/ZEISS/libczi> |

The source distribution of `aicspylibczi` contains the libCZI sources in full,
as the `libCZI/` directory of the archive, so both components are covered by a
single file. That archive is attached to every release next to the binary
archives — see §7.

Note that the `aicspylibczi` README states that libCZI "imposes GPLv3". libCZI
itself is published under the LGPL v3; `aicspylibczi` applies the GPL to the
combined work, which the LGPL permits. Either way, `aicspylibczi` is
`GPL-3.0-or-later`, and that is what requires DABquantifier to be GPL.

## 3. Native libraries bundled by `openslide-bin`

`openslide-bin` redistributes the OpenSlide C library together with its
dependencies. The version differs between platforms — the v1.5 Windows release
ships 4.0.0.11 and the macOS release 4.0.0.13; `licenses/INVENTORY.md` of each
release records the exact version. The SPDX licence expression declared by
`openslide-bin` is:

```
LGPL-2.1-only AND blessing AND BSD-1-Clause AND BSD-2-Clause
AND BSD-3-Clause AND BSD-3-Clause WITH PCRE2-exception
AND BSD-4.3TAHOE AND IJG AND LGPL-2.0-or-later
AND (LGPL-2.1-only OR MPL-1.1) AND LGPL-2.1-or-later
AND libpng-2.0 AND libtiff AND MIT AND Zlib
```

One of these is a dual licence where the choice matters for GPL-3.0
compatibility. For the copies redistributed with DABquantifier we make the
following elections:

| Dual licence | Our election | Reason |
|---|---|---|
| `LGPL-2.1-only OR MPL-1.1` | **LGPL-2.1-only**, then relicensed to GPL-3.0 under LGPL-2.1 §3 (see §2) | MPL-1.1 is not GPL-compatible; the LGPL option is. |

All remaining licences in the expression (BSD variants including the PCRE2
exception, the SQLite blessing public-domain dedication, MIT, Zlib, IJG,
libpng-2.0, libtiff, LGPL-2.0-or-later, LGPL-2.1-or-later) are compatible with
GPL-3.0-or-later, either because they are permissive or because they carry an
"or later" clause that permits upgrading to GPL-3.0. The PCRE2 exception only
grants additional permissions and therefore does not restrict redistribution.

A complete set of the component licence texts is installed by `openslide-bin`
in its own `licenses/` subdirectory and is reproduced in the `licenses/`
directory of the DABquantifier distribution.

## 4. Python runtime and standard library

The binary distribution embeds a copy of the CPython interpreter and parts of
its standard library, including `tkinter` and the underlying **Tcl/Tk**
libraries.

| Component | Licence | Compatible |
|---|---|---|
| CPython (interpreter and standard library: `os`, `platform`, `pathlib`, `datetime`, `time`, `math`, `sys`, `json`, `subprocess`, `concurrent.futures`, `multiprocessing`, `tkinter`) | Python Software Foundation License 2.0 | Yes — GPL-compatible |
| Tcl/Tk | BSD-style ("Tcl/Tk licence") | Yes — permissive |

## 5. Build tooling (not redistributed)

| Component | Licence | Notes |
|---|---|---|
| [PyInstaller](https://pyinstaller.org/) | `GPL-2.0-or-later` **with the PyInstaller bootloader exception** | The bootloader stub is the only PyInstaller code present in the distributed executable. The exception explicitly permits distributing frozen applications under any licence compatible with the application's own dependencies, and does not require attribution. PyInstaller itself has not been modified. |

## 6. Fonts

Fonts shipped with Matplotlib (DejaVu, STIX, Computer Modern) are covered by
their own licences (SIL OFL-1.1 or permissive terms) and are included in the
`licenses/` directory.

DABquantifier loads **Arial** at runtime through `PIL.ImageFont.truetype`
to label tiles, falling back to `ImageFont.load_default()` when it is not
available. Arial is a proprietary Monotype typeface: it is *used* from the
operating system where present, and is **never redistributed** with
DABquantifier. No font file must be added to the bundle for this purpose.
If a guaranteed-identical rendering across systems is ever required, replace
the lookup with a freely redistributable font such as DejaVu Sans and add its
licence to `licenses/`.

---

## 7. How to obtain the corresponding source code

In accordance with section 6 of the GPL-3.0, the complete corresponding source
code for DABquantifier — including all Python sources, the PyInstaller `.spec`
files and build instructions — is available at:

**<https://github.com/joerg-swg/DABquantifier>**

The corresponding source of the copyleft-licensed components redistributed in
the binary distribution is **attached to every release as an additional asset**,
in exactly the versions that release was built from, so that it can be obtained
from the same place and in the same way as the binaries:

| Asset | Component | Applies to |
|---|---|---|
| `aicspylibczi-3.3.1.tar.gz` | `aicspylibczi`, including the full ZEISS `libCZI` sources | both platforms |
| `openslide_bin-4.0.0.11.tar.gz` | OpenSlide and its native dependencies, with the build system | Windows release |
| `openslide_bin-4.0.0.13.tar.gz` | OpenSlide and its native dependencies, with the build system | macOS release |
| `openslide_python-1.4.3.tar.gz` | `openslide-python` | both platforms |

The archives are the unmodified source distributions published by the projects
themselves. Their upstream homes are:

| Component | Source |
|---|---|
| `aicspylibczi` (incl. ZEISS `libCZI`) | <https://github.com/bioio-devs/aicspylibczi> |
| OpenSlide and its native dependencies | <https://github.com/openslide/openslide-bin> |
| `openslide-python` | <https://github.com/openslide/openslide-python> |

The versions shipped in a given release are recorded in
`licenses/INVENTORY.md` inside that release archive; the file names of the
attached source archives list them explicitly.

### Written offer

Should a release page ever become unavailable, the following offer applies in
addition. For a period of **three years** from the date on which a given release
was published, we will, on request from anyone who possesses the corresponding
binary distribution, supply the complete corresponding source code of the
copyleft-licensed components redistributed in that release — `aicspylibczi`
including ZEISS `libCZI`, OpenSlide and its native dependencies as shipped by
`openslide-bin`, and `openslide-python` — on a medium customarily used for
software interchange, for no more than the cost of performing the distribution.

Requests should be sent to **joerg.schweiggert@gmail.com**.

The source archives of the exact versions shipped in each release are retained
for this purpose, so that the offer can be honoured independently of what the
upstream projects publish at the time of the request.

Copyright (C) 2026 Jörg Schweiggert &lt;joerg.schweiggert@gmail.com&gt; and
Franz Schweiggert &lt;franz.schweiggert@uni-ulm.de&gt;.

---

*Last reviewed: 2026-12-01. This file must be updated whenever a dependency is
added, removed or upgraded.*
