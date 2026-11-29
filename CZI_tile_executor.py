# -*- coding: utf-8 -*-
## CZI_tile_executor.py — multiprocessing script for tile analysis of CZI image files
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

from aicspylibczi import CziFile



import os
import platform
from pathlib import Path
import sys


import matplotlib.pyplot as plt

import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import datetime
import time

from matplotlib.ticker import ScalarFormatter

import matplotlib as mpl

from matplotlib.ticker import MaxNLocator

#from tkinter.messagebox import showinfo



import ALL_FUNC as AF
### from ALL_FUNC import update_progress



mpl.rcParams['savefig.directory'] = '.'

global czi

from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp

from CZI_worker import (
    process_tile_parallel_worker,
    init_worker,
)



#colors
midnight = '#072643'
methylene = '#64ade1'
aerospace = '#d54828'
apricot = '#f19c77'


bs = platform.system()


# ---------------------------------------------------------
# ---------------------------------------------------------
# Functions
# ---------------------------------------------------------
# ---------------------------------------------------------




#Load CZI tiles
#
def load_czi_tile(czi, bbox, scale_factor=0.01, scene_index=0):
    """
    loads Zeiss image files in mosaic format
    :param czi: czi-file
    :param bbox: bounding box (= region within the image that gets loaded)
    :param scale_factor: factor for downscaling
    :param scene_index: selects the scene of the image. most images have 2 scenes, because there are 2 tissues placed on one microscope slide
    Areas no sub-block covers are filled with AF.CZI_BACKGROUND - see there
    why this must not be left to libCZI's default.
    """
    #load the file as a mosaic
    img = czi.read_mosaic(
        scene=scene_index,
        region=bbox,
        scale_factor=scale_factor,
        background_color=AF.CZI_BACKGROUND,
        C=0     # Channel, usually is "0" the RGB channel
    )
    # remove Z-dimension (there is usually only 1x Z)
    if img.ndim == 4 and img.shape[0] == 1:
        img = img[0]
    else:
        print("More than one Z-layer")
    # if alpha is present, remove alpha (usually not present in Zeiss files)
    if img.ndim == 3 and img.shape[-1] == 4:
        img = img[..., :3]


    #Zeiss Brightfield is usually in BGR => convert to RGB
    img = img[..., ::-1]   # BGR → RGB
    return img


# ---------------------------------------------------------
# Draw border of tile images
# ---------------------------------------------------------
def add_border(img, color=(0, 0, 0), thickness=1):
    """
    Draws boarders around tile images for better display
    :param img: NumPy-Array (RGB or BGR)
    :param color: grid color
    :param thickness: border thickness
    """


    img2 = Image.fromarray(img)
    draw = ImageDraw.Draw(img2)


    height, width = img.shape[:2]
    
    draw.rectangle([(0, 0), (width-1, height-1)], outline=color, width=1)


    img = np.array(img2)
    return img



# =========================================================
# HELPER
# =========================================================
# def make_overlay_uint8(rgb_uint8, mask_bool, color=(255, 0, 0), alpha=0.8):
#     out = rgb_uint8.astype(np.float32).copy()
#     color_arr = np.array(color, dtype=np.float32)
#     out[mask_bool] = alpha * color_arr + (1 - alpha) * out[mask_bool]
#     return np.clip(out, 0, 255).astype(np.uint8)

