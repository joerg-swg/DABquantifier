# -*- coding: utf-8 -*-
## ALL_FUNC.py — script for general functions
#
# This file is part of DABquantifier.
# https://github.com/joerg-swg/DABquantifier
#
# Copyright (C) 2026 Jörg Schweiggert <joerg.schweiggert@gmail.com>
# Copyright (C) 2026 Franz Schweiggert <franz.schweiggert@uni-ulm.de>
#
# DABquantifier is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# DABquantifier is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with DABquantifier.  If not, see <https://www.gnu.org/licenses/>.
#
# FOR RESEARCH USE ONLY. Not for use in diagnostic procedures.
# Any liability is excluded.
#
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Jörg Schweiggert <joerg.schweiggert@gmail.com>
# SPDX-FileCopyrightText: 2026 Franz Schweiggert <franz.schweiggert@uni-ulm.de>



import json
from pathlib import Path
import numpy as np

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import pandas as pd
from matplotlib.ticker import ScalarFormatter
import math

from pathlib import Path
from skimage.color import combine_stains, rgb2gray


#colors
midnight = '#072643'
methylene = '#64ade1'
aerospace = '#d54828'
apricot = '#f19c77'

col_table = {'red': (255,0,0), 'blue': (0,0,255), 'cyan': (0,255,255), 'green': (0,128,0), 'orange': (255,165,0), 'white': (255,255,255)}

# ---------------------------------------------------------------------
# Stain vectors for H-DAB colour deconvolution
# ---------------------------------------------------------------------
# Ruifrok & Johnston haematoxylin and DAB, normalised to unit length, with
# the residual as their normalised cross product.
#

# normalising Ruifrok & Johnston vectors
_H = np.array([0.65, 0.70, 0.29]); _H /= np.linalg.norm(_H)
_D = np.array([0.27, 0.57, 0.78]); _D /= np.linalg.norm(_D)
_R = np.cross(_H, _D);             _R /= np.linalg.norm(_R)

# rows = stain vectors; for combine_stains (stains -> RGB)
RGB_FROM_HDAB = np.stack([_H, _D, _R])

# for separate_stains (RGB -> stains); used by the worker modules
HDAB_FROM_RGB = np.linalg.inv(RGB_FROM_HDAB)

# index of DAB in this basis
DAB_CHANNEL = 1
# Colour libCZI fills the parts of a requested region with that no sub-block
# covers. It must be passed on every read_mosaic call: with aicspylibczi's
# default (None) libCZI leaves such areas black at scale_factor 1 but white at
# scale_factor < 1, so the pre-check and the tile analysis disagree.
# Unacquired area is slide background. Black would count as tissue (it lies
# below any tissue threshold) and as DAB-positive (the optical density of a
# zero pixel is unbounded), entering numerator and denominator alike - on the
# test slide a floor of 0.84 percentage points, enough to put an acceptance
# error of 0.1 % out of reach.
# Values are normalised per channel, 0.0-1.0, independent of the bit depth:
# 1.0 is the maximum of the destination pixel type, i.e. 255 for 8-bit data.
CZI_BACKGROUND = (1.0, 1.0, 1.0)


def od_for_grey_table():
    """Translates each grey value 0-255 into its corresponding optical density.

    The user can define a more intuitive DAB threshold; this table converts 
    that parameter into the optical density actually compared against via bisection
    using the same basis the analysis deconvolves with, so the stain matrix is not
    duplicated here. Note that separate_stains scales concentrations by 1/6,
    because skimage normalises by log(1e-6) = -6*ln(10); the analysis undoes
    that with a factor 6, and this table works in the same scaled units.

    The grey conversion occurs via skimage's luminance-weighted rgb2gray.
    """
    # 256 searches run in parallel: element k of every array below belongs to
    # grey value k, and numpy advances all of them in the same 60 steps.
    # target grey values 0-255
    target = np.arange(256, dtype=float)

    # lower bound of every search interval; OD 0 means no stain, grey 255
    lo = np.zeros(256)

    # upper bound; at OD 50 the grey value is practically 0, so every
    # solution is guaranteed to lie inside
    hi = np.full(256, 50.0)

    # 50 / 2**60 is below float64 resolution, further steps (more iterations
    # than 60) change nothing
    for _ in range(60):

        # midpoint of every interval
        mid = 0.5 * (lo + hi)

        # stain array carrying only DAB at the current midpoints;
        # haematoxylin and residual stay zero
        stains = np.zeros((1, 256, 3))
        stains[0, :, DAB_CHANNEL] = mid / 6.0

        # reconstruct RGB from DAB alone and convert to grey scale
        grey = rgb2gray(combine_stains(stains, RGB_FROM_HDAB))[0] * 255.0

        # still brighter than the target means the wanted OD is larger
        # (the higher the optical density, the lower the grey value)
        # highly stained images => high OD, low grey value
        brighter = grey > target

        # too bright: raise the lower bound, otherwise keep it
        lo = np.where(brighter, mid, lo)

        # too dark: lower the upper bound, otherwise keep it
        hi = np.where(brighter, hi, mid)

    # midpoint of the 256 collapsed intervals; these are the answers
    return 0.5 * (lo + hi)

