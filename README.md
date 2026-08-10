# DABquantifier

Quantification of DAB immunohistochemistry in whole-slide images.

DABquantifier measures the fraction of DAB-positive tissue in whole-slide
images. It separates the DAB stain from the counterstain by colour
deconvolution, applies a grey-value threshold to each channel, and reports the
DAB-positive area as a percentage of the tissue area.

Whole-slide images are too large to process in one piece, so the slide is cut
into square **tiles** that are analysed one at a time. Every tile is classified
as a **central tile** (fully covered by tissue) or an **edge tile** (partly
background). Two different methods are available for distinguishing both types.
Both types are reported, but the central-tile value is usually the more
robust number, because tissue edges are more prone to staining artefacts.

Supported formats are Zeiss **CZI** (via `aicspylibczi`) and everything
**OpenSlide** reads — `.scn`, `.ndpi`, `.svs`, `.mrxs`, `.tif`, `.dcm` and
similar.

---

## Intended use

> **FOR RESEARCH USE ONLY.**
> DABquantifier is a research tool for the quantification of DAB
> immunohistochemistry signals in whole-slide images. **It is not a medical
> device and is not intended, and must not be used, for clinical diagnosis,
> for guiding patient treatment, or for any other diagnostic procedure.**
> It has **not** been validated, certified or approved under Regulation (EU)
> 2017/745 (MDR), Regulation (EU) 2017/746 (IVDR), by the FDA, or by any other
> regulatory body. Any results produced by this software must be reviewed and
> interpreted by a qualified researcher, and any use is at the user's own risk.
>
> **Any liability is excluded.** To the extent that such an exclusion is not
> permitted by applicable law, liability is limited to the maximum extent that
> applicable law does permit.

---

## Getting started

Download the release **archive** from the releases page, unpack it anywhere, go to the subfolder `DABquantifier` and run `DABquantifier.exe`; no installation is required. On first start, a
notice with the licence and the disclaimer appears once per user and version.

Results are always written **next to the image files**, so keep each experiment
in its own directory. Please note that windows has a maximum acceptable pathlength of 256 characters. You will be notified if your chosen path is too long. Please use a parent directory in this case.