def draw_tile_number_on_rgb(win_os, rgb_reduced, tile_id, tile_type, figure_scale,
                            height_fraction=0.4, width_fraction=0.8):
    """
    Add tile number to reduced RGB tile.
    The font size follows the size of the tile image, so it stays proportional
    for any tile_size. figure_scale is kept for signature compatibility.
    """
    grid_rgb_reduced = add_border(rgb_reduced)

    img = Image.fromarray(grid_rgb_reduced)
    draw = ImageDraw.Draw(img)
    text = str(tile_id)
    img_width, img_height = img.size

    def _load(size):
        if win_os:
            try:
                return ImageFont.truetype("arial.ttf", size)
            except Exception:
                pass
        else:
            try:
                return ImageFont.truetype(
                    "/System/Library/Fonts/Supplemental/Arial.ttf", size)
            except Exception:
                pass
        try:
            return ImageFont.load_default(size=size)   # Pillow >= 10.1
        except TypeError:
            return ImageFont.load_default()

    font_size = max(6, int(round(min(img_width, img_height) * height_fraction)))
    font = _load(font_size)

    # shrink further if the number is wider than the tile (3+ digits)
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    if text_width > img_width * width_fraction and text_width > 0:
        font_size = max(6, int(font_size * img_width * width_fraction / text_width))
        font = _load(font_size)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    if tile_type == "edge tile":
        color = (212, 73, 40)
    else:
        color = (10, 10, 10)

    center_x = (img_width - text_width) // 2 - bbox[0]
    center_y = int((img_height - text_height) * 0.85 // 2) - bbox[1]

    draw.text((center_x, center_y), text, fill=color, font=font)

    return np.array(img)


# =========================================================
# MAIN FUNCTION
# =========================================================
def tile_analysis_parallel(win_os,
                           sample_path,
                           file,
                           root,
                           pb,
                           label,
                           status_var,
                           all_loop = True,
                           dab_threshold = 190, 
                           tissue_threshold = 185, 
                           scale_factor = 1, 
                           scene_index=0, 
                           figure_scale=0.2,
                           tile_size=2000, 
                           min_cell_size=300, 
                           min_tissue_size =50, 
                           edge_ratio=0.05, 
                           lim_factor = 0.001, 
                           xmin=None, xmax=None, ymin=None, ymax=None, 
                           save_indiv_fig=False,
                           ignore_black = False,
                           edge_def = "corner",
                           max_workers=4,
                           progress_callback = None,
                           ovl_col = 'red',
                           software='NA'):
    """
    high-resolution tile-analysis of the image
    :param file: file to be processed
    :param dab_threshold: threshold for discriminating DAB positive vs negative pixels
    :param tissue_threshold: threshold for discriminating between background and tissues. Otsu threshold may be a good choice here
    :param scene_w_factor: cropping factor to reduce the width of the scene (optional)
    :param scene_w_factor: cropping factor to reduce the height of the scene (optional)
    :param scale_factor: scaling factor to downscale the image
    :param scene_index: selects the scene of the image. most images have 2 scenes, because there are 2 tissues placed on one microscope slide
    :param figure_scale: factor for downscaling the final overview images
    :param tile_size: dimensions of the tiles, in which the image will be separated (in pixel)
    :param min_cell_size: minimal size (in pixel) for objects to be considered as "cells". If smaller, pixels are likely due to artefacts or background and will be removed within DAB-mask generation
    :param min_tissue_size: minimal size (in pixel) for objects to be considered as "tissue". If smaller, pixels are likely due to artefacts or background and will be removed within tissue-mask generation
    :param edge_ratio: ratio of tile size that is used to distinguish edge tiles
    :param lim_factor: limit factor to distinguish edge tiles
    """
       
    """
    define filename, threshold for dab and tissue, factors to reduce the scene width and height (optional),
    scaling factor for the whole analysis, scene index and tile size, scaling factor for the final overview image
    path to excel file for tile exclusion and minimal cell size to remove small artefacts in DAB mask
    """


    """
    Parallel high-resolution tile-analysis of the image.
    """
    
    starttime = datetime.datetime.now()
    st_time = time.perf_counter()
    czi = CziFile(file)
    dims = czi.dims
    size = czi.size
    dims_shape =czi.get_dims_shape()
    mosaic = czi.is_mosaic()
    
    
    file_list = []
    fig = None
    sum_histo_fig = None
    info_dict = {}
    rows = []
    
    pp = Path(file) 
    im_file = pp.name   ### local name o the image file with its extension


    #get scaling
    meta_root = czi.meta  # is already an XML-element


    pixel_scaling = None
    
    try:
        scaling = {}
        for dist in meta_root.findall(".//Scaling/Items/Distance"):
            axis = dist.attrib.get("Id")
            value = float(dist.find("Value").text)
            scaling[axis] = value * 1e6  # meter → µm
    
        pixel_scaling = scaling['X']
    
    except (AttributeError, TypeError, ValueError, KeyError):
    
        try:
            # --- Fallback for alternative structure in czi file ---
            value = meta_root.find(".//Scaling/Items/Distance[@Id='X']/Value")
            if value is not None:
                pixel_scaling = float(value.text) * 1e6
    
        except (AttributeError, TypeError, ValueError):
            pixel_scaling = None
    
    #load image with defined scene boundaries
    #adjust scene_w_factor and scene_h_factor if you want to select only a part of the scene
    scene_boxes = czi.get_all_scene_bounding_boxes()
    #scene_index defines which scene is used
    
    #scene_list = []
    #if not all_loop:
    #    scene_list.append(scene_index)
    #else:
    #    for x in scene_boxes.keys():
    #        scene_list.append(x)
    #        
    if scene_index not in scene_boxes:
        print(f"WARNING: {im_file}: scene {scene_index+1} does not exist "
              f"(file has {len(scene_boxes)} scene(s))", flush=True)
        return None, None, [], {}, []
    bbox_scene = scene_boxes[scene_index]


    #get the scene width and height
    scene_w, scene_h = bbox_scene.w, bbox_scene.h
    #adjust scene width and height (optional)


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

    tile_bbox = (
        bbox_scene.x + xmin,
        bbox_scene.y + ymin,
        scene_w_used,
        scene_h_used
    )

    ###print(f"{im_file} scene {scene_index+1} - scene size: {scene_w} x {scene_h}, scene size used: {scene_w_used} x {scene_h_used}")


    # generate tile-grid within the actually used scene dimensions
    x_tiles = list(range(0, scene_w_used, tile_size))
    y_tiles = list(range(0, scene_h_used, tile_size))
    
    #fallback for large images:
    total_pixel = scene_w_used*scene_h_used
    if total_pixel*figure_scale > 2E9*0.2:
        figure_scale_new = round(2E9*0.2/total_pixel, 2)
        #verify that tiles don't get too small:
        if tile_size*scale_factor*figure_scale_new > 4:
            figure_scale = figure_scale_new

    
    # initialize mosaic figures

    scale = figure_scale*scale_factor
    h_scaled = max(1, int(round(scene_h_used*scale)))
    w_scaled = max(1, int(round(scene_w_used*scale)))
    
    mosaic_rgb = np.zeros((h_scaled, w_scaled, 3), dtype=np.uint8)
    mosaic_tissue_mask = np.zeros((h_scaled, w_scaled), dtype=bool)
    mosaic_dab_mask = np.zeros((h_scaled, w_scaled), dtype=bool)
    mosaic_grid_rgb = np.zeros((h_scaled, w_scaled,  3), dtype=np.uint8)

    ###print("scale =", scale)
    ###print("mosaic shape =", mosaic_rgb.shape)
    
    # ---------------------------------------------------------
    # Output containers
    # ---------------------------------------------------------
    rows = []
    hist_tissue_total = []
    hist_dab_total = []
    sum_hist_tissue_central = np.zeros(256).astype(np.int64)
    sum_hist_tissue_all = np.zeros(256).astype(np.int64)
    sum_hist_dab_central = np.zeros(256).astype(np.int64)
    sum_hist_dab_all = np.zeros(256).astype(np.int64)
    central_tile_count = 0
    coord_empty = []
    edge_tiles = []
    skipped_tiles = []


    # ---------------------------------------------------------
    # Build task list and fill with tile information
    # ---------------------------------------------------------
    tasks = []
    tile_id = 0
    cfg = {
        "file": file,
        "scene_index": scene_index,
        "win_os": win_os,
        "xmin": xmin,
        "xmax": xmax,
        "ymin": ymin,
        "ymax": ymax,
        "tile_size": tile_size,
        "edge_ratio": edge_ratio, 
        "lim_factor": lim_factor, 
        "tile_id": tile_id,

        "dab_threshold": dab_threshold,
        "tissue_threshold": tissue_threshold,
        "scale_factor": scale_factor,
        "figure_scale": figure_scale,
        "min_cell_size": min_cell_size,
        "min_tissue_size": min_tissue_size,
        "edge_def": edge_def,
        "ignore_black": ignore_black,
        "pad": AF.tile_pad(min_cell_size, min_tissue_size, scale_factor),
        "scene_x": bbox_scene.x,
        "scene_y": bbox_scene.y,
        "scene_w": scene_w,
        "scene_h": scene_h
    }

    for y_pos, y in enumerate(y_tiles, start=1):
        for x_pos, x in enumerate(x_tiles, start=1):
            tile_id += 1

            w_tile = min(tile_size, scene_w_used - x)
            h_tile = min(tile_size, scene_h_used - y)
   
            tile_bbox = (
                bbox_scene.x+xmin + x,
                bbox_scene.y+ymin + y,
                w_tile,
                h_tile
            )

            tasks.append({

                "x": x,
                "y": y,

                "tile_id": tile_id,
                "w_tile": w_tile,
                "h_tile": h_tile,
                "tile_bbox": tile_bbox
            })
   
    len_y = len(y_tiles)
    len_x = len(x_tiles)
    all_tiles = len_y * len_x

    
    # ---------------------------------------------------------
    # Parallel tile processing
    # ---------------------------------------------------------
    results = []

    with ProcessPoolExecutor(
            max_workers=max_workers,
            initializer=init_worker,
            initargs=(cfg,)) as executor:
        futures = [executor.submit(process_tile_parallel_worker, task) for task in tasks]
        
        completed = 0
        for fut in as_completed(futures):
            results.append(fut.result())
            completed += 1
            print(f"PROGRESS:{completed}:{len(futures)}", flush=True)
            
            

                

    # sort by tile id for reproducible order
    results = sorted(results, key=lambda r: r["tile_id"])
    

    # ---------------------------------------------------------
    # Merge results in main process
    # ---------------------------------------------------------
    for res in results:
        x = res["x"]
        y = res["y"]
        tile_id = res["tile_id"]

        if not res["success"]:
            skipped_tiles.append((tile_id, x, y, res.get("error", "unknown error")))
            print(f"Error processing tile {tile_id} at x={x}, y={y}") 
            continue

        if res["empty"]:
            coord_empty.append((x, y))
            continue

        # Hist containers
        hist_tissue_total.append((res["hist_tissue"], res["bins_tissue"], (x, y, tile_id)))
        hist_dab_total.append((res["hist_dab"], res["bins_dab"], (x, y, tile_id)))

        if res["tile_type"] == "edge tile":
            edge_tiles.append(tile_id)
        else:
            central_tile_count += 1
            sum_hist_tissue_central += res["hist_tissue"]
            sum_hist_dab_central += res["hist_dab"]
        sum_hist_tissue_all += res["hist_tissue"]
        sum_hist_dab_all += res["hist_dab"]
        rows.append(res["row"])

        # # Mosaic placement
        # x0 = int(x * figure_scale)
        # y0 = int(y * figure_scale)
        # x1 = x0 + res["rgb_reduced"].shape[1]
        # y1 = y0 + res["rgb_reduced"].shape[0]

        # mosaic_rgb[y0:y1, x0:x1] = res["rgb_reduced"]
        # mosaic_grid_rgb[y0:y1, x0:x1] = res["grid_rgb_reduced"]
        # mosaic_tissue_mask[y0:y1, x0:x1] = res["tissue_mask_reduced"]
        # mosaic_dab_mask[y0:y1, x0:x1] = res["dab_mask_reduced"]

        # Mosaic placement

        def paste_tile(mosaic, tile, x, y, scale):
            y0 = int(round(y * scale))
            x0 = int(round(x * scale))
            H, W = mosaic.shape[:2]
            if x0 >= W or y0 >= H:
                return
            h, w = tile.shape[:2]
            h = min(h, H - y0)
            w = min(w, W - x0)
            mosaic[y0:y0+h, x0:x0+w] = tile[:h, :w]

        paste_tile(mosaic_rgb, res["rgb_reduced"], x, y, scale)
        paste_tile(mosaic_grid_rgb, res["grid_rgb_reduced"], x, y, scale)
        paste_tile(mosaic_tissue_mask, res["tissue_mask_reduced"], x, y, scale)
        paste_tile(mosaic_dab_mask, res["dab_mask_reduced"], x, y, scale)
    
    #generate dataframe
    if len(rows) == 0: 
        print(f"WARNING: {im_file}, scene {scene_index+1}: no usable tile - scene skipped", flush=True)
        plt.close('all'); 
        return None, None, [], {}, []
    df_samples = pd.DataFrame(rows)
    

    # ---------------------------------------------------------
    # Overlays
    # ---------------------------------------------------------
    mosaic_dab_overlay = AF.make_overlay_uint8(
        rgb_uint8=mosaic_grid_rgb,
        mask_bool=mosaic_dab_mask,
        color= ovl_col, ###(255, 0, 0),
        alpha=0.5
    )

    mosaic_tissue_overlay = AF.make_overlay_uint8(
        rgb_uint8=mosaic_grid_rgb,
        mask_bool=mosaic_tissue_mask,
        color=ovl_col, ###(255, 0, 0),
        alpha=0.5
    )

   
    #########################
    ###### generate images ######
    #########################

 
    formatter = ScalarFormatter(useMathText=True)
    formatter.set_powerlimits((0, 0))  # forces scientific y-axis
 
    # overview figure
    #adjust x, y coordinates to original size:
    h_down, w_down = mosaic_grid_rgb.shape[:2]
    W_ori = w_down / figure_scale
    H_ori = h_down / figure_scale
    
    #adjust image size

    img_height = max(4,int((ymax-ymin)*0.7/2000))
    img_width = max(5,int((xmax-xmin)/2000))
    
    sup_title_fontsize = int(img_height*1.5)
    title_fontsize = int(img_height*1.3)
    label_fontsize = int(img_height*1.0)
    scene_index_file = int(scene_index+1) 
    n_xlabels = max(2, 5*(xmax-xmin)/(ymax-ymin))    
    
    
    plt.close()
    fig, ax = plt.subplots(2, 3, figsize = (img_width, img_height), dpi=300, constrained_layout=True)    
    ax[0,0].imshow(mosaic_rgb, extent=(xmin, xmax, ymax, ymin))
    ax[0,0].set_title("RGB", fontsize=title_fontsize)
    ax[0,0].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,0].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,0].tick_params(axis='both', labelsize=label_fontsize)
    ax[0,0].set_box_aspect(scene_h_used / scene_w_used)
    ax[0,0].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))
    
    ax[0,1].imshow(mosaic_tissue_mask, extent=(xmin, xmax, ymax, ymin), cmap="gray")
    ax[0,1].set_title("Tissue Mask", fontsize=title_fontsize)
    ax[0,1].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,1].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,1].tick_params(axis='both', labelsize=label_fontsize)
    ax[0,1].set_box_aspect(scene_h_used / scene_w_used)
    ax[0,1].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))

    ax[0,2,].imshow(mosaic_tissue_overlay, extent=(xmin, xmax, ymax, ymin))
    ax[0,2].set_title("Tissue Overlay", fontsize=title_fontsize)
    ax[0,2].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,2].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold") 
    ax[0,2].tick_params(axis='both', labelsize=label_fontsize)
    ax[0,2].set_box_aspect(scene_h_used / scene_w_used)
    ax[0,2].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))

    ax[1,0].imshow(mosaic_grid_rgb, extent=(xmin, xmax, ymax, ymin))
    ax[1,0].set_title("grid RGB", fontsize=title_fontsize)
    ax[1,0].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,0].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,0].tick_params(axis='both', labelsize=label_fontsize)
    ax[1,0].set_box_aspect(scene_h_used / scene_w_used)
    ax[1,0].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))
    
    ax[1,1].imshow(mosaic_dab_mask, extent=(xmin, xmax, ymax, ymin), cmap="gray")
    ax[1,1].set_title("DAB Mask", fontsize=title_fontsize)
    ax[1,1].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,1].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,1].tick_params(axis='both', labelsize=label_fontsize)
    ax[1,1].set_box_aspect(scene_h_used / scene_w_used)
    ax[1,1].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))

    ax[1,2].imshow(mosaic_dab_overlay, extent=(xmin, xmax, ymax, ymin))
    ax[1,2].set_title("DAB Overlay", fontsize=title_fontsize)
    ax[1,2].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,2].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,2].tick_params(axis='both', labelsize=label_fontsize)
    ax[1,2].set_box_aspect(scene_h_used / scene_w_used)
    ax[1,2].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels)) 
  

    fig.suptitle(f'File "{im_file}"\nscene {scene_index+1}\nTile analysis\nTissue threshold = {tissue_threshold}\nDAB threshold = {dab_threshold}', fontweight='bold', fontsize=sup_title_fontsize)
    
    #save figures
    fig.savefig(f"{Path(im_file).stem}_sc{scene_index_file}_overview.png", dpi=300)
    plt.close("all")


    # summed histograms
    

    fs1 = 14
    fs2 = 12
    fs3 = 8

        
    sum_histo_fig, axes = plt.subplots(2, 1, figsize=(8, 6), dpi=300, constrained_layout=True)
    sum_histo_fig.suptitle(f'Summed histograms of central tiles\n "{im_file}"', fontsize=fs1, fontweight = "bold")
    ###sum_histo_fig.subplots_adjust(hspace=2)
   


    sum_histo_fig, axes = plt.subplots(4, 1, figsize=(8, 12), dpi=300, constrained_layout=True)
    sum_histo_fig.suptitle(f'Summed histograms\n "{im_file}"\n', fontsize=fs1, fontweight = "bold")

    axes[0].plot(sum_hist_tissue_central, color=midnight)
    axes[0].set_title("Tissue histogram - central tiles\n", fontsize=fs2, fontweight="bold")
    axes[0].set_xlabel("")
    axes[0].set_ylabel("Summed frequency", fontsize=fs3)
    axes[0].grid(True, alpha=0.2)
    axes[0].axvline(x=tissue_threshold, color=aerospace)
    axes[0].text(x=tissue_threshold, y=axes[0].get_ylim()[1], s=f"Threshold {tissue_threshold}", ha="center", va="bottom", color=aerospace)
    axes[0].yaxis.set_major_formatter(formatter)
   
    axes[1].plot(sum_hist_dab_central, color=midnight)
    axes[1].set_title("DAB histogram - central tiles\n", fontsize=fs2, fontweight="bold")
    axes[1].set_xlabel("")
    axes[1].set_ylabel("Summed frequency", fontsize=fs3)
    axes[1].grid(True, alpha=0.2)
    axes[1].axvline(x=dab_threshold, color=aerospace)
    axes[1].text(x=dab_threshold, y=axes[1].get_ylim()[1], s=f"Threshold {dab_threshold}", ha="center", va="bottom", color=aerospace)
    axes[1].yaxis.set_major_formatter(formatter)
    
    axes[2].plot(sum_hist_tissue_all, color=midnight)
    axes[2].set_title("Tissue histogram - all tiles\n", fontsize=fs2, fontweight="bold")
    axes[2].set_xlabel("")
    axes[2].set_ylabel("Summed frequency", fontsize=fs3)
    axes[2].grid(True, alpha=0.2)
    axes[2].axvline(x=tissue_threshold, color=aerospace)
    axes[2].text(x=tissue_threshold, y=axes[2].get_ylim()[1], s=f"Threshold {tissue_threshold}", ha="center", va="bottom", color=aerospace)
    axes[2].yaxis.set_major_formatter(formatter)
    
    axes[3].plot(sum_hist_dab_all, color=midnight)
    axes[3].set_title("DAB histogram - all tiles\n", fontsize=fs2, fontweight="bold")
    axes[3].set_xlabel("")
    axes[3].set_ylabel("Summed frequency", fontsize=fs3)
    axes[3].grid(True, alpha=0.2)
    axes[3].axvline(x=dab_threshold, color=aerospace)
    axes[3].text(x=dab_threshold, y=axes[3].get_ylim()[1], s=f"Threshold {dab_threshold}", ha="center", va="bottom", color=aerospace)
    axes[3].yaxis.set_major_formatter(formatter)
    ###>>>>>>>>>>>>>>>>>>>>>plt.show()
      
    #collect all data        
    dab_all = df_samples["DAB positive pixels"].sum()
    tissue_all = df_samples["tissue positive pixels"].sum()
    dab_central = df_samples.loc[df_samples["Tiletype"] == "central tile", "DAB positive pixels"].sum()
    tissue_central = df_samples.loc[df_samples["Tiletype"] == "central tile", "tissue positive pixels"].sum()
    ######
    if tissue_all > 0:
        dab_all_perc = round(dab_all*100/tissue_all,4)
    else:
        dab_all_perc= "NA"
        
    if tissue_central > 0:
        dab_central_perc = round(dab_central*100/tissue_central,4)
    else:
        dab_central_perc= "NA" 
        
    #generate
    endtime = datetime.datetime.now()
    e_time = time.perf_counter()
    info_dict = {
        "Filename": im_file,
        "Software": software,
        "Deconvolution basis": "H-DAB",
        "CZI-dimensions": dims,
        "CZI-size": size,
        "CZI-dimension": dims_shape,
        "Mosaic image?": mosaic,
        "Analysis started": starttime,
        "Analysis finished": endtime,
        "Analysis duration in seconds": round(e_time-st_time,1),
        "Tissue Threshold": tissue_threshold,
        "DAB Threshold": dab_threshold,
        "DAB OD Threshold": AF.OD_FOR_GREY[int(round(dab_threshold))],
        "µm per pixel": pixel_scaling,
        "Ignore black pixel": int(bool(ignore_black)),
        "Scale factor (for whole analysis)": float(scale_factor),
        "Scene": int(scene_index+1),
        "xmin": xmin,
        "xmax": xmax,
        "ymin": ymin,
        "ymax": ymax,
        "Scene width": scene_w,
        "Scene width used": xmax-xmin,
        "Scene height": scene_h,
        "Scene height used": ymax-ymin,
        "Figure scale (for downsizing final overview figure)": figure_scale,
        "Tile size": tile_size,
        "Tile overlap for size filter": AF.tile_pad(min_cell_size, min_tissue_size, scale_factor),
        "Ratio for edge tiles": edge_ratio,
        "Minimal tissue size (to exclude granular artifacts on edge tiles)": min_tissue_size,
        "Minimal cell size (to exclude artefacts too small to be considered a cell)": min_cell_size,
        "Sample path for storage": sample_path,
        "Edge ratio": edge_ratio, 
        "Lim factor": lim_factor, 
        "Central tile count": central_tile_count,
        "Edge tile count": len(edge_tiles),
        "Skipped tiles": len(skipped_tiles),
        "Workers used": max_workers,
        "Tissue positive pixels (all tiles)": tissue_all,
        "Tissue positive pixels (central tiles)": tissue_central,
        "DAB positive pixels (all tiles)": dab_all,
        "DAB positive pixels (central tiles)": dab_central,
        "% of DAB positive pixels (all tiles)": dab_all_perc,
        "% of DAB positive pixels (central tiles)": dab_central_perc
        }
   
    
      #### swg
    excel_file = os.path.join(os.getcwd(), Path(im_file).stem + f"_sc{scene_index_file}_analysis.xlsx")
    with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
        pd.DataFrame(list(info_dict.items()), columns=["Name", "Value"]).to_excel(writer, sheet_name="Info", index=False)
        df_samples.to_excel(writer, sheet_name="Data", index=False)
    ###print(f"excel-file '{excel_file}' created")


    
    
    f1 = f"{Path(im_file).stem}_sc{scene_index_file}_overview.png"
   
    sum_histo_fig.savefig(f"{Path(im_file).stem}_sc{scene_index_file}_histoSum.png", dpi=300)
    ###print(f"Summed histogram figure {Path(im_file).stem}_scene{scene_index_file}_histoSum.png created")
    
    f2 = f"{Path(im_file).stem}_sc{scene_index_file}_histoSum.png"
    
    file_list =[f1,f2]

    
    if save_indiv_fig == True:

        fig_dir = Path(f"{Path(im_file).stem}_sc{scene_index_file}_figures") 
        fig_dir.mkdir(exist_ok=True) 
        plt.imsave(fig_dir / "mosaic_rgb.png", mosaic_rgb)
        plt.imsave(fig_dir / "mosaic_grid_rgb.png", mosaic_grid_rgb)
        plt.imsave(fig_dir / "mosaic_tissue_mask.png", mosaic_tissue_mask, cmap="gray")
        plt.imsave(fig_dir / "mosaic_tissue_overlay.png", mosaic_tissue_overlay)
        plt.imsave(fig_dir / "mosaic_dab_mask.png", mosaic_dab_mask, cmap="gray")
        plt.imsave(fig_dir / "mosaic_dab_overlay.png", mosaic_dab_overlay)
        print(f"individual figures save to {fig_dir}")
        ###showinfo('Info', f"individual figures save to {fig_dir}")

    #########################
    # save histograms as .npz
    #########################
   
    # tissue histograms
    N = len(hist_tissue_total)    
    # prepare arrays
    H = np.zeros((N, 256), dtype=np.uint32)   # histograms
    coords = np.zeros((N, 3), dtype=np.int32) # coordinates (x,y)


    bins_ref = None
    #loop through histogram list and append data to arrays
    for idx, (hist, bins, (x, y, i)) in enumerate(hist_tissue_total):
        H[idx] = hist
        coords[idx] = (x, y, i)


        if bins_ref is None:
            bins_ref = bins  # save once, all equal
    #save as .npz file
    np.savez_compressed(
        f"{Path(im_file).stem}_sc{scene_index_file}_histograms_tissue.npz",
        hist=H,
        coords=coords,
        bins=256
    )
    # dab histograms
    N = len(hist_dab_total)    
    # prepare arrays
    H = np.zeros((N, 256), dtype=np.uint32)   # histograms
    coords = np.zeros((N, 3), dtype=np.int32) # coordinates (x,y)
    bins_ref = None
    #loop through histogram list and append data to arrays
    for idx, (hist, bins, (x, y, i)) in enumerate(hist_dab_total):
        H[idx] = hist
        coords[idx] = (x, y, i)    
        if bins_ref is None:
            bins_ref = bins  # save once, all equal


    #save as .npz file
    np.savez_compressed(
        f"{Path(im_file).stem}_sc{scene_index_file}_histograms_dab.npz",
        hist=H,
        coords=coords,
        bins=256
    )
        

    
    plt.close('all')

   
    return fig, sum_histo_fig, rows, info_dict, file_list


