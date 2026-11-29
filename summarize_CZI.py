# -*- coding: utf-8 -*-
## summarize_CZI.py — script for summarizing and closeup generation of CZI files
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




import numpy as np
from skimage.morphology import remove_small_objects
from aicspylibczi import CziFile
#from skimage.color import separate_stains, rgb2gray
#from skimage.color.colorconv import hdx_from_rgb
import os
import platform
from pathlib import Path


import matplotlib.pyplot as plt

import pandas as pd

from datetime import datetime

import matplotlib as mpl

from matplotlib.ticker import MaxNLocator

from numpy.lib.stride_tricks import sliding_window_view
from matplotlib_scalebar.scalebar import ScaleBar
import matplotlib.patches as patches

import ALL_FUNC as AF


from tkinter.messagebox import showinfo, showwarning


mpl.rcParams['savefig.directory'] = '.'


global czi


bs = platform.system()


# ---------------------------------------------------------
# ---------------------------------------------------------
# Functions
# ---------------------------------------------------------
# ---------------------------------------------------------



def summarize_czi_xlsx(path, root, busyBar, busyLabel, busy_status_var):
    """
    function to summarize the percentage of DAB-positive pixels of all excel files into one single file. Tile exclusion optional
    :param path: path to excel files
    :param exclude tiles: excel file with excluded tiles (optional)
    """

    timestamp = datetime.now().strftime("%Y%m%d%H%M") ###yyyymmddhhmm
    date = datetime.now().strftime("%Y-%m-%d")
    
    busy_status_var.set('BUSY: summarizing data' )
    busyLabel.pack()
    busyBar.update()
    root.update_idletasks()
    
    rows = []
    
    oldpath = os.getcwd()
    os.chdir(path)
    
    
    #### get all czi-files:
    czi_files = []
    anal_files = []
    for f in os.listdir(path):
        if f.lower().endswith("_analysis.xlsx"):
            anal_files.append(f)
        if f.lower().endswith('.czi'):
            ###print(f)
            ff = Path(f)
            czi_files.append(ff.stem)

    
    czi_anal=[]
    for f in anal_files:
        for ff in czi_files:
            if f.startswith(ff):
                czi_anal.append(f)
                break

    if len(czi_anal) == 0:
        os.chdir(oldpath)
        busyLabel.forget()
        busyBar.update()
        root.update_idletasks()
        return -1
    
    
    for excel_filename in czi_anal:
        exclude_list = []
        ##### do this only for those files with reference to czi
            
            
        filename_raw = excel_filename.removesuffix("_analysis.xlsx")
        if "summary" in excel_filename:
            continue
        if excel_filename.startswith("~$"):
            continue
        ################df_info = df = pd.read_excel(excel_filename, sheet_name="Info")
        
        df_info = pd.read_excel(excel_filename, sheet_name="Info")
        
        df = pd.read_excel(excel_filename, sheet_name="Data")
       
        #exclude tiles (optional)
        excluded_tiles_file = filename_raw + "_excluded_tiles.xlsx"
        if excluded_tiles_file in os.listdir():
            df_exclude = pd.read_excel(excluded_tiles_file)
            exclude_list = df_exclude.iloc[:, 0].tolist()

            df = df[~df['Tilenumber'].isin(exclude_list)] #excludes rows if tile is in exclude_list
        else:
            
            excluded_tiles_file = "no file found"
        #calculate percentage
        if df["tissue positive pixels"].sum() > 0:
            dab_total_perc = round(df["DAB positive pixels"].sum()*100/df["tissue positive pixels"].sum(), 4) #dab positive area for all tiles
        else:
            dab_total_perc= "NA"
            
            
        #calculate percentage only for central tiles
        df_central = df.query("Tiletype == 'central tile'") #get only central tiles
        if df_central["tissue positive pixels"].sum() > 0:
            dab_central_perc = round(df_central["DAB positive pixels"].sum()*100/df_central["tissue positive pixels"].sum(), 4) #dab positive area for central tiles
        else:
            dab_central_perc= "NA" 
              
        

        
        row =({"Filename": df_info.loc[df_info["Name"] == "Filename", "Value"].iloc[0],
               "Software": df_info.loc[df_info["Name"] == "Software", "Value"].iloc[0],
               "Excel-filename": excel_filename,
               "Excluded tiles file": excluded_tiles_file,
               "Sample path for storage": df_info.loc[df_info["Name"] == "Sample path for storage", "Value"].iloc[0],
               "Scene": int(df_info.loc[df_info["Name"] == "Scene", "Value"].iloc[0]),
               "CZI-dimensions": df_info.loc[df_info["Name"] == "CZI-dimensions", "Value"].iloc[0],
               "CZI-dimension": df_info.loc[df_info["Name"] == "CZI-dimension", "Value"].iloc[0],
               "Tissue Threshold": df_info.loc[df_info["Name"] == "Tissue Threshold", "Value"].iloc[0],
               "DAB Threshold": df_info.loc[df_info["Name"] == "DAB Threshold", "Value"].iloc[0],
               "DAB OD Threshold": AF.info_value(df_info, "DAB OD Threshold"),
               "Scale factor (for whole analysis)": float(df_info.loc[df_info["Name"] == "Scale factor (for whole analysis)", "Value"].iloc[0]),
               "xmin": df_info.loc[df_info["Name"] == "xmin", "Value"].iloc[0],
               "xmax": df_info.loc[df_info["Name"] == "xmax", "Value"].iloc[0],
               "ymin": df_info.loc[df_info["Name"] == "ymin", "Value"].iloc[0],
               "ymax": df_info.loc[df_info["Name"] == "ymax", "Value"].iloc[0],
               "Analysis started": df_info.loc[df_info["Name"] == "Analysis started", "Value"].iloc[0],
               "Analysis finished": df_info.loc[df_info["Name"] == "Analysis finished", "Value"].iloc[0],
               "µm per pixel": df_info.loc[df_info["Name"] == "µm per pixel", "Value"].iloc[0],
               "Ignore black pixel": AF.info_value(df_info, "Ignore black pixel", False),
               "Tile size": df_info.loc[df_info["Name"] == "Tile size", "Value"].iloc[0],
               "Tile overlap for size filter": AF.info_value(df_info, "Tile overlap for size filter", 0),
               "Minimal tissue size": df_info.loc[df_info["Name"] == "Minimal tissue size (to exclude granular artifacts on edge tiles)", "Value"].iloc[0],
               "Minimal cell size": df_info.loc[df_info["Name"] == "Minimal cell size (to exclude artefacts too small to be considered a cell)", "Value"].iloc[0],
               "Ratio for edge tiles": df_info.loc[df_info["Name"] == "Ratio for edge tiles", "Value"].iloc[0],
               "Tissue positive pixels (all tiles, no exclusion)": df_info.loc[df_info["Name"] == "Tissue positive pixels (all tiles)", "Value"].iloc[0],
               "Tissue positive pixels (central tiles, no exclusion)": df_info.loc[df_info["Name"] == "Tissue positive pixels (central tiles)", "Value"].iloc[0],
               "DAB positive pixels (all tiles, no exclusion)": df_info.loc[df_info["Name"] == "DAB positive pixels (all tiles)", "Value"].iloc[0],
               "DAB positive pixels (central tiles, no exclusion)": df_info.loc[df_info["Name"] == "DAB positive pixels (central tiles)", "Value"].iloc[0],
               "Total tile DAB positive pixels (no exclusion) [%]": df_info.loc[df_info["Name"] == "% of DAB positive pixels (all tiles)", "Value"].iloc[0],
               "Central tile DAB positive pixels (no exclusion) [%]": df_info.loc[df_info["Name"] == "% of DAB positive pixels (central tiles)", "Value"].iloc[0],
               
               "Excluded tiles": ', '.join(map(str,exclude_list)),
               "DAB positive pixels (all tiles, with exclusion)": df["DAB positive pixels"].sum(),
               "tissue positive pixels (all tiles, with exclusion)": df["tissue positive pixels"].sum(),
               "DAB positive pixels (central tiles, with exclusion)": df_central["DAB positive pixels"].sum(),
               "tissue positive pixels (central tiles, with exclusion)": df_central["tissue positive pixels"].sum(),
               "Total tile DAB positive pixels (with exclusion) [%]": dab_total_perc,
               "Central tile DAB positive pixels (with exclusion) [%]": dab_central_perc
               })
        
        rows.append(row) 
        
    df = pd.DataFrame(rows)
    df.to_excel(f"{timestamp}_czi_summary.xlsx", index=False)
   
    mean_cols = ["Tissue positive pixels (all tiles, no exclusion)",
                 "Tissue positive pixels (central tiles, no exclusion)",
                 "DAB positive pixels (all tiles, no exclusion)",
                 "DAB positive pixels (central tiles, no exclusion)",
                 "Total tile DAB positive pixels (no exclusion) [%]",
                 "Central tile DAB positive pixels (no exclusion) [%]",
                 "DAB positive pixels (all tiles, with exclusion)",
                 "tissue positive pixels (all tiles, with exclusion)",
                 "DAB positive pixels (central tiles, with exclusion)",
                 "tissue positive pixels (central tiles, with exclusion)",
                 "Total tile DAB positive pixels (with exclusion) [%]",
                 "Central tile DAB positive pixels (with exclusion) [%]"]
    
    group_col = "Filename"
    agg = {c: "mean" for c in mean_cols}
    agg.update({c: "first" for c in df.columns if c not in [group_col] + mean_cols})
   
    df_comb_scene_mean = df.groupby(group_col, as_index=False).agg(agg)
   
    df_comb_scene_mean.to_excel(f"{timestamp}_czi_summary_mean_over_scenes.xlsx", index=False)
    os.chdir(oldpath)
    busyLabel.forget()
    busyBar.update()
    root.update_idletasks()
    
    return 0