def dab_od_channel(rgb, conv_matrix=None, channel=None, factor=6.0):
    """DAB optical density of an uint8 RGB image.

    Same values as separate_stains(rgb, HDAB_FROM_RGB)[..., DAB_CHANNEL]
    * 6.0, but computed in float32 rather than float64: half the memory
    traffic, and verified over 6.25 million random RGB triples to give
    the identical mask at every threshold (largest deviation 1.2e-6 in
    optical density).

    The input is not modified: astype() always copies.
    """
    if conv_matrix is None:
        conv_matrix = HDAB_FROM_RGB
    if channel is None:
        channel = DAB_CHANNEL
    v = np.asarray(conv_matrix)[:, channel].astype(np.float32)
    x = np.asarray(rgb).astype(np.float32)
    x /= np.float32(255.0)
    np.maximum(x, np.float32(1e-6), out=x)
    np.log(x, out=x)
    x /= np.float32(np.log(1e-6))
    od = x @ v
    np.maximum(od, 0, out=od)
    od *= np.float32(factor)
    return od

# index = DAB threshold on the 0-255 scale, value = equivalent optical density
OD_FOR_GREY = od_for_grey_table()

# Histogram edges on -OD. Negating turns the half-open bins of np.histogram
# into the same intervals a truncation to uint8 produces, so bin k holds
# exactly the pixels that would be stored as grey value k.
NEG_OD_EDGES = np.concatenate(([-1e9], -OD_FOR_GREY[1:], [1e9]))

# Greyscale DAB histogram use range=(0, 255), so the bin edges are spaced
# 255/256 apart, not 1. The counts are unaffected, but thresh_cutoff_lower in
# the precheck compares against these edges, and the Otsu threshold shifts if
# they change. Hence, histogram is streched to 257 bins
HIST_BINS = np.linspace(0, 255, 257)

def tile_pad(min_cell_size, min_tissue_size, scale_factor=1.0):
    """Overlap, in pixels, that each tile is read with.

    remove_small_objects works on one tile at a time. An object crossing a
    tile boundary is cut in two and each part is judged on its own size,
    so parts at or below the threshold are dropped although the whole
    object is larger. 

    Reading each tile with an overlap and discarding that overlap after
    the filter removes the loss. Factor 3.0 covers the longest axis of a 
    threshold-sized object up to an aspect ratio of about 2:1 (2*sqrt(k*A/pi) 
    with k = 2.25).
    
    Returns 0 unless the tile is read at full resolution: OpenSlide
    pyramid levels rarely have integer downsample factors, so the offset
    of the core region inside the padded tile would be rounded and
    neighbouring tiles would overlap or leave a gap of one pixel.
    """
    if scale_factor != 1:
        return 0
    largest = max(int(min_cell_size), int(min_tissue_size), 1)
    return int(np.ceil(3.0 * np.sqrt(largest / np.pi)))

def update_progress(root, pb,pb_var, status_var):
    new_value = pb_var.get()
    new_value += 10
    if new_value > 100:
        new_value = 0
    pb_var.set(new_value)
    pb["value"] = new_value
    root.after(1000, update_progress)  # Update every 1000 milliseconds (1 second)
    
    

def make_overlay_uint8(rgb_uint8, mask_bool, color='red', alpha=0.8):    
    out = rgb_uint8.astype(np.float32).copy()
    color_arr = np.array(col_table[color], dtype=np.float32)
    out[mask_bool] = alpha * color_arr + (1 - alpha) * out[mask_bool]
    return np.clip(out, 0, 255).astype(np.uint8)
    