# =========================================================
# Starting it
# =========================================================

def optional_int(value):
    if value in ("None", ""):
        return None
    return int(value)


def main(args=None):

    win_os = platform.system() != "Darwin"
    max_workers = max(1, (os.cpu_count() or 2) - 1)

    if args is None:

        if len(sys.argv) > 1 and sys.argv[1] == "--executor_czi":
            args = sys.argv[2:]
        else:
            args = sys.argv[1:]

        if len(args) != 22:
            raise ValueError(
                f"Wrong number of arguments: got {len(args)}, expected 22."
            )
        
        sample_path = args[0]
        file = args[1]
    
    
        dab_th = int(args[2])
        tiss_th = int(args[3])
        edge_ratio = float(args[4])
        lim_factor = float(args[5])
        scale_f = float(args[6])
        fig_scale = float(args[7])
        sc_ind = int(args[8])
        tile_s = int(args[9])
        min_cell_size = int(args[10])
        min_tissue_size = int(args[11])
        edge_def = args[12]
    
        xmin = optional_int(args[13])
        xmax = optional_int(args[14])
        ymin = optional_int(args[15])
        ymax = optional_int(args[16])
    
        all_loop = args[17] == "True"
        ovl_col = args[18]
        software = args[19]
        save_indiv_fig= args[20] == "True"
        ignore_black = args[21] == "True"
    
    os.chdir(sample_path)

    tile_analysis_parallel(
        win_os=win_os,
        sample_path=sample_path,
        file=file,
        root=None,
        pb=None,
        label="",
        status_var="",
        all_loop=all_loop,
        dab_threshold=dab_th,
        tissue_threshold=tiss_th,
        scale_factor=scale_f,
        scene_index=sc_ind,
        figure_scale=fig_scale,
        tile_size=tile_s,
        min_cell_size=min_cell_size,
        min_tissue_size=min_tissue_size,
        edge_ratio=edge_ratio,
        lim_factor=lim_factor,
        xmin=xmin,
        xmax=xmax,
        ymin=ymin,
        ymax=ymax,
        save_indiv_fig=save_indiv_fig,
        ignore_black=ignore_black,
        edge_def=edge_def,
        ovl_col=ovl_col,
        software=software,
        max_workers=max_workers,
    )


if __name__ == "__main__":
    mp.freeze_support()
    main()