def czi_closeup(path, root, busyBar, busyLabel, busy_status_var, selected_excel=None, w_closeup_factor=2, h_closeup_factor=2, 
                file_value="median", window_value="mean", top_left_tile=None,
                     tile_selection = "Central", ignore_exclude=True, scale_factor_whole = 0.1, scale_factor_closeup = 1,
                     scale_bar_whole_mm = 2, scale_bar_closeup_um = 200, ovl_col ='red', scalebar_col = 'black'):
    """
    generates figures with close up
    :param path: Path to excel-files and image files
    :param bbox: w_closeup_factor: factor to multiply with tile size to get width of close-up
    :param bbox: h_closeup_size: factor to multiply with tile size to get height of close-up
    :param file_value: choose which file should be selected (file with either median, max or min % of DAB-positive pixels)
    :param window_value: choose which window should be selected for close up (window with either median, max or min % of DAB-positive pixels)
    :param tile_selection: choose if only central ("Central") or all (None) tiles should be considered
    :param scale_factor_whole: factor for downscaling whole image
    :param scale_factor_closeup: factor for downscaling closeup
    :param scale_bar_whole_mm: length of scale bar for whole image (default is 2 mm)
    :param scale_bar_closeup_um: length of scale bar for closeup image (default is 200 µm)
    """
    
    oldpath = os.getcwd()
    os.chdir(path)
    date = datetime.now().strftime("%Y-%m-%d")
    busy_status_var.set('BUSY: preparing close-up figures' )
    busyLabel.pack()
    busyBar.update()
    root.update_idletasks()
    #get summary excel file
    excel_files = []
    for excel_filename in os.listdir(path):
        if excel_filename.endswith("czi_summary.xlsx"):
            excel_files.append(excel_filename)
            
    if len(excel_files) == 0:
        showwarning('Warning', 'no summary file found -- run summarize before')
        os.chdir(oldpath)
        busyLabel.forget()
        busyBar.update()
        root.update_idletasks()
        return -1
           
    if len(excel_files) > 1:
        
        showinfo('Note', f"Multiple summary files found, analysis will be performed with {excel_files[0]}") 
        
    summary_excel = excel_files[0]
        
    df = pd.read_excel(summary_excel)
    
    #get DAB positive pixels in % either for central tiles (default) or for all tiles
    if ignore_exclude == True:
        dab_perc_col = tile_selection + " tile DAB positive pixels (with exclusion) [%]"
    else:
        dab_perc_col = tile_selection + " tile DAB positive pixels (no exclusion) [%]"    
    
    
    if selected_excel == None:

        #get either median, max or min value
        if file_value == "median":      
            val = df[dab_perc_col].median()
        elif file_value == "max":
            val = df[dab_perc_col].max()
        elif file_value == "min":
            val = df[dab_perc_col].min()
           
        #get index of row with minimal distance to desired value
        idx = (df[dab_perc_col] - val).abs().idxmin()
    
        #get all relevant data of the respective image using the index
        image_file = df.loc[idx, "Filename"]
        
        val_image = df.loc[idx, dab_perc_col]
        
        scene_index = df.loc[idx, "Scene"]-1
        excel_file = df.loc[idx, "Excel-filename"]
        df_info = pd.read_excel(excel_file, sheet_name="Info")
        #get image ROI
        xmin = df.loc[idx, "xmin"]
        xmax = df.loc[idx, "xmax"]
        ymin = df.loc[idx, "ymin"]
        ymax = df.loc[idx, "ymax"]
        
        ignore_black = df.loc[idx, "Ignore black pixel"] if "Ignore black pixel" in df.columns else 0
        
        pixel_scaling = df.loc[idx, "µm per pixel"]  
       
        tile_size = df.loc[idx, "Tile size"]
        dab_threshold = df.loc[idx, "DAB Threshold"]
        tissue_threshold = df.loc[idx, "Tissue Threshold"]
         
    else:
        if not selected_excel.lower().endswith("_analysis.xlsx"):
            showwarning('Warning', 'No analysis.xlsx file selected!')
            os.chdir(oldpath)
            busyLabel.forget()
            busyBar.update()
            root.update_idletasks()
            return -1
        
        excel_file = selected_excel
        idx = df.index[df["Excel-filename"] == excel_file][0]
        df_info = pd.read_excel(excel_file, sheet_name="Info")
        
        val_image = df.loc[idx, dab_perc_col]
        val = val_image
        
        scene_index = df_info.loc[df_info["Name"] == "Scene", "Value"].iloc[0]-1
        image_file = excel_file.split("_sc")[0] + ".czi"
        
        xmin = df_info.loc[df_info["Name"] == "xmin", "Value"].iloc[0]
        xmax = df_info.loc[df_info["Name"] == "xmax", "Value"].iloc[0]
        ymin = df_info.loc[df_info["Name"] == "ymin", "Value"].iloc[0]
        ymax = df_info.loc[df_info["Name"] == "ymax", "Value"].iloc[0]

        ignore_black = bool(AF.info_value(df_info, "Ignore black pixel", False))
        
        pixel_scaling = df_info.loc[df_info["Name"] == "µm per pixel", "Value"].iloc[0]

        tile_size = df_info.loc[df_info["Name"] == "Tile size", "Value"].iloc[0]
        
        dab_threshold = df_info.loc[df_info["Name"] == "DAB Threshold", "Value"].iloc[0]
        tissue_threshold = df_info.loc[df_info["Name"] == "Tissue Threshold", "Value"].iloc[0]
        min_cell_size = df_info.loc[df_info["Name"] == "Minimal cell size (to exclude artefacts too small to be considered a cell)", "Value"].iloc[0]
        min_tissue_size = df_info.loc[df_info["Name"] == "Minimal tissue size (to exclude granular artifacts on edge tiles)", "Value"].iloc[0]
        file_value = val
        
    try:
        pixel_scaling = float(pixel_scaling)
    except (TypeError, ValueError):
        pixel_scaling = np.nan
    show_scalebars = np.isfinite(pixel_scaling)
    if not show_scalebars:
        showwarning('Warning', 'No µm-per-pixel in the analysis file - '
                               'scale bars would be wrong and are omitted.')
        pixel_scaling = 1.0      # placeholder, nothing is drawn with it
        
    showinfo('Note', f"Image '{image_file}' scene{scene_index+1} selected with {file_value} DAB positive pixels (= {val_image})")
   
    #verify that single excel file is present in folder:
    
    if excel_file in os.listdir():
        df_single = pd.read_excel(excel_file, sheet_name = "Data")
        df_single_info = pd.read_excel(excel_file, sheet_name="Info")
        min_cell_size = df_single_info.loc[df_single_info["Name"] == "Minimal cell size (to exclude artefacts too small to be considered a cell)", "Value"].iloc[0] 
        min_tissue_size = df_single_info.loc[df_single_info["Name"] == "Minimal tissue size (to exclude granular artifacts on edge tiles)", "Value"].iloc[0]
    else:
        showwarning('Warning', f"Single excel file {excel_file} not found. "
                               f"Please copy it into folder {path}")
        os.chdir(oldpath)
        busyLabel.forget()
        busyBar.update()
        root.update_idletasks()
        return -1
        
   
    #if only central tiles are to be considered, select only central tiles (if not, all tiles are selected)
    if tile_selection == "Central":
        df_single = df_single.query("Tiletype == 'central tile'")
    
    #check if closeup fits into image
    if w_closeup_factor*tile_size > xmax or h_closeup_factor*tile_size > ymax:
        showinfo('Note', f"Close-up region is bigger than image! Use w_closeup_factor < {xmax/tile_size} and h_closeup_factor < {ymax/tile_size}")
        
    excluded_list = []
    #check if excluded tiles file exists
    if ignore_exclude is True:
        exclude_file = excel_file.removesuffix("_analysis.xlsx")+"_excluded_tiles.xlsx"
        if exclude_file in os.listdir():
            excluded_df = pd.read_excel(exclude_file)
            excluded_list = excluded_df.iloc[:,0].tolist()
            showinfo('note', f"Excluded tiles file found: {exclude_file}. Tiles will be ignored for close-up.")
        else:
            
            showinfo('Note',f"no exclude file {exclude_file} found" )
            
    
    ##############################################################
    #identify closeup region
    if top_left_tile is not None:
        df_data = pd.read_excel(excel_file, sheet_name="Data")
        hit = df_data.loc[df_data["Tilenumber"] == top_left_tile]
        if hit.empty:
            showwarning('Warning', f'Tile {top_left_tile} not found in {excel_file}.')
            os.chdir(oldpath)
            busyLabel.forget()
            busyBar.update()
            root.update_idletasks()
            return -1
    
        # x-position is relative to the ROI, same convention as in the else branch
        top_left_x = int(xmin) + int(hit["x-position"].iloc[0])
        top_left_y = int(ymin) + int(hit["y-position"].iloc[0])
    
        # report the mean over the tiles the close-up actually spans,
        # so the subtitle means the same thing as in the automatic modes
        tsz = int(tile_size)
        tx0 = int(round(hit["x-position"].iloc[0] / tsz))
        ty0 = int(round(hit["y-position"].iloc[0] / tsz))
        tx = np.rint(df_data["x-position"] / tsz).astype(int)
        ty = np.rint(df_data["y-position"] / tsz).astype(int)
        in_window = (tx.between(tx0, tx0 + w_closeup_factor - 1) &
                     ty.between(ty0, ty0 + h_closeup_factor - 1))
        window_val = pd.to_numeric(df_data.loc[in_window, "% of DAB positive tissue"],
                                   errors="coerce").mean()
        window_value = f"tile{top_left_tile}"
    else:
        #generate 2D grid dataframe:
           
        df_single2 = df_single.copy()
        #convert tiles that are excluded to nan
        df_single2.loc[df_single2["Tilenumber"].isin(excluded_list), "% of DAB positive tissue"] = np.nan
        #make sure only complete tiles are considered
        df_single2 = df_single2[df_single2["Tile height used"] == df_single2["Tile size"]]
        df_single2 = df_single2[df_single2["Tile width used"] == df_single2["Tile size"]]
        
        #normalize x,y positions with tile size
    
        df_single2["tx"] = np.rint(df_single2["x-position"] / tile_size).astype(int)
        df_single2["ty"] = np.rint(df_single2["y-position"] / tile_size).astype(int)
    
    
        # generate a 2D dataframe: rows = ty, cols = tx
        grid_df = df_single2.pivot_table(index="ty", columns="tx", values="% of DAB positive tissue", aggfunc="mean")
        full_x = np.arange(grid_df.columns.min(), grid_df.columns.max() + 1)
        full_y = np.arange(grid_df.index.min(), grid_df.index.max() + 1)
        
        grid_df = grid_df.reindex(index=full_y, columns=full_x)
    
       
        grid = grid_df.to_numpy()
        #calculate the mean of the whole image, ignore NaN values
        global_mean = np.nanmean(grid)
    
        # Sliding windows as view: shape depends on closeup_factor
        windows = sliding_window_view(grid, (h_closeup_factor, w_closeup_factor))
    
        # calculate mean of all windows, ignore NaN values
        win_means = np.nanmean(windows, axis=(-1, -2))
    
        #consider only windows without nan values:
        valid = ~np.isnan(windows).any(axis=(-1, -2))
        win_means = np.where(valid, win_means, np.nan)
    
        # find window closest to mean of whole image by minimizing |window-mean - global-mean|
        diff = np.abs(win_means - global_mean)
        idx = np.nanargmin(diff)  # 1D index
        mean_y, mean_x = np.unravel_index(idx, diff.shape)  # top-left window index in grid
    
        # calculate window-max
        max_idx = np.nanargmax(win_means)  # 1D index
        max_y, max_x = np.unravel_index(max_idx, win_means.shape)  # top-left window index im Raster
       
        # calculate window-min
        min_idx = np.nanargmin(win_means)  # 1D index
        min_y, min_x = np.unravel_index(min_idx, win_means.shape)  # top-left window index im Raster
       
        closest_to_mean = {
            "global_mean": float(global_mean),
            "window_mean": float(win_means[mean_y, mean_x]),
            "abs_diff": float(diff[mean_y, mean_x]),
            "top_left_tile": (int(grid_df.index[mean_y]), int(grid_df.columns[mean_x])),  # (ty, tx)
            "bottom_right_tile": (
                int(grid_df.index[mean_y + h_closeup_factor - 1]),
                int(grid_df.columns[mean_x + w_closeup_factor - 1]),
            ),
            "top_left_pixel": (df_single2.loc[df_single2["tx"] == grid_df.columns[mean_x], "x-position"].iloc[0],
                               df_single2.loc[df_single2["ty"] == grid_df.index[mean_y], "y-position"].iloc[0]),
            "size_pixels": (int(w_closeup_factor * tile_size), int(h_closeup_factor * tile_size)),
        }
       
        maximum = {
            "global_mean": float(global_mean),
            "window_max": float(win_means[max_y, max_x]),
            "abs_diff": float(diff[max_y, max_x]),
            "top_left_tile": (int(grid_df.index[max_y]), int(grid_df.columns[max_x])),  # (ty, tx)
            "bottom_right_tile": (
                int(grid_df.index[max_y + h_closeup_factor - 1]),
                int(grid_df.columns[max_x + w_closeup_factor - 1]),
            ),
            "top_left_pixel": (df_single2.loc[df_single2["tx"] == grid_df.columns[max_x], "x-position"].iloc[0],
                               df_single2.loc[df_single2["ty"] == grid_df.index[max_y], "y-position"].iloc[0]),  # (x,y)
            "size_pixels": (int(w_closeup_factor * tile_size), int(h_closeup_factor * tile_size)),
        }
       
        minimum = {
            "global_mean": float(global_mean),
            "window_min": float(win_means[min_y, min_x]),
            "abs_diff": float(diff[min_y, min_x]),
            "top_left_tile": (int(grid_df.index[min_y]), int(grid_df.columns[min_x])),  # (ty, tx)
            "bottom_right_tile": (
                int(grid_df.index[min_y + h_closeup_factor - 1]),
                int(grid_df.columns[min_x + w_closeup_factor - 1]),
            ),
            "top_left_pixel": (df_single2.loc[df_single2["tx"] == grid_df.columns[min_x], "x-position"].iloc[0],
                               df_single2.loc[df_single2["ty"] == grid_df.index[min_y], "y-position"].iloc[0]),  # (x,y)
            "size_pixels": (int(w_closeup_factor * tile_size), int(h_closeup_factor * tile_size)),
        }
    
    
        #get top left x and y pixels depending on desired window value (mean, max or min)
        if  window_value == "mean":
            top_left_x = closest_to_mean["top_left_pixel"][0]
            top_left_y = closest_to_mean["top_left_pixel"][1]
            window_val = closest_to_mean["window_mean"]
        elif window_value == "max":
            top_left_x = maximum["top_left_pixel"][0]
            top_left_y = maximum["top_left_pixel"][1]
            window_val = maximum["window_max"]
        elif window_value == "min":
            top_left_x = minimum["top_left_pixel"][0]
            top_left_y = minimum["top_left_pixel"][1]
            window_val = minimum["window_min"]
    
        ### "x-position" is relative to ROI, transfer to original coordinates for better display
        top_left_x = xmin + top_left_x
        top_left_y = ymin + top_left_y

    closeup_width = tile_size*w_closeup_factor
    closeup_height = tile_size*h_closeup_factor
   
   
    ######################################
    #generate closeup

    #without the image nothing below can be computed - stop cleanly here
    if image_file not in os.listdir():
        os.chdir(oldpath)
        busyLabel.forget()
        root.update_idletasks()
        showinfo('Note', f"Image {image_file} scene{scene_index+1} not found. Please copy it into folder {path}", parent=root)
        return -1
    

     
    czi = CziFile(image_file)
    #load image with defined scene boundaries
    scene_boxes = czi.get_all_scene_bounding_boxes()
    #scene_index defines which scene is used
    bbox_scene = scene_boxes[scene_index]
    #get the original scene width and height
    scene_w, scene_h = bbox_scene.w, bbox_scene.h
   
    #adjust scene width and height if ROI has been applied
   
    if xmin == None:
        xmin = 0  
    if xmax == None:
        xmax = scene_w
    if ymin == None:
        ymin = 0  
    if ymax == None:
        ymax = scene_h
    scene_w_used = int(xmax-xmin)
    scene_h_used = int(ymax-ymin)
   
    # Objects that cross the border of the close-up must not be cut by the
    # size filter, so the region is read with an overlap and cropped back
    # afterwards - the same rule the tile analysis follows. AF.tile_pad
    # returns 0 unless the close-up is read at full resolution.
    pad = AF.tile_pad(min_cell_size, min_tissue_size, scale_factor_closeup)
    if pad == 0 and scale_factor_closeup != 1:
        showwarning('Warning',
            'Scale factor closeup is smaller than 1.\n\n'
            'Minimal cell size and minimal tissue size are defined in '
            'full-resolution pixels and are rescaled by the square of the '
            'downscaling factor. Because downscaling merges neighbouring '
            'objects and shifts their outlines, the resulting masks are an '
            'approximation of the masks the tile analysis produced. In '
            'addition, no overlap is read, so objects at the border of the '
            'close-up may be missing.\n\n'
            'Use scale factor closeup = 1 for figures that have to match '
            'the analysis.')
    # The minimum sizes are defined in full-resolution pixels. On a downscaled
    # close-up they have to shrink with the area. read_mosaic applies
    # scale_factor_closeup directly, so that is the real factor here.
    area_scale = scale_factor_closeup * scale_factor_closeup
    min_tissue_size_cu = max(1, round(min_tissue_size * area_scale))
    min_cell_size_cu   = max(1, round(min_cell_size   * area_scale))
    
    cx0 = bbox_scene.x + int(top_left_x)
    cy0 = bbox_scene.y + int(top_left_y)
    px0 = max(bbox_scene.x, cx0 - pad)
    py0 = max(bbox_scene.y, cy0 - pad)
    px1 = min(bbox_scene.x + bbox_scene.w, cx0 + int(closeup_width)  + pad)
    py1 = min(bbox_scene.y + bbox_scene.h, cy0 + int(closeup_height) + pad)
    off_x, off_y = cx0 - px0, cy0 - py0
    if pad:
        core = (slice(off_y, off_y + int(closeup_height)),
                slice(off_x, off_x + int(closeup_width)))
    else:
        core = (slice(None), slice(None))
    
    #define the tile box according to the coordinates of the closeup
    tile_bbox = (px0, py0, px1 - px0, py1 - py0)
   
    #read closeup
    closeup_rgb = czi.read_mosaic(
        scene=scene_index,
        region=tile_bbox,
        scale_factor=scale_factor_closeup,
        background_color=AF.CZI_BACKGROUND,
        C=0     # Channel, usually is "0" the RGB channel
    )
    # remove Z-dimension (there is usually only 1x Z)
    if closeup_rgb.ndim == 4 and closeup_rgb.shape[0] == 1:
        closeup_rgb = closeup_rgb[0]
    else:
        print("More than one Z-layer")
    # if alpha is present, remove alpha (usually not present in Zeiss files)
    if closeup_rgb.ndim == 3 and closeup_rgb.shape[-1] == 4:
        closeup_rgb = closeup_rgb[..., :3]
   
    #Zeiss Brightfield is usually in BGR => convert to RGB
    closeup_rgb = closeup_rgb[..., ::-1]   # BGR → RGB

    #turn black pixels white  (for background)
    if ignore_black == True:
        mask = (closeup_rgb[:, :, 0] <= 0) & (closeup_rgb[:, :, 1] <= 0) & (closeup_rgb[:, :, 2] <= 0)
        closeup_rgb[mask] = [255, 255, 255]

 
    # ---------------------------------------------------------
    # Generate Tissue Mask
    # ---------------------------------------------------------
   
    tissue_gray = np.mean(closeup_rgb, axis=-1, dtype=np.float32)
    
    if ignore_black == True:
        tissue_gray[tissue_gray == 0] = 255  
    

    #generate mask
    tissue_mask = tissue_gray <= tissue_threshold
    tissue_mask = remove_small_objects(tissue_mask, max_size=min_tissue_size_cu)

    # ---------------------------------------------------------
    # DAB mask
    # ---------------------------------------------------------

    # Colour deconvolution after Ruifrok & Johnston in the H-DAB basis:
    # third vector = H x DAB, orthogonal by construction.
    dab_od = AF.dab_od_channel(closeup_rgb)

    dab_mask = dab_od > AF.OD_FOR_GREY[int(round(dab_threshold))]
    dab_mask[tissue_mask == 0] = 0

    #remove small objects
    dab_mask = remove_small_objects(dab_mask, max_size=min_cell_size_cu)

    # -----------------------------------------------------
    # discard the overlap - everything below describes the close-up itself
    # -----------------------------------------------------
    closeup_rgb = closeup_rgb[core]
    tissue_mask = tissue_mask[core]
    dab_mask    = dab_mask[core]

    #overlay of tissue-mask with original image
    overlay_total = AF.make_overlay_uint8(
        rgb_uint8=closeup_rgb,
        mask_bool=tissue_mask,
        color=ovl_col,
        alpha=0.5
    )

    #overlay of DAB-Mask with original image
    overlay_dab = AF.make_overlay_uint8(
        rgb_uint8=closeup_rgb,
        mask_bool=dab_mask,
        color=ovl_col,
        alpha=0.5
    )
    if scale_factor_closeup == 1:
        closeup_height, closeup_width = closeup_rgb.shape[:2]

    ################################################
    #generate whole image

 
    czi = CziFile(image_file)
    #load image with defined scene boundaries
    scene_boxes = czi.get_all_scene_bounding_boxes()
    #scene_index defines which scene is used
    bbox_scene = scene_boxes[scene_index]
    #get the original scene width and height
    scene_w, scene_h = bbox_scene.w, bbox_scene.h
   
    #adjust scene width and height if ROI has been applied
   
    if xmin == None:
        xmin = 0  
    if xmax == None:
        xmax = scene_w
    if ymin == None:
        ymin = 0  
    if ymax == None:
        ymax = scene_h
    scene_w_used = int(xmax-xmin)
    scene_h_used = int(ymax-ymin)
   
    #define the tile box
    tile_bbox = (
        bbox_scene.x + xmin,
        bbox_scene.y + ymin,
        scene_w_used,
        scene_h_used
    )
   
    #read file
    whole_rgb = czi.read_mosaic(
        scene=scene_index,
        region=tile_bbox,
        scale_factor=scale_factor_whole,
        background_color=AF.CZI_BACKGROUND,
        C=0     # Channel, usually is "0" the RGB channel
    )
    # remove Z-dimension (there is usually only 1x Z)
    if whole_rgb.ndim == 4 and whole_rgb.shape[0] == 1:
        whole_rgb = whole_rgb[0]
    else:
        print("More than one Z-layer")
    # if alpha is present, remove alpha (usually not present in Zeiss files)
    if whole_rgb.ndim == 3 and whole_rgb.shape[-1] == 4:
        whole_rgb = whole_rgb[..., :3]
   
    #Zeiss Brightfield is usually in BGR => convert to RGB
    whole_rgb = whole_rgb[..., ::-1]   # BGR → RGB
   
    #turn black pixels white  (for background)
    if ignore_black == True:
        mask = (whole_rgb[:, :, 0] <= 0) & (whole_rgb[:, :, 1] <= 0) & (whole_rgb[:, :, 2] <= 0)
        whole_rgb[mask] = [255, 255, 255]
       
    #get x, y coordinates of the original size:
    h_down, w_down = whole_rgb.shape[:2]

   
   
   
    pixel_scaling_mm = pixel_scaling/1000

    ######################################
    ######### Generate images ############
    ######################################
    

    
    whole_w = 5
    whole_h = 5.5*h_down/w_down
    comp_w = 1.1*whole_w + w_closeup_factor*3.3
    

    
    #define scalebars
    scalebar_whole = ScaleBar(
        pixel_scaling_mm,
        units="mm",
        fixed_value=scale_bar_whole_mm,
        location="lower left",
        width_fraction=0.015,
        color=scalebar_col
    )

    scalebar_whole.box_alpha = 0.0
    
    scalebar_closeup = ScaleBar(
        pixel_scaling,
        units="µm",
        fixed_value=scale_bar_closeup_um,
        location="lower left",
        width_fraction=0.015,
        color=scalebar_col
    )

    scalebar_closeup.box_alpha = 0.0
   
   
    #generate combined image
    plt.close()
    
    fig, ax = plt.subplots(1, 4, figsize=(comp_w,whole_h), dpi=300, gridspec_kw={"width_ratios": [1.5, 1, 1, 1]}, constrained_layout=True)
    
    
    if selected_excel == None:
        title = (f"Representative image with {file_value} percentage of DAB-positive pixels " f"({round(val_image, 2)}%)")
        subtitle = (f"{image_file}, scene {scene_index+1}\n" f"Close-up with {window_value} percentage of DAB-positive pixels "f"({round(window_val, 2)}%)")
    else:
        title = (f"Image with {round(val_image, 2)}% of DAB-positive pixels")
        subtitle = (f"{image_file}, scene {scene_index+1}\n" f"Close-up with {window_value} percentage of DAB-positive pixels "f"({round(window_val, 2)}%)")
    
    fig.suptitle(title + "\n" + subtitle, fontsize=13, fontweight="bold")
    
    ax[0].imshow(whole_rgb, extent=(xmin, xmax, ymax, ymin))  
    ax[0].set_title("Whole image", fontsize=11)    
    ax[0].set_xlabel("x (original pixel)", fontweight="bold")
    ax[0].set_ylabel("y (original pixel)", fontweight="bold")
    
    rect = patches.Rectangle(
        (top_left_x, top_left_y),
        closeup_width,
        closeup_height,
        linewidth=1,
        edgecolor=scalebar_col,
        facecolor='none'
    )
    
    ax[0].add_patch(rect)
    if show_scalebars:
        ax[0].add_artist(scalebar_whole)    
    ax[0].xaxis.set_major_locator(MaxNLocator(nbins=4))
    
    ax[1].imshow(closeup_rgb, extent = (top_left_x, top_left_x+closeup_width, top_left_y+closeup_height, top_left_y))    
    ax[1].set_title("Close-up", fontsize=10)   
    if show_scalebars:
        ax[1].add_artist(scalebar_closeup)    
    ax[1].xaxis.set_major_locator(MaxNLocator(nbins=w_closeup_factor))
    
    ax[2].imshow(overlay_dab, extent = (top_left_x, top_left_x+closeup_width, top_left_y+closeup_height, top_left_y))       
    ax[2].set_title(f"DAB Mask Overlay\nThreshold: {dab_threshold}", fontsize=10)
    ax[2].xaxis.set_major_locator(MaxNLocator(nbins=w_closeup_factor))
    

    ax[3].imshow(overlay_total, extent = (top_left_x, top_left_x+closeup_width, top_left_y+closeup_height, top_left_y))    
    ax[3].set_title(f"Tissue Mask Overlay\nThreshold: {tissue_threshold}", fontsize=10)    
    ax[3].xaxis.set_major_locator(MaxNLocator(nbins=w_closeup_factor))
    
    for a in ax:
        a.tick_params(labelsize=8)
    
    plt.close()
   
    ######################################
    #generate whole image alone, no title
    #define scalebars
    scalebar_whole = ScaleBar(
        pixel_scaling_mm,
        units="mm",
        fixed_value=scale_bar_whole_mm,
        location="lower left",
        width_fraction=0.015,
        color=scalebar_col
    )
    scalebar_whole.label_formatter = lambda x, y:''
    scalebar_whole.box_alpha = 0.0
   
    whole, ax = plt.subplots(figsize = (whole_w,whole_h),
                           dpi=300)    
    ax.set_position([0, 0, 1, 1])
    ax.imshow(whole_rgb,
                 extent=(xmin, xmax, ymax, ymin))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    rect = patches.Rectangle(
        (top_left_x, top_left_y), closeup_width, closeup_height,
        linewidth=1,
        edgecolor=scalebar_col,
        facecolor='none'
    )
    ax.add_patch(rect)
    ax.set_title('', fontsize=14)
    if show_scalebars:
        ax.add_artist(scalebar_whole)
    plt.close()

    ######################################
    #generate whole image alone, no title, no scale_bar
    whole_noscale, ax = plt.subplots(figsize = (whole_w,whole_h),
                           dpi=300)  
    ax.set_position([0, 0, 1, 1])
    ax.imshow(whole_rgb,
                 extent=(xmin, xmax, ymax, ymin))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    rect = patches.Rectangle(
        (top_left_x, top_left_y), closeup_width, closeup_height,
        linewidth=1,
        edgecolor=scalebar_col,
        facecolor='none'
    )
    ax.add_patch(rect)
    ax.set_title('', fontsize=14)
    plt.close()
 
    ######################################
    #generate whole image alone, no title, no rectangle
    #define scalebars
    scalebar_whole = ScaleBar(
        pixel_scaling_mm,
        units="mm",
        fixed_value=scale_bar_whole_mm,
        location="lower left",
        width_fraction=0.015,
        color=scalebar_col
    )
    #scalebar_whole.label_formatter = lambda x, y:''
    scalebar_whole.box_alpha = 0.0
   
   
    whole_norect, ax = plt.subplots(figsize = (whole_w,whole_h),
                           dpi=300)    
    ax.set_position([0, 0, 1, 1])
    ax.imshow(whole_rgb,
                 extent=(xmin, xmax, ymax, ymin))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title('', fontsize=14)
    if show_scalebars:
        ax.add_artist(scalebar_whole)
    plt.close()
 
    ######################################
    #generate whole image alone, no title, no rectangle, no scalebar

    whole_norect_noscale, ax = plt.subplots(figsize = (whole_w,whole_h),
                           dpi=300)  
    ax.set_position([0, 0, 1, 1])
    ax.imshow(whole_rgb,
                 extent=(xmin, xmax, ymax, ymin))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title('', fontsize=14)
    plt.close()


    ######################################
    #generate closeup image alone, no title
    #define scalebars

    scalebar_closeup = ScaleBar(
        pixel_scaling,
        units="µm",
        fixed_value=scale_bar_closeup_um,
        location="lower left",
        width_fraction=0.015,
        color=scalebar_col
    )
    scalebar_closeup.label_formatter = lambda x, y:''
    scalebar_closeup.box_alpha = 0.0
   
    closeup, ax = plt.subplots(figsize = (8,8),
                           dpi=300)  
    ax.set_position([0, 0, 1, 1])
    ax.imshow(closeup_rgb, extent = (top_left_x, top_left_x+closeup_width, top_left_y+closeup_height, top_left_y))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title('', fontsize=14)
    if show_scalebars:
        ax.add_artist(scalebar_closeup)
    plt.close()

    ######################################
    #generate closeup image alone, no title, no scalebar

    closeup_noscale, ax = plt.subplots(figsize = (8,8),
                           dpi=300)    
    ax.set_position([0, 0, 1, 1])
    ax.imshow(closeup_rgb, extent = (top_left_x, top_left_x+closeup_width, top_left_y+closeup_height, top_left_y))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title('', fontsize=14)
    plt.close()
   
    ######################################
    #generate dab overlay image alone, no title, no scalebar


    dab_overlay, ax = plt.subplots(figsize = (8,8),
                           dpi=300)  
    ax.set_position([0, 0, 1, 1])
    ax.imshow(overlay_dab, extent = (top_left_x, top_left_x+closeup_width, top_left_y+closeup_height, top_left_y))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title('', fontsize=14)
    plt.close()
   
    ######################################
    #generate tissue overlay image alone, no title, no scalebar


    tissue_overlay, ax = plt.subplots(figsize = (8,8),
                           dpi=300)    
    ax.set_position([0, 0, 1, 1])
    ax.imshow(overlay_total, extent = (top_left_x, top_left_x+closeup_width, top_left_y+closeup_height, top_left_y))  
   
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title('', fontsize=14)
    plt.close()    
    plt.close('all')