def info_value(df_info, name, default="NA"):
    """Value from the Info sheet, or a default if the entry is absent.

    Analysis files written by older versions of DABquantifier do not
    carry every field. Reading one with .iloc[0] raises an IndexError
    and aborts the whole summary, so a missing entry returns the
    default instead.
    """
    hit = df_info.loc[df_info["Name"] == name, "Value"]
    return hit.iloc[0] if len(hit) else default

def checkROIother(filename):
    ### returns [] if there is no roi file; else [xmin,xmax,ymin,ymax]
    pp = Path(filename)
    imName = pp.stem
    exp_jsonfile = Path(imName + '_roi.json')  ### expected json file
    if exp_jsonfile.exists(): 
        with open(exp_jsonfile) as f:
            roi_data = json.load(f)
            
        x0 = roi_data['xmin']
        x1 = roi_data['xmax']
        y0 = roi_data['ymin']
        y1 = roi_data['ymax']
        f.close()
        return [x0,x1,y0,y1]
    else:
        return []
    
    

def checkROIczi(filename, sc_ind=0):
    ### returns [] if there is no roi file; else [xmin,xmax,ymin,ymax]
    pp = Path(filename)
    imName = pp.stem
    
    sc_x = 1        
    if not sc_ind in [0,1]:
        return []
    if sc_ind == 1:
        sc_x = 0
    if sc_ind == 0:
        sc_x = 1
        
        
    ### first look for file with given scene index; then try file without scene index; last try alternate scene index
    
    exp_jsonfile = Path(imName + '_sc' + str(sc_ind+1) + '_roi.json')

    if exp_jsonfile.exists(): 
        with open(exp_jsonfile) as f:
            roi_data = json.load(f)
            
        x0 = roi_data['xmin']
        x1 = roi_data['xmax']
        y0 = roi_data['ymin']
        y1 = roi_data['ymax']
        f.close()
        return sc_ind, [x0,x1,y0,y1]
    
    ### try without scene index (older version), it's scene 1
    exp_jsonfile = Path(imName + '_roi.json')
    #print(exp_jsonfile)
    if exp_jsonfile.exists(): 
        with open(exp_jsonfile) as f:
            roi_data = json.load(f)
            
        x0 = roi_data['xmin']
        x1 = roi_data['xmax']
        y0 = roi_data['ymin']
        y1 = roi_data['ymax']
        f.close()
        return 0, [x0,x1,y0,y1]
    ### try other scene index:
    exp_jsonfile = Path(imName + '_sc' + str(sc_x+1) + '_roi.json')
    ##print(exp_jsonfile)
    if exp_jsonfile.exists(): 
        with open(exp_jsonfile) as f:
            roi_data = json.load(f)
            
        x0 = roi_data['xmin']
        x1 = roi_data['xmax']
        y0 = roi_data['ymin']
        y1 = roi_data['ymax']
        f.close()
        return sc_x, [x0,x1,y0,y1]
    
    
    return -1, []
    

    
def checkROI(filename):
    ### returns [] if there is no roi file; else [xmin,xmax,ymin,ymax]
    pp = Path(filename)
    imName = pp.stem

    exp_jsonfile = Path(imName + '_roi.json')
    if exp_jsonfile.exists(): 
        with open(exp_jsonfile) as f:
            roi_data = json.load(f)
            
        x0 = roi_data['xmin']
        x1 = roi_data['xmax']
        y0 = roi_data['ymin']
        y1 = roi_data['ymax']
        return [x0,x1,y0,y1]
    else:
        return[]
    
def writeROI(filename, roi_info, im_type, sc_ind):
    
    pp = Path(filename)
    
    imName = pp.stem
    
    if im_type == 'czi':
        json_file = imName + '_sc' + str(sc_ind) + '_roi.json'
    else:
        json_file = imName + '_roi.json'
    
    json_string = json.dumps(roi_info)
    with open(json_file, 'w') as f:
        f.write(json_string)
    f.close()
      
    