To run from source instead, see [Running from source](#running-from-source).

---

# Manual


## 1 · Image type and directory

**Choose image type (file extension)** — choose the image file type here,
either `czi` or `Other Type` (enter the file extension **without the dot** into
the field, e.g. `svs`). This choice determines which reader is used, so set it
first.

**path to directory of images** — set the path to the directory of images via
`select`. This path is used by the threshold loop, the batch area, *summarize*
and *close_up*.

## 2 · Automatic detection of the maximum DAB threshold

Recommended workflow:

1. Copy all control images into one folder.
2. Select this folder in section 1.
3. Set **acc. error (%)** — the maximum percentage of DAB-positive pixels you
   are willing to accept within control tissue.
4. *Optional:* define a ROI for each control image in section 4. If you intend
   to analyse only central tiles later, it is recommended to place these ROIs
   so that they cover central tissue areas only. Try also to keep artefacts
   that you want to exclude later out of the ROI.
5. Set **dab threshold start value** — usually between 185 and 200.
6. Press **start loop to determine DAB threshold**.

The loop raises the threshold step by step and measures the DAB-positive
percentage in every control image and scene at each step. As soon as the worst
image exceeds the accepted error, the search stops and backs off to the last
safe value. That value appears in **dab threshold final value** and is written
into the *DAB thres* parameter below, so all subsequent analyses use it.

## 3 · Analysis parameters

These apply to the precheck, the tile analysis and the batch runs alike.

| Parameter | Meaning |
|---|---|
| **DAB thresh** | threshold to determine DAB-positive pixels (value between 0 and 255) |
| **Tissue thresh** | threshold to determine tissue-positive pixels (value between 0 and 255) |
| **Limit factor** | see the note below |
| **Scale factor (pre)** | downscaling applied by the *precheck* and *exclude tiles* functions |
| **Scene index** | only relevant for CZI images that contain more than one scene |
| **Tile size** | edge length of the analysed tiles in pixels. The default of 2000 means 2000 × 2000 px tiles; keep it between 500 and 4000. |
| **Figure scale** | downscaling of the final overview figure. 0.2 works well for most images; automatically reduced for large ones. Affects the figures only, never the measured values. |
| **Min cell size** | objects with fewer connected pixels than this are not counted as DAB positive |
| **Min tissue size** | objects with fewer connected pixels than this are not counted as tissue positive |
| **Edge ratio** | see the note below |
| **Edge definition** | `corner` applies the corner rule below. `ratio` instead uses *edge ratio* as the minimum fraction of tissue-**negative** pixels that makes a tile an edge tile. |
| **Overlay color** | colour used for the DAB and tissue mask overlays |

**Note: how edge tiles are detected in `corner` mode.** *Edge ratio* sets the
size of the four corner windows that are inspected: 0.05 means each window
covers 5 % of the tile width and 5 % of the tile height. The *limit factor* is
multiplied by the number of pixels in one such window, and the product is the
minimum number of tissue-positive pixels that corner must contain. A tile that
falls below this value in any one of its four corners is classified as an edge
tile.

> *Example:* a corner window of 100 × 100 px contains 10000 px. With a limit factor
> of 0.01 the threshold is 100 — a tile with fewer than 100 tissue-positive pixels
> in one of its corners counts as an edge tile.

## 4 · Single Area — individual images

**select image** — choose one slide (and also one scene for CZI) to analyse;
the path appears in the field below.

**set ROI** — define a region of interest. All subsequent steps are then
restricted to that area, and the resulting x/y limits are shown in the fields
underneath. The ROI is stored next to the image as a small JSON file and is
picked up again automatically on later runs; for CZI it is stored per scene, so
scene 1 and scene 2 can have different regions. You can also type the four
values in by hand.

**start precheck** — a fast analysis of the image as a whole (not tile by tile)
after downscaling with *scale factor (pre)*. Use it to check that the two
thresholds separate what you want them to separate, before committing to the
full-resolution run.

**start tile analysis** — the high-resolution, tile-wise analysis with no
downscaling. It can run sequentially (`seq`) or in parallel (`par`) via
multiprocessing; in `par` mode the tiles are distributed over *n* workers,
where *n* is the number of CPU cores minus one. Both modes produce identical
numbers. `seq` mode may be beneficial if other tasks are performed
simultaneously on the same computer.

**exclude tiles** — select tiles with artefacts (folds, bubbles, pen marks,
torn tissue) interactively. **A preceding tile analysis is required for this
step.** Afterwards a figure documenting the excluded tiles is created, together
with an Excel sheet listing them. That sheet is picked up later by *summarize*
and *close_up*, so the artefactual tiles can be left out of the totals.

## 5 · Batch Area — all images of one directory

Runs the same operations consecutively over every file in the image directory
that carries the selected file extension.

**select image(s)** — collects all matching images from the directory and lists
them in the grey field below, one line per image (and per scene for CZI). Where
a ROI has been defined, its coordinates appear in brackets at the end of the
line and will be applied. To ignore a stored ROI and analyse the whole image,
delete the coordinates inside the brackets so that only `[]` remains. The field
is an ordinary text box, so you can also remove whole lines or use copy & paste.

**start precheck loop** — the fast, downscaled whole-image analysis for every
listed entry, using *scale factor (pre)*.

**start tile analysis loop** — the high-resolution tile-wise analysis for every
listed entry, again selectable as `seq` or `par`.

## 6 · Histograms and summary

**load npz-file & save as png-file** — every tile analysis stores the per-tile
grey-value histograms in compact `.npz` files. This button renders one of them
as a grid of small histograms, one per tile, with the threshold drawn in and
edge tiles marked in red, and saves it as a PNG. Useful for understanding why a
particular tile behaved unexpectedly, without repeating the analysis.

**summarize** — loops through all Excel sheets produced by the tile analyses in
the image directory and writes a summary file in which each image is
represented by a single row. The DAB-positive and tissue-positive pixels of the
individual tiles are summed up, both with and without the excluded tiles. For
CZI, a second file additionally averages the scenes of each slide.

## 7 · Generate whole and close-up images for representative images

Produces publication-ready figures (9 in total): an overview of the whole slide
with a rectangle marking a magnified region, plus that region at full
resolution with and without the mask overlays. Each panel is saved separately,
with and without scale bar and rectangle, so you can assemble your own layout.

A summary file from section 6 is required — it is screened to pick the
representative image.

| Control | Meaning |
|---|---|
| **file_value** | whether the image with the `min`, `max` or `median` DAB-positive percentage is selected. `special_xlsx` lets you pick one analysis file by hand instead. |
| **window value** | whether the close-up with the `min`, `max` or `mean` DAB-positive percentage within that image is selected |
| **tile selection** | whether all tiles (`Total`) or only central tiles (`Central`) are considered for the selection |
| **ignore exclude** | when active, excluded tiles are not considered for the selection |
| **h-close-up factor** | how many tiles the close-up spans in height |
| **w-close-up factor** | how many tiles the close-up spans in width |
| **Scale bar whole (mm)** | length of the scale bar in the whole image, in mm |
| **Scale bar closeup (um)** | length of the scale bar in the close-up, in µm |
| **scale factor whole** | scale factor for the whole image |
| **scale factor closeup** | scale factor for the closeup image |
| **close_up** | starts generating the images |

## 8 · Footer

The **Note** field shows the current status. **LEGAL DISCLAIMER** turns red on
mouse-over and shows the full research-use-only notice. **exit** closes the
program; if a parallel analysis is still running it asks first and terminates
the worker processes cleanly.

---

## Output files

All files are written next to the images. `<name>` is the image file name; the
`_sc1` part appears for CZI only.

| File | Produced by | Content |
|---|---|---|
| `<name>_sc1_roi.json` | set ROI | the stored region of interest |
| `<name>_PRE_sc1_overview.png` | precheck | downscaled RGB, tissue mask, DAB mask and overlays |
| `<name>_PRE_sc1_histo.png` | precheck | grey-value histograms with the thresholds |
| `<name>_sc1_overview.png` | tile analysis | full mosaic with tile grid, masks and overlays, axes in original pixels |
| `<name>_sc1_histoSum.png` | tile analysis | summed histograms of all central tiles |
| `<name>_sc1_analysis.xlsx` | tile analysis | sheet *Info*: all settings and totals · sheet *Data*: one row per tile |
| `<name>_sc1_histograms_tissue.npz`<br>`<name>_sc1_histograms_dab.npz` | tile analysis | per-tile histograms for later inspection |
| `<name>_sc1_excluded_tiles.xlsx` | exclude tiles | the tile numbers you marked |
| `<timestamp>_<type>_summary.xlsx` | summarize | one row per image and scene |
| `<timestamp>_czi_summary_mean_over_scenes.xlsx` | summarize | scenes averaged per slide (CZI only) |
| `<date>_<name>_sc1_<file>_<window>/` | close_up | the nine PNGs of the whole image and the close-up |

In the *Data* sheet, `x-position` / `y-position` are relative to the ROI, while
`x-position (original pixel)` / `y-position (original pixel)` are absolute
coordinates in the full slide — the latter match the axes of the overview
figures.

## Practical notes

**Suggested order of work.**  
→ Copy control images to a separate folder
→ Set the image type
→ Set directory to control images
→ Optional: Load individual controls and define ROIs for each of them to exclude edge area or area with artefacts
→ determine the DAB threshold on the controls 
→ check the settings on controls with *precheck* (batch or single), adjust settings if necessary 
→ check also the tissue selection and adjust the tissue threshold if required. **Note**: The excel-file from *precheck* also provides Otsu and Valley-thresholds. You may use those for tissue-thresholds.
→ if results are satisfying, run *tile analysis* on the control image with the highest DAB-positive pixel percentage (should be close to the accepted error) according to the precheck result and inspect the overview 
→ if results are satisfying, run batch *tile analysis* on the remaining controls. Please note that this is time-consuming - you may want to adjust your power saving settings on your computer. Confirm that DAB-positive pixel percentage is below the accepted error and inspect the results
→ if results are satisfying, set directory to sample images
→ run *precheck* in batch mode on all sample images with the same settings as for the controls and inspect the results
→ if results are satisfying, run *tile analysis* on one sample image and inspect the results
→ if results are satisfying, run *tile analysis* in batch mode on all sample images. Please note that this is time-consuming - you may want to adjust your power saving settings on your computer. 
→ Use *summarize* to summarize your data into a single excel-file and plot your data
→ Use *close_up* to generate publication ready figures.

**Memory.** Whole-slide analysis is memory-hungry. If the program reports "not
enough memory", reduce *figure scale* or restrict the analysis to a reduced region by *setROI*.

**Reproducibility.** Every `_analysis.xlsx` records the complete parameter set
in its *Info* sheet, including thresholds, tile size, ROI and program version.
Keep those files with your data.

---

## Licence

DABquantifier is free software: you can redistribute it and/or modify it under
the terms of the **GNU General Public License, version 3, or (at your option)
any later version** as published by the Free Software Foundation.

DABquantifier is distributed in the hope that it will be useful, but **WITHOUT
ANY WARRANTY**; without even the implied warranty of MERCHANTABILITY or FITNESS
FOR A PARTICULAR PURPOSE. See the [GNU General Public License](LICENSE) for
more details.

You should have received a copy of the GNU General Public License along with
DABquantifier. If not, see <https://www.gnu.org/licenses/>.

```
SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Jörg Schweiggert <joerg.schweiggert@gmail.com>
Copyright (C) 2026 Franz Schweiggert <franz.schweiggert@uni-ulm.de>
```

### Why the GPL?

DABquantifier reads Zeiss CZI whole-slide images through
[`aicspylibczi`](https://github.com/AllenCellModeling/aicspylibczi), which wraps
ZEISS `libCZI` and is itself licensed under the GPL-3.0-or-later. Any
distributed program that incorporates it must therefore also be distributed
under the GPL. A proprietary or differently licensed build of DABquantifier is
not possible while this dependency is in use.

### Third-party components

The released Windows executable is a [PyInstaller](https://pyinstaller.org/)
bundle. It therefore redistributes the CPython interpreter, Tcl/Tk and every
Python package DABquantifier depends on — directly (aicspylibczi, OpenSlide,
NumPy, pandas, scikit-image, Matplotlib, matplotlib-scalebar, Pillow, tqdm,
openpyxl) and transitively (SciPy, tifffile, fontTools and roughly a dozen
more). All of these are licensed under terms compatible with the
GPL-3.0-or-later.

Two documents describe this:

- **[THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md)** — the reasoning:
  which licence applies to each component and why it is compatible with the
  GPL.
- **`licenses/INVENTORY.md`** inside each release archive — the record:
  every component actually bundled in that specific build, with version and
  licence, generated automatically at build time. The unmodified licence
  texts sit in the same `licenses/` directory.

One point is worth highlighting: OpenSlide and `openslide-python` are licensed
under the LGPL-2.1-**only**. The copies redistributed with DABquantifier are
used under the option granted by section 3 of the LGPL-2.1, which permits
applying the terms of the ordinary GNU General Public License, version 3, to a
given copy of the library. OpenSlide remains available under the LGPL-2.1 from
its upstream authors.

Arial is loaded from the operating system at runtime to label image tiles, with
an automatic fallback when it is unavailable. No proprietary font file is
redistributed with DABquantifier.

### Obtaining the source code

In accordance with section 6 of the GPL-3.0, the complete corresponding source
code for every released binary — all Python sources, the PyInstaller `.spec`
file and the build instructions — is published at:

**<https://github.com/joerg-swg/DABquantifier>**



### Downloads

Please download the release **archive**, not a bare `.exe`. The archive
contains the executable together with the licence texts that the GPL requires
to accompany the program:

```
DABquantifier-<version>-win64.zip
├── DABquantifier
    ├── _internal
    └── DABquantifier.exe
├── LICENSE
├── THIRD-PARTY-LICENSES.md
├── README.md
└── licenses/
    ├── INVENTORY.md
    └── <one directory per bundled component>
```

### Running from source

```
git clone https://github.com/joerg-swg/DABquantifier
cd DABquantifier
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux / macOS
pip install -r requirements.txt
python DABquantifier.py
```

Python 3.10 or newer. On Debian/Ubuntu, tkinter has to be installed separately:
`sudo apt install python3-tk`.

`requirements.txt` pins **scikit-image ≥ 0.26** — earlier versions lack the
`max_size` argument of `remove_small_objects` and the analysis will not run —
and **Pillow ≥ 10.1**, which is needed to scale the fallback font used for the
tile numbers.

We also provide a requirements-lock.txt file that contains the locked requirements out of which this release has been built.
We also provide a requirements-dev.txt for the tools needed to build the Windows release.

### Contributing

By contributing to DABquantifier you agree that your contribution is licensed
under the GPL-3.0-or-later. Please add an `SPDX-FileCopyrightText` line for
yourself to any file you create, and keep the existing licence headers intact.

## How to cite

If DABquantifier contributes to work you publish, please cite it:

> [Computer software]. <https://github.com/joerg-swg/DABquantifier>

The Paper-ID will follow after publication.


## Disclaimer

Parts of this work were carried out at AaviGen GmbH. DABquantifier is released as a research tool and is not a commercial product. AaviGen GmbH provides no support, no warranty and no fitness guarantee for any purpose; any liability is excluded.

No warranty of any kind is given, and **any liability is excluded**. To the
extent that such an exclusion is not permitted by applicable law, liability is
limited to the maximum extent that applicable law does permit.

**FOR RESEARCH USE ONLY. Not for use in diagnostic procedures.**