#######################################################################################################################
    #generate folder for saving figures
    current_dir = Path.cwd()
    figure_path =f"{date}_{Path(image_file).stem}_sc{scene_index+1}_{file_value}_{window_value}"  
    base_dir = current_dir
    if figure_path in os.listdir():
        i=1
        while figure_path in os.listdir():
            figure_path = f"{date}_{Path(image_file).stem}_sc{scene_index+1}_{file_value}_{window_value}_{i}"
            i=i+1
    outdir = base_dir / figure_path
         
    outdir = Path(figure_path)
    outdir.mkdir(parents=True)   
     
    os.chdir(outdir)
#########################################################################################################################
    #save figures
    try:
        fig.savefig(f"sc{scene_index+1}_overview.png", dpi=300, bbox_inches="tight", pad_inches=0)
        whole.savefig(f"sc{scene_index+1}_whole.png", dpi=300, bbox_inches="tight", pad_inches=0)
        whole_noscale.savefig(f"sc{scene_index+1}_whole_noscale.png", dpi=300, bbox_inches="tight", pad_inches=0)  
        whole_norect.savefig(f"sc{scene_index+1}_whole_norect.png", dpi=300, bbox_inches="tight", pad_inches=0)   
        whole_norect_noscale.savefig(f"sc{scene_index+1}_whole_norect_noscale.png", dpi=300, bbox_inches="tight", pad_inches=0)  
        closeup.savefig(f"sc{scene_index+1}_closeup.png", dpi=300, bbox_inches="tight", pad_inches=0)  
        closeup_noscale.savefig(f"sc{scene_index+1}_closeup_noscale.png", dpi=300, bbox_inches="tight", pad_inches=0)  
        dab_overlay.savefig(f"sc{scene_index+1}_dab_overlay.png", dpi=300, bbox_inches="tight", pad_inches=0) 
        tissue_overlay.savefig(f"sc{scene_index+1}_tissue_overlay.png", dpi=300, bbox_inches="tight", pad_inches=0)
       
        sf = f'files generated in {Path(figure_path)}: \n' + "overview.png\n" + \
            "whole.png\n" + \
            "whole_noscale.png\n" +\
            "whole_norect.png\n"  +\
            "whole_norect_noscale.png \n" + \
            "closeup.png \n"+ \
            "closeup_noscale.png\n" +\
            "dab_overlay.png \n" +\
            "tissue_overlay.png"
        showinfo('Note', sf)
        
    finally:
        os.chdir(oldpath)

    busyLabel.forget()
    busyBar.update()
    root.update_idletasks()
    return 0