def load_histo_fig(histo_filename, root, busyBar, busyLabel, busy_status_var):
    #fontsizes
    fs1=24
    fs3=6
    
    busy_status_var.set('BUSY: preparing histograms' )
    busyLabel.pack()
    busyBar.update()
    root.update_idletasks()
    
    pp = Path(histo_filename)
    histo_fname = pp.name
    folder = pp.parent  
    
    file_id =  histo_fname.split("_histograms")[0]
    excel_filename = folder / (file_id + "_analysis.xlsx")
    if not excel_filename.is_file():
        busyLabel.forget()
        busyBar.update()
        root.update_idletasks()
        return f"Analysis file not found: {excel_filename.name}"
        
    
    
    
    df_info = pd.read_excel(excel_filename, sheet_name="Info")
    df_data = pd.read_excel(excel_filename, sheet_name="Data")
    edge_tiles = df_data.loc[df_data["Tiletype"] == "edge tile", "Tilenumber"].tolist()
    
    tile_size = df_info.loc[df_info["Name"] == "Tile size", "Value"].iloc[0]
    scene_w_used = df_info.loc[df_info["Name"] == "Scene width used", "Value"].iloc[0]
    scene_h_used = df_info.loc[df_info["Name"] == "Scene height used", "Value"].iloc[0]
    
    dab_threshold = df_info.loc[df_info["Name"] == "DAB Threshold", "Value"].iloc[0]
    tissue_threshold = df_info.loc[df_info["Name"] == "Tissue Threshold", "Value"].iloc[0]
    
    histo_type = pp.stem.split("_")[-1]
    if histo_type == "dab":
        threshold = dab_threshold
    elif histo_type == "tissue":
        threshold = tissue_threshold
    else:
        busyLabel.forget()
        busyBar.update()
        root.update_idletasks()
        return (f"Cannot tell whether {histo_fname} holds DAB or tissue "
                f"histograms — expected the name to end in _dab or _tissue.")
    data_npz = np.load(pp)
    
    
    H = data_npz["hist"]       # Shape (N,256)
    coords = data_npz["coords"] # Shape (N,3)
    
    ncols = math.ceil(scene_w_used/tile_size)
    nrows = math.ceil(scene_h_used/tile_size)
    #tissue histograms  

    x_values = np.sort(np.unique(coords[:, 0]))
    y_values = np.sort(np.unique(coords[:, 1]))
    xmin = int(x_values.min())
    ymin = int(y_values.min())
    
    x_to_col = {x: i for i, x in enumerate(x_values)}
    y_to_row = {y: i for i, y in enumerate(y_values)}
    

    try:
        # cap the canvas: figsize*dpi must stay well below Tk's and Agg's
        # 2 GB limit (width*height*4 in a 32 bit int)
        MAX_EDGE_PX = 8000
        dpi_used = min(300, MAX_EDGE_PX / max(ncols*2, nrows*2))
        histo_fig = Figure(figsize=(ncols*2, nrows*2), dpi=dpi_used,
                           constrained_layout=True)
        axes = histo_fig.subplots(nrows, ncols, squeeze=False)
        histo_fig.suptitle(f'{histo_type} histograms\n"{file_id}"\n', fontsize=fs1, fontweight = "bold")    
        occupied = {(x_to_col[x], y_to_row[y]) for x, y, _ in coords}
        for hist, (x, y, i) in zip(H, coords):
            x_used = x-xmin
            y_used = y-ymin
            ax = axes[min(int(y_used/tile_size), nrows-1)][min(int(x_used/tile_size), ncols-1)]
            ax.plot(hist, color=midnight)
            if i in edge_tiles:
                color_used = aerospace
            else:
                color_used = midnight
        
            ax.set_title(f"Tile {i} at position x={x}, y={y}", fontsize=fs3, fontweight= "bold", color = color_used)
            ax.set_xlabel("")
            ax.set_ylabel("Frequency", fontsize=fs3)
            ax.tick_params(axis='both', labelsize=fs3)
            ax.grid(True, alpha=0.2)
            ax.axvline(x=threshold, color=aerospace)
            ax.text(x=threshold, y=ax.get_ylim()[1],  s=f"Threshold {threshold}", ha="center", va="bottom", color=aerospace, fontsize=fs3)
            formatter = ScalarFormatter(useMathText=True)
            formatter.set_powerlimits((0, 0))
            ax.yaxis.set_major_formatter(formatter)
            ax.yaxis.get_offset_text().set_fontsize(fs3)

        for row in range(nrows):
            for col in range(ncols):
                if (col, row) not in occupied:
                    axes[row, col].axis("off")

    except (MemoryError, ValueError) as exc:
        print(f"Could not create the {histo_type} histogram grid: {exc}")
        plt.close('all')
        busyLabel.forget()
        busyBar.update()
        root.update_idletasks()
        return f"Histogram grid too large for {histo_fname} - skipped."        
    #save figure             
    histo_fig.savefig(folder/f"{Path(histo_fname).stem}.png")
    
    s = f"File saved: {Path(histo_fname).stem}.png"
    plt.close('all')
    
    busyLabel.forget()
    busyBar.update()
    root.update_idletasks()
    return s
    

