# -*- coding: utf-8 -*-
## CZI_FUNC.py — script for analysis of CZI image files (no multiprocessing)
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
#from skimage.color import separate_stains, rgb2gray
#from skimage.color.colorconv import hdx_from_rgb

from skimage.morphology import remove_small_objects

from aicspylibczi import CziFile

import os
import platform
from pathlib import Path


import matplotlib.pyplot as plt

from skimage.transform import resize

import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import datetime
import time
import math
from matplotlib.ticker import ScalarFormatter
from matplotlib.patches import Rectangle
import matplotlib as mpl
from matplotlib.widgets import RectangleSelector
from matplotlib.ticker import MaxNLocator
import tkinter as tk
from tkinter.messagebox import showinfo, showwarning, showerror

import ALL_FUNC as AF



mpl.rcParams['savefig.directory'] = '.'

global czi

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



def downscale_rgb(rgb, h_red, w_red):
    return np.asarray(Image.fromarray(rgb).resize((int(w_red), int(h_red)),
                                                  Image.BOX))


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


def czi_size(file):
    czi = CziFile(file)
    scene_boxes = czi.get_all_scene_bounding_boxes()
    scene_list = scene_boxes.keys()
    
    bounds = []
    for scene_index in scene_list:
        
        bbox_scene = scene_boxes[scene_index]
        
        #get the scene width and height
        scene_w, scene_h = bbox_scene.w, bbox_scene.h
        bounds.append([0,scene_w,0,scene_h])
        
    return bounds
 

def load_czi_overview(file, scale_factor=0.01, scene_index=0):
    """
    Load a downscaled overview of the whole slide.
    :param scale_factor: factor for downscaling
    :param scene_index: selects the scene of the image. most images have 2 scenes, because there are 2 tissues placed on one microscope slide
    """
    #load the file as a mosaic
    plt.close("all")
    roi = []
    czi = CziFile(file)
    
    ###print('load_czi_overview - scene_index:', scene_index)
    scene_boxes = czi.get_all_scene_bounding_boxes()
    #scene_index defines which scene is used
    if scene_index in scene_boxes.keys():
        bbox_scene = scene_boxes[scene_index]
    else:
        print(f"Scene {scene_index+1} not found in {file}")
        showwarning('Warning', 'scene_index not valid')
        return
        
    #get the scene width and height
    scene_w, scene_h = bbox_scene.w, bbox_scene.h
    
    bbox = (
        bbox_scene.x,
        bbox_scene.y,
        scene_w,
        scene_h
    )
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
        
    fig, ax = plt.subplots(figsize=(12, 4), dpi=300)
    fig.suptitle('Select ROI for analysis | press "q" to confirm and quit', fontweight="bold")
    ax.imshow(img, extent=(0, scene_w, scene_h, 0))
    ax.set_xlabel("x (original pixel)", fontweight = "bold")
    ax.set_ylabel("y (original pixel)", fontweight = "bold")
    ax.set_xlim(0, scene_w)
    ax.set_ylim(scene_h, 0)
    
    roi = {"done": False}
    
    roi['xmin'] = 0
    roi['xmax'] = scene_w
    roi['ymin'] = 0
    roi['ymax'] = scene_h
    
    def clamp_roi():
        if not all(k in roi for k in ["xmin", "xmax", "ymin", "ymax"]):
            return
    
        xmin = int(max(0, min(scene_w, roi["xmin"])))
        xmax = int(max(0, min(scene_w, roi["xmax"])))
        ymin = int(max(0, min(scene_h, roi["ymin"])))
        ymax = int(max(0, min(scene_h, roi["ymax"])))
    
        roi["xmin"], roi["xmax"] = xmin, xmax
        roi["ymin"], roi["ymax"] = ymin, ymax
    
        # turn back roi
        selector.extents = (xmin, xmax, ymin, ymax)
    
    def onselect(eclick, erelease):
    
        if eclick.xdata is None or erelease.xdata is None:
            return
    
        roi["xmin"] = min(eclick.xdata, erelease.xdata)
        roi["xmax"] = max(eclick.xdata, erelease.xdata)
        roi["ymin"] = min(eclick.ydata, erelease.ydata)
        roi["ymax"] = max(eclick.ydata, erelease.ydata)
    
        clamp_roi()

        ####print(f'ROI {roi} XXXXselected, press "q" to confirm')


    def on_key(event):
        if event.key == 'q':
            if all(k in roi for k in ["xmin", "xmax", "ymin", "ymax"]):
                roi["done"] = True



            selector.set_active(False)
            plt.close(fig)
            
    selector = RectangleSelector(
        ax,
        onselect,
        useblit=False, 
        button=[1],
        minspanx=10,
        minspany=10,
        spancoords='pixels',
        interactive=True,
        props=dict(facecolor='none', edgecolor='red', linewidth=1.5),
        handle_props=dict(
            marker='o',
            markersize=2,
            markeredgecolor='none'
        )
    )
    fig.canvas.mpl_connect('key_press_event', on_key)
    
    plt.show()


    return roi        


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

                
def has_almost_white_border(mask, edge_ratio, lim_factor):
    
    h, w = mask.shape[:2]
    ###edge_ratio = 0.05
    x_edge = max(1, int(w * edge_ratio))
    y_edge = max(1, int(h * edge_ratio))

    #get edge area
    edge_area = x_edge * y_edge

    #define limit for edge - below 5% tissue in edge area => edge tile
    limit = edge_area * lim_factor

    return (
        mask[:y_edge, :x_edge].sum() < limit or          # top left
        mask[:y_edge, -x_edge:].sum() < limit or         # top right
        mask[-y_edge:, :x_edge].sum() < limit or         # bottom left
        mask[-y_edge:, -x_edge:].sum() < limit           # bottom right
    )       




#Interactive selector function
def interactive_tile_excluder(win_os, rgb, xmin, xmax, ymin, ymax, tile_size,
                              ncols, nrows, filename, df=None, scene_index=0,
                              output_excel="excluded_tiles.xlsx",
                              figure_name="excluded_figure"):
    """
    Click tiles to toggle exclusion.
    - Left click: toggle tile
    - Press 's': save to excel
    - Press 'q': quit (also saves)
    :param rgb: downscaled RGB image of the scene, without grid or numbers
    :param xmin, xmax, ymin, ymax: image boundaries in original pixels
    :param tile_size: tile size of the original analysis, in original pixels
    :param df: "Data" sheet of the analysis file, used to colour edge tiles
    :param tile_size: tile size of the original analysis
    :param filename: filename used for storage of data
    :param output_excel: name of the output excel file
    :param: figure_name: name of the output figure
   
    """
    plt.close("all")
    pp = Path(filename) 
    im_file = pp.name   ### local name of the image file with its extension
    
    
    selected = set()
    overlays = {}  # tile_id -> Rectangle patch

    # only the tile NUMBERS are burnt into the bitmap image
    #  grid stays vectorial, see below
    img = Image.fromarray(rgb)
    W, H = img.size

    # float spacing -> grid and click mapping stay locked to the real tile
    # borders, no drift accumulating over the columns
    tile_w_m = W * float(tile_size) / max(1.0, float(xmax) - float(xmin))
    tile_h_m = H * float(tile_size) / max(1.0, float(ymax) - float(ymin))

    # tile numbers on a transparent overlay
    img = img.convert("RGBA")
    overlay = Image.new("RGBA", img.size, (255, 255, 255, 0))
    odraw = ImageDraw.Draw(overlay)
    text_alpha = 200

    # font size from the tile size in the bitmap, so the numbers stay inside
    # the tile for every tile_size (was: fixed int(800 * scale_factor))
    n_digits = len(str(max(1, ncols * nrows)))
    font_size = max(5, int(min(tile_h_m * 0.50,
                               tile_w_m * 1 / (0.60 * n_digits))))
    if win_os:
        try:
            font = ImageFont.truetype("arial.ttf", font_size)
        except:
            font = ImageFont.load_default()
    else:
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", font_size)
        except:
            font = ImageFont.load_default()

    # tile types in one pass instead of a df.loc[] per tile
    edge_tiles = set()
    if df is not None and "Tiletype" in df.columns:
        edge_tiles = set(df.loc[df["Tiletype"] == "edge tile",
                                "Tilenumber"].astype(int))

    tile_number = 1
    for r in range(nrows):
        for c in range(ncols):
            text_n = str(tile_number)
            if tile_number in edge_tiles:
                color = (212, 73, 40, text_alpha)   # red, half-transparent
            else:
                color = (10, 10, 10, text_alpha)    # dark grey, half-transparent
            bb = odraw.textbbox((0, 0), text_n, font=font)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            cx = c * tile_w_m + (tile_w_m - tw) / 2.0 - bb[0]
            cy = r * tile_h_m + (tile_h_m - th) / 2.0 - bb[1]
            odraw.text((cx, cy), text_n, fill=color, font=font)
            tile_number += 1

    mosaic_grid_rgb = np.array(
        Image.alpha_composite(img, overlay).convert("RGB"))

    fig, ax = plt.subplots(figsize=(12, 8))
    # extent=(0, W, H, 0): the image edges sit exactly on 0 and W/H, so the
    # grid lines, the exclusion rectangles and the click mapping all use the
    # very same coordinates
    ax.imshow(mosaic_grid_rgb, extent=(0, W, H, 0))

    # The grid is drawn by matplotlib, NOT burnt into the bitmap: a 1 pixel
    # line in the bitmap is dropped when matplotlib downsamples the image to
    # the window size (only every n-th line survives). Vector lines are drawn
    # at screen resolution and stay visible at every zoom level. vlines() and
    # hlines() each create a single LineCollection, so this costs 2 artists.
    ax.vlines([min(c * tile_w_m, W) for c in range(ncols + 1)], 0, H,
              colors="black", linewidths=0.3)
    ax.hlines([min(r * tile_h_m, H) for r in range(nrows + 1)], 0, W,
              colors="black", linewidths=0.3)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.set_title(
        f"{im_file} scene{scene_index+1}\nClick tiles to exclude/include | "
        f"Left click = toggle | 's' save | 'q' quit | 'r' reset zoom",
        fontweight="bold"
    )
    ax.axis("off")


    def tile_from_xy(x, y):
        if x is None or y is None:
            return None
        col = int(x // tile_w_m)
        row = int(y // tile_h_m)
        if col < 0 or row < 0 or col >= ncols or row >= nrows:
            return None
        return row * ncols + col + 1, row, col


    def draw_overlay(tile_id, row, col):
        x0 = col * tile_w_m
        y0 = row * tile_h_m
        rect = Rectangle(
            (x0, y0),
            tile_w_m, tile_h_m,
            linewidth=0.3,
            edgecolor="red",
            facecolor=(1, 0, 0, 0.25)  # transparent fill
        )
        ax.add_patch(rect)
        overlays[tile_id] = rect


    def remove_overlay(tile_id):
        rect = overlays.pop(tile_id, None)
        if rect is not None:
            rect.remove()


    def on_click(event):
        if event.inaxes != ax:
            return
        tile_info = tile_from_xy(event.xdata, event.ydata)
        if tile_info is None:
            return

        tile_id, row, col = tile_info

        if tile_id in selected:
            selected.remove(tile_id)
            remove_overlay(tile_id)
        else:
            selected.add(tile_id)
            draw_overlay(tile_id, row, col)

        fig.canvas.draw_idle()


    # --- store initial view limits for reset ---
    init_xlim = ax.get_xlim()
    init_ylim = ax.get_ylim()
    # define reset zoom
    def reset_zoom(event=None):
        ax.set_xlim(init_xlim)
        ax.set_ylim(init_ylim)
        fig.canvas.draw_idle()


    def save_to_excel():
        # Save in the format you currently use: one column per file
        col_name = Path(im_file).stem+f"_scene{scene_index+1}"  # you used exclude_df[file]
        df = pd.DataFrame({col_name: sorted(selected)})
        # optionally also store scene info
        df.to_excel(output_excel, index=False)
        ### print(f"Saved {len(selected)} excluded tiles to: {output_excel}")


    def on_key(event):
        if event.key == "s":
            save_to_excel()
           
        elif event.key == "r":
            reset_zoom()

        elif event.key == "q":
            save_to_excel()
            reset_zoom()
            fig.savefig(f"{figure_name}.png", dpi=600, bbox_inches="tight")
            ###print(f"Figure saved as {figure_name}.png")
            plt.close(fig)


    # --- Zoom settings ---
    base_scale = 1.2  # >1 = stronger zoom pro wheel-step


    def on_scroll(event):
        # event.button is mostly 'up' oder 'down'
        if event.inaxes != ax:
            return


        # mouse positions in coordinates
        x = event.xdata
        y = event.ydata
        if x is None or y is None:
            return


        cur_xlim = ax.get_xlim()
        cur_ylim = ax.get_ylim()


        # determine direction
        if event.button == 'up':
            # zoom-in
            scale_factor = 1 / base_scale
        elif event.button == 'down':
            # zoom-out
            scale_factor = base_scale
        else:
            return


        # new width and height
        new_width  = (cur_xlim[1] - cur_xlim[0]) * scale_factor
        new_height = (cur_ylim[1] - cur_ylim[0]) * scale_factor


        # relative-mouse area
        relx = (x - cur_xlim[0]) / (cur_xlim[1] - cur_xlim[0])
        rely = (y - cur_ylim[0]) / (cur_ylim[1] - cur_ylim[0])


        # new limits to keep mouse position
        ax.set_xlim([x - new_width * relx,  x + new_width * (1 - relx)])
        ax.set_ylim([y - new_height * rely, y + new_height * (1 - rely)])


        fig.canvas.draw_idle()


    fig.canvas.mpl_connect("button_press_event", on_click)
    fig.canvas.mpl_connect("key_press_event", on_key)
    fig.canvas.mpl_connect("scroll_event", on_scroll)
    plt.show()


    # return selection to allow using it immediately without reading excel
    return sorted(selected)


# ---------------------------------------------------------
# ---------------------------------------------------------
# Exclude tiles function with downscaled total images ZEISS
# ---------------------------------------------------------
# ---------------------------------------------------------


def exclude_tiles_func_czi(win_os,file, root, busyBar, busyLabel, busy_status_var, dab_threshold, tissue_threshold,
                      scale_factor, scene_index, tile_size, xmin, xmax, ymin, ymax):
    """
    Run only after tile analysis completed!
    :param file: file to be processed
    :param dab_threshold: threshold for discriminating DAB positive vs negative pixels
    :param tissue_threshold: threshold for discriminating between background and tissues. Otsu threshold may be a good choice here
    :param scale_factor: scaling factor to downscale the image
    :param scene_index: selects the scene of the image. most images have 2 scenes, because there are 2 tissues placed on one microscope slide
    :param tile_size: dimensions of the tiles, in which the image will be separated (in pixels)
    :param xmin: left boundary if only a selection of the image should be analyzed. Note that these settings must be identical to those used for tile analysis!
    :param xmax: right boundary if only a selection of the image should be analyzed. Note that these settings must be identical to those used for tile analysis!
    :param ymin: upper boundary if only a selection of the image should be analyzed. Note that these settings must be identical to those used for tile analysis!
    :param ymax: lower boundary if only a selection of the image should be analyzed. Note that these settings must be identical to those used for tile analysis!
    """

    if file == '':
        showwarning('Warning', 'no file defined to exclude tiles')
        return
    pp = Path(file) 
    im_file = pp.name   ### local name of the image file with its extension
    czi = CziFile(file)
    


    #load image with defined scene boundaries
    #adjust scene_w_factor and scene_h_factor if you want to select only a part of the scene
    scene_boxes = czi.get_all_scene_bounding_boxes()
    #scene_index defines which scene is used
    if scene_index in scene_boxes.keys():
        bbox_scene = scene_boxes[scene_index]
    else:
        print(f"Scene {scene_index+1} not found in {im_file}")
    #get the scene width and height
    scene_w, scene_h = bbox_scene.w, bbox_scene.h
    #adjust scene width and height (optional)
    #get tile assignment
    
    
    ###excel_file = Path(im_file).stem+f"_scene{scene_index+1}_analysis.xlsx"
    excel_file = Path(im_file).stem +f"_sc{scene_index+1}_analysis.xlsx"
    
    
    if os.path.exists(excel_file):
        df = pd.read_excel(excel_file, sheet_name = "Data")
        df2 = pd.read_excel(excel_file, sheet_name = "Info")
        xmin = df2.loc[df2["Name"] == "xmin", "Value"].values[0]
        ymin = df2.loc[df2["Name"] == "ymin", "Value"].values[0]
        xmax = df2.loc[df2["Name"] == "xmax", "Value"].values[0]
        ymax = df2.loc[df2["Name"] == "ymax", "Value"].values[0]
    else:
        showerror('Error', f"Analysis file for {im_file} not found")
        
        return
    
    busy_status_var.set('BUSY: excluding tiles' )
    busyLabel.pack()
    busyBar.update()
    root.update_idletasks()
        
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
    
    #fallback for large images:
    total_pixel = scene_w_used*scene_h_used
    if total_pixel*scale_factor > 8E9*0.05:
        scale_factor_new = round(8E9*0.05/total_pixel, 3)
        #verify that tiles don't get too small:
        if tile_size*scale_factor_new > 4:
            scale_factor = scale_factor_new
            
    try:
        rgb = load_czi_tile(czi, bbox=tile_bbox, scale_factor=scale_factor)
    except Exception as e:
        print(f"Error while loading: {e}")


    
    scene_w_used_df = df2.loc[df2["Name"] == "Scene width used", "Value"].values[0]
    scene_h_used_df = df2.loc[df2["Name"] == "Scene height used", "Value"].values[0]
    tile_size = df2.loc[df2["Name"] == "Tile size", "Value"].values[0]
    
    columns = math.ceil(scene_w_used_df / tile_size)
    rows = math.ceil(scene_h_used_df / tile_size)

    excluded = interactive_tile_excluder(
        win_os,
        rgb=rgb,
        xmin=xmin, xmax=xmax, ymin=ymin, ymax=ymax,
        tile_size=tile_size,
        ncols=columns,
        nrows=rows,
        df=df,
        scene_index=scene_index,
        filename=file,
        output_excel=f"{Path(im_file).stem}_sc{scene_index+1}_excluded_tiles.xlsx",
        figure_name=f"{Path(im_file).stem}_sc{scene_index+1}_excluded_tiles_figure"
    )
    
    busyLabel.forget()
    busyBar.update()
    root.update_idletasks()

    showinfo('Note', 'Excluded tiles: ' + str(excluded))

    return rgb




# ---------------------------------------------------------
# Methods to get thresholds
# ---------------------------------------------------------


def otsu_threshold_from_hist(hist):
    prob = hist.astype(float) / hist.sum()
    bins = np.arange(len(hist))


    weight1 = np.cumsum(prob)
    weight2 = np.cumsum(prob[::-1])[::-1]


    # calculate mean but avoid division by zero
    mean1 = np.zeros_like(weight1)
    mean2 = np.zeros_like(weight2)


    mean1[weight1 > 0] = np.cumsum(prob * bins)[weight1 > 0] / weight1[weight1 > 0]
    mean2[weight2 > 0] = (np.cumsum((prob * bins)[::-1])[weight2[::-1] > 0] /
                           weight2[::-1][weight2[::-1] > 0])[::-1]


    variance = weight1[:-1] * weight2[1:] * (mean1[:-1] - mean2[1:])**2
    return int(np.argmax(variance))


def valley_threshold_from_hist(hist, smooth_window=5, min_distance=10):
    """
    defines the valley-threshold, i.e. the intensity value with the lowest frequency between the two highest peaks of highest frequency
    :param smooth_window: size of the rolling mean for smoothening
    :param min_distance: minimal distance between peaks


    """
    h = np.asarray(hist, dtype=np.float64)


    # smooth histogram (simple moving average)
    if smooth_window and smooth_window > 1:
        k = np.ones(smooth_window) / smooth_window
        h = np.convolve(h, k, mode='same')


    # find local maxima (peaks)
    peaks = []
    for i in range(1, len(h) - 1):
        if h[i] > h[i - 1] and h[i] >= h[i + 1]:
            peaks.append(i)
    peaks = np.array(peaks, dtype=int)
    if len(peaks) == 0:
        return int(np.argmin(h))  # fallback: global minimum


    # sort peaks by height (descending)
    peaks_sorted = peaks[np.argsort(h[peaks])[::-1]]


    # get first peak, get second peak with minimal distance to first peak
    first = int(peaks_sorted[0])
    second = None
    for p in peaks_sorted[1:]:
        if abs(p - first) >= min_distance:
            second = int(p)
            break
    if second is None:
        # fallback: get last peak
        second = int(peaks_sorted[-1])


    left, right = sorted((first, second))
    valley_rel = int(np.argmin(h[left:right + 1]))
    return left + valley_rel


# ---------------------------------------------------------
# ---------------------------------------------------------
# Pre-Check function with downscaled total images
# ---------------------------------------------------------
# ---------------------------------------------------------
  
    
def pre_check_low_res(win_os, filename, root, busyBar, busyLabel, busy_status_var, all_loop = False,
                      dab_threshold = 190, tissue_threshold = 185, scene_index=0,
                      scale_factor = 0.05, tile_size=2000, min_cell_size=300, min_tissue_size =50, xmin = None, xmax = None, ymin = None, ymax = None,
                      tissue_threshold_type = None, dab_threshold_type = None, ignore_black=False,
                      thresh_cutoff_lower = 2, thresh_cutoff_upper = 245, ovl_col ='red', software= 'NA'):
    """
    low-resolution pre-check of the image, to select appropriate thresholds
    :param fname: local filename of the image  to be processed
    :param dab_threshold: threshold for discriminating DAB positive vs negative pixels
    :param tissue_threshold: threshold for discriminating between background and tissues
    :param scale_factor: scaling factor to downscale the image
    :param tile_size: dimensions of the tiles, in which the image will be separated (in pixels)
    :param xmin: left boundary if only a selection of the image should be analyzed
    :param xmax: right boundary if only a selection of the image should be analyzed
    :param ymin: upper boundary if only a selection of the image should be analyzed
    :param ymax: lower boundary if only a selection of the image should be analyzed
    """
    
    pp = Path(filename) 
    im_file = pp.name   ### local name of the image file with its extension
    
    
    czi = CziFile(filename)
    
    #get scaling
    xxxroot = czi.meta  # is already an XML-element


    pixel_scaling = None
    
    file_list = []
    
    try:
        scaling = {}
        for dist in xxxroot.findall(".//Scaling/Items/Distance"):
            axis = dist.attrib.get("Id")
            value = float(dist.find("Value").text)
            scaling[axis] = value * 1e6  # meter → µm
    
        pixel_scaling = scaling['X']
    
    except (AttributeError, TypeError, ValueError, KeyError):
    
        try:
            # --- Fallback: oft alternative Struktur in manchen CZI ---
            value = xxxroot.find(".//Scaling/Items/Distance[@Id='X']/Value")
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
    #    if scene_index in scene_boxes.keys():
    #        bbox_scene = scene_boxes[scene_index]
    #    else:
    #        ###print(f"Scene {scene_index+1} not found in {im_file}")
    #        showinfo('Note', f"Scene {scene_index+1} not found in {im_file}")
    # 
    #else:
    #    scene_list = scene_boxes.keys()
       
    if scene_index not in scene_boxes:
        showwarning('Error',
                    f"{im_file}: scene {scene_index+1} does not exist "
                    f"(file has {len(scene_boxes)} scene(s))")
        return []
    bbox_scene = scene_boxes[scene_index]
    
    ######################################################################################
    busy_status_var.set('BUSY: prechecking ' + im_file + ' / scene ' + str(scene_index+1))
    ###busyBar.pack()
    busyLabel.pack()
    busyBar.update()
    root.update_idletasks()
    
    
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

    #fallback for large images:
    total_pixel = scene_w_used*scene_h_used
    if total_pixel*scale_factor > 3E9*0.05:
        scale_factor_new = round(3E9*0.05/total_pixel, 3)
        #verify that tiles don't get too small:
        if tile_size*scale_factor_new > 4:
            scale_factor = scale_factor_new
        
        
    try:
        rgb = load_czi_tile(czi, bbox=tile_bbox, scale_factor=scale_factor)
    except Exception as e:
        print(f"Error loading file: {e}")


    # ---------------------------------------------------------
    # Generate Tissue Mask
    # ---------------------------------------------------------
    tissue_gray = np.mean(rgb, axis=-1, dtype=np.float32)
    
    if ignore_black == True:
        tissue_gray[tissue_gray == 0] = 255  
    

    #generate mask
    tissue_mask = tissue_gray <= tissue_threshold
    
    #generate histogram
    hist_tissue, bins_tissue = np.histogram(tissue_gray, bins=256, range=(0, 256))
    
    #get otsu and valley threshold for tissue
    hist_tissue2 = hist_tissue.copy()
    #remove extreme values from histogram using the specified cut-off values
    hist_tissue2[bins_tissue[:-1] < thresh_cutoff_lower] = 0
    hist_tissue2[bins_tissue[:-1] > thresh_cutoff_upper] = 0
    #get threshold from histogram
    otsu_thresh_tissue = otsu_threshold_from_hist(hist_tissue2)

    hist_tissue2 = hist_tissue.copy()
    #remove extreme values from histogram using the specified cut-off values
    hist_tissue2[bins_tissue[:-1] < thresh_cutoff_lower] = 0
    hist_tissue2[bins_tissue[:-1] > thresh_cutoff_upper] = 0
    #get threshold from histogram
    valley_thresh_tissue = valley_threshold_from_hist(hist_tissue2)

    
    #remove small objects from tissue mask
    min_tissue_size_reduced = round(min_tissue_size*scale_factor*scale_factor)
    tissue_mask = remove_small_objects(tissue_mask, max_size=min_tissue_size_reduced)
    
    ######################################################################################
    busy_status_var.set('BUSY...: prechecking ' + im_file + ' / scene ' + str(scene_index+1))
    busyBar.update()
    root.update_idletasks()
    ######################################################################################
    
    # ---------------------------------------------------------
    # DAB mask 
    # ---------------------------------------------------------
   
    # Colour deconvolution after Ruifrok & Johnston in the H-DAB basis:
    # third vector = H x DAB, orthogonal by construction. 
    dab_od = AF.dab_od_channel(rgb)
    dab_od_thresh = AF.OD_FOR_GREY[int(round(dab_threshold))]
    dab_mask = dab_od > dab_od_thresh
    dab_mask[tissue_mask == 0] = 0
   
    #remove small objects from dab mask
    min_cell_size_reduced = round(min_cell_size*scale_factor*scale_factor)
    dab_mask = remove_small_objects(dab_mask, max_size=min_cell_size_reduced)
    
    #generate histogram
    hist_dab = np.histogram(-dab_od, bins=AF.NEG_OD_EDGES)[0]
    bins_dab = AF.HIST_BINS  
   
    #get otsu and valley thresholds for dab
    hist_dab2 = hist_dab.copy()
    #remove extreme values from histogram using the specified cut-off values
    hist_dab2[bins_dab[:-1] < thresh_cutoff_lower] = 0
    hist_dab2[bins_dab[:-1] > thresh_cutoff_upper] = 0
    #get threshold from histogram
    otsu_thresh_dab = otsu_threshold_from_hist(hist_dab2)


    hist_dab2 = hist_dab.copy()
    #remove extreme values from histogram using the specified cut-off values
    hist_dab2[bins_dab[:-1] < thresh_cutoff_lower] = 0
    hist_dab2[bins_dab[:-1] > thresh_cutoff_upper] = 0
    #get threshold from histogram
    valley_thresh_dab = valley_threshold_from_hist(hist_dab2)

       
    ######################################################################################
    busy_status_var.set('BUSY......: prechecking ' + im_file + ' / scene ' + str(scene_index+1))
    busyBar.update()
    root.update_idletasks()
    ######################################################################################
    
    # ---------------------------------------------------------
    # Overlays
    # ---------------------------------------------------------
    overlay_dab1 = AF.make_overlay_uint8(
        rgb_uint8=rgb,
        mask_bool=dab_mask,
        
        color=ovl_col, ###(255, 0, 0),
        
        alpha=0.5
    )

    overlay_total1 = AF.make_overlay_uint8(
        rgb_uint8=rgb,
        mask_bool=tissue_mask,
        color=ovl_col, ###(255, 0, 0),
        alpha=0.5
    )
    
   
    ################################
    #draw numbered grid on rgb image
    #parameters:

    #grid
    rgb_grid = rgb.copy()
    height, width = rgb_grid.shape[:2]
    # vertical lines
    rgb_grid2 = rgb_grid
    overlay_dab = overlay_dab1
    overlay_total = overlay_total1

    img_height = max(4,int((ymax-ymin)*0.7/2000))
    img_width = max(5,int((xmax-xmin)/2000))
    
    sup_title_fontsize = int(img_height*1.5)
    title_fontsize = int(img_height*1.3)
    label_fontsize = int(img_height*1.0)
    
    n_xlabels = max(2,5*(xmax-xmin)/(ymax-ymin))
    
    # estimate tile-width: axes ~ 1/3 of figure width
    _tile_w_pt = (img_width / 3.0) * 0.5 * 72.0 * tile_size / max(1, scene_w_used)
    _n_digits = len(str(max(1, math.ceil(scene_h_used / tile_size)
                              * math.ceil(scene_w_used / tile_size))))
    # height: 50 % of tile, width: 80 % of tile (~ 0.6 x fontsize)
    tile_number_fontsize = max(1.5, min(_tile_w_pt * 0.5,
                                        _tile_w_pt * 0.8 / (0.6 * _n_digits)))
    
    #generate overview figure
    plt.close()
    fig, ax = plt.subplots(2, 3, figsize = (img_width,img_height), dpi=300, constrained_layout=True)
    ax[0,0].imshow(rgb, extent=(xmin, xmax, ymax, ymin))
    ax[0,0].set_title("RGB", fontsize = title_fontsize)
    ax[0,0].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,0].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,0].tick_params(axis='both', labelsize=label_fontsize)
    ax[0,0].set_box_aspect(scene_h_used / scene_w_used)
    ax[0,0].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))
    
    ax[0,1].imshow(tissue_mask, cmap="gray", extent=(xmin, xmax, ymax, ymin))
    ax[0,1].set_title("Tissue Mask", fontsize = title_fontsize)
    ax[0,1].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,1].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,1].tick_params(axis='both', labelsize=label_fontsize)
    ax[0,1].set_box_aspect(scene_h_used / scene_w_used)
    ax[0,1].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))    

    ax[0,2,].imshow(overlay_total, extent=(xmin, xmax, ymax, ymin))
    #numbering
    rows = math.ceil(scene_h_used/tile_size)
    cols = math.ceil(scene_w_used/tile_size)
    num = 1
    #rows+1/cols+1 => to label also row on the very bottom and column on the very right
    for r in range(rows):
        for c in range(cols):
            x0 = xmin + c * tile_size
            x1 = min(x0 + tile_size, xmax)
    
            y0 = ymin + r * tile_size
            y1 = min(y0 + tile_size, ymax)
    
            # Tile-Rahmen
            ax[0,2].plot(
                [x0, x1, x1, x0, x0],
                [y0, y0, y1, y1, y0],
                color="black",
                linewidth=0.2
            )
    
            # Mittelpunkt
            x_center = (x0 + x1) / 2
            y_center = (y0 + y1) / 2
            if x_center > xmax or y_center > ymax:
                num += 1
                continue
            ax[0,2].text(
                x_center, y_center, str(num),
                color='black',
                fontsize=tile_number_fontsize,
                ha='center',
                va='center'
            )
            num += 1
    ax[0,2].set_title("Overlay", fontsize = title_fontsize)
    ax[0,2].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,2].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[0,2].tick_params(axis='both', labelsize=label_fontsize)
    ax[0,2].set_box_aspect(scene_h_used / scene_w_used)
    ax[0,2].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))   
    
    ax[1,0].imshow(rgb_grid2, extent=(xmin, xmax, ymax, ymin))
    
    ######################################################################################
    busy_status_var.set('BUSY......: prechecking ' + im_file + ' / scene ' + str(scene_index+1))
    busyBar.update()
    root.update_idletasks()
    ######################################################################################
    
    #numbering
    num = 1
    #rows+1/cols+1 => to label also row on the very bottom and column on the very right
    for r in range(rows):
        for c in range(cols):
            x0 = xmin + c * tile_size
            x1 = min(x0 + tile_size, xmax)
    
            y0 = ymin + r * tile_size
            y1 = min(y0 + tile_size, ymax)
    
            # Tile-Rahmen
            ax[1,0].plot(
                [x0, x1, x1, x0, x0],
                [y0, y0, y1, y1, y0],
                color="black",
                linewidth=0.2
            )
    
            # Mittelpunkt
            x_center = (x0 + x1) / 2
            y_center = (y0 + y1) / 2
            if x_center > xmax or y_center > ymax:
                num += 1
                continue
            ax[1,0].text(
                x_center, y_center, str(num),
                color='black',
                fontsize=tile_number_fontsize,
                ha='center',
                va='center'
            )
            num += 1
    ax[1,0].set_title("RGB with grid", fontsize = title_fontsize)
    ax[1,0].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,0].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,0].tick_params(axis='both', labelsize=label_fontsize)
    ax[1,0].set_box_aspect(scene_h_used / scene_w_used)
    ax[1,0].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))
    
    ax[1,1].imshow(dab_mask, cmap="gray", extent=(xmin, xmax, ymax, ymin))
    ax[1,1].set_title("DAB Mask", fontsize = title_fontsize)
    ax[1,1].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,1].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,1].tick_params(axis='both', labelsize=label_fontsize)
    ax[1,1].set_box_aspect(scene_h_used / scene_w_used)
    ax[1,1].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))
    
    ax[1,2].imshow(overlay_dab, extent=(xmin, xmax, ymax, ymin))
    #numbering
    num = 1
    #rows+1/cols+1 => to label also row on the very bottom and column on the very right
    for r in range(rows):
        for c in range(cols):
            x0 = xmin + c * tile_size
            x1 = min(x0 + tile_size, xmax)
    
            y0 = ymin + r * tile_size
            y1 = min(y0 + tile_size, ymax)
    
            # Tile-Rahmen
            ax[1,2].plot(
                [x0, x1, x1, x0, x0],
                [y0, y0, y1, y1, y0],
                color="black",
                linewidth=0.2
            )
    
            # Mittelpunkt
            x_center = (x0 + x1) / 2
            y_center = (y0 + y1) / 2
            if x_center > xmax or y_center > ymax:
                num += 1
                continue
            ax[1,2].text(
                x_center, y_center, str(num),
                color='black',
                fontsize=tile_number_fontsize,
                ha='center',
                va='center'
            )
            num += 1
    ax[1,2].set_title("Overlay", fontsize = title_fontsize)
    ax[1,2].set_xlabel("x (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,2].set_ylabel("y (original pixel)", fontsize=label_fontsize, fontweight="bold")
    ax[1,2].tick_params(axis='both', labelsize=label_fontsize)
    ax[1,2].set_box_aspect(scene_h_used / scene_w_used)
    ax[1,2].xaxis.set_major_locator(MaxNLocator(nbins=n_xlabels))
    
    ######################################################################################
    busy_status_var.set('BUSY.........: prechecking ' + im_file + ' / scene ' + str(scene_index+1))
    busyBar.update()
    root.update_idletasks()
    ######################################################################################
    
    fig.suptitle(f'"{im_file}"\nscene {scene_index+1}\nlow resolution analysis\nTissue-Threshold: {tissue_threshold}\nDAB-Threshold: {dab_threshold}', 
                 fontweight='bold', fontsize=sup_title_fontsize)
     
    
    #generate downscaled RGB image
    plt.close()
    resized_fig, ax = plt.subplots(dpi=300, constrained_layout=True)
    ax.imshow(rgb, extent=(xmin, xmax, ymax, ymin))
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_box_aspect(scene_h_used / scene_w_used)
    resized_fig.savefig(f"{Path(im_file).stem}_sc{scene_index+1}_resized.png", dpi=300)
    
    #histogram figure
    formatter = ScalarFormatter(useMathText=True)
    formatter.set_powerlimits((0, 0))  # forces scientific y-axis
    
    ### for tuning figures:
    fs1 = 14
    fs2 = 12
    fs3 = 8
    f_size=(8,6)

    
    histo_fig, axes = plt.subplots(2, 1, figsize=f_size, dpi=300, constrained_layout=True)
    histo_fig.suptitle(f'"{im_file}" scene {scene_index+1}\nscale factor {scale_factor} - low resolution analysis', fontsize=fs1, fontweight = "bold")
    ##histo_fig.subplots_adjust(hspace=2)   


    axes[0].plot(hist_tissue, color=midnight)
    axes[0].set_title("Tissue histogram", fontsize=fs2, fontweight="bold")
    axes[0].set_xlabel("")
    axes[0].set_ylabel("Summed frequency", fontsize=fs3)
    axes[0].grid(True, alpha=0.2)
    axes[0].axvline(x=tissue_threshold, color=aerospace)
    axes[0].text(x=tissue_threshold, y=axes[0].get_ylim()[1], s=f"Threshold {tissue_threshold}", ha="center", va="bottom", color=aerospace)
    axes[0].yaxis.set_major_formatter(formatter)
   
    axes[1].plot(hist_dab, color=midnight)
    axes[1].set_title("DAB histogram", fontsize=fs2, fontweight="bold")
    axes[1].set_xlabel("")
    axes[1].set_ylabel("Summed frequency", fontsize=fs3)
    axes[1].grid(True, alpha=0.2)
    axes[1].axvline(x=dab_threshold, color=aerospace)
    axes[1].text(x=dab_threshold, y=axes[1].get_ylim()[1], s=f"Threshold {dab_threshold}", ha="center", va="bottom", color=aerospace)
    axes[1].yaxis.set_major_formatter(formatter)
    ###>>>>>>>>>>>>plt.show()
    
    # ---------------------------------------------------------
    # calculate percentage of DAB-positive cells
    # ---------------------------------------------------------
   
    dab_pos = np.count_nonzero(dab_mask)
    tissue_pos = np.count_nonzero(tissue_mask)
    
    if tissue_pos > 0:
        dab_perc = round(dab_pos*100/tissue_pos,4)
    else:
        dab_perc= "NA"
    
    
    
    #save figure
    fig.savefig(f"{Path(im_file).stem}_PRE_sc{scene_index+1}_overview.png", dpi=300)
    histo_fig.savefig(f"{Path(im_file).stem}_PRE_sc{scene_index+1}_histo.png", dpi=300)
    
    f1 = f"{Path(im_file).stem}_PRE_sc{scene_index+1}_overview.png"
    f2 = f"{Path(im_file).stem}_PRE_sc{scene_index+1}_histo.png"
    file_list.append(f1)
    file_list.append(f2)
    
    ######################################################################################
    busy_status_var.set('BUSY................: prechecking ' + im_file + ' / scene ' + str(scene_index+1))
    busyBar.update()
    root.update_idletasks()
    ######################################################################################
    
    
    rows =({"Filename": im_file,
            "Software": software,
           "Scene": scene_index+1,
           "Scale factor": scale_factor,        
           "Tissue Threshold": tissue_threshold,
           "DAB Threshold": dab_threshold,
           "DAB OD Threshold": dab_od_thresh,
           "Otsu threshold for tissue": otsu_thresh_tissue,
           "Valley threshold for tissue": valley_thresh_tissue,
           "Otsu threshold for DAB": otsu_thresh_dab,
           "Valley threshold for DAB": valley_thresh_dab,
           "µm per pixel": pixel_scaling,
           "xmin": xmin,
           "xmax": xmax,
           "ymin": ymin,
           "ymax": ymax,
           ###"Scene height factor": ymax-ymin,
           "Scene width": scene_w,
           "Scene width used": xmax-xmin,
           "Scene height": scene_h,
           "Scene height used": ymax-ymin,
           "Tile size": tile_size,
           "Minimal tissue size (to exclude granular artifacts on edge tiles)": min_tissue_size,
           "Minimal cell size (to exclude artefacts too small to be considered a cell)": min_cell_size,
           "total number of tiles": num-1,
           "DAB positive pixels": dab_pos,
           "tissue positive pixels": tissue_pos,
           "% of DAB positive pixels": dab_perc})
    

    excel_file = os.path.join(os.getcwd(), f"{Path(im_file).stem}_PRE_sc{scene_index+1}.xlsx")
    
    
    with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
        pd.DataFrame(list(rows.items()), columns=["Name", "Value"]).to_excel(writer, sheet_name="Info", index=False)
        
    busy_status_var.set('')
    root.update_idletasks()
    busyLabel.forget()
    
    return file_list






# -----------------------------------------------------------------------
# -----------------------------------------------------------------------
# Pre-Check function with downscaled total images for threshold screening
# -----------------------------------------------------------------------
# -----------------------------------------------------------------------


def pre_check_low_res_fast(file, dab_threshold = 190, tissue_threshold = 185, scene_index=0,
                      scale_factor = 0.05, tile_size=2000, min_cell_size=300, min_tissue_size =50, xmin = None, xmax = None, ymin = None, ymax = None,
                      tissue_threshold_type = None, dab_threshold_type = None, ignore_black=False,
                      thresh_cutoff_lower = 2, thresh_cutoff_upper = 245):
    """
    low-resolution pre-check of the image, to select appropriate thresholds
    :param file: file to be processed
    :param dab_threshold: threshold for discriminating DAB positive vs negative pixels
    :param tissue_threshold: threshold for discriminating between background and tissues
    :param scale_factor: scaling factor to downscale the image
    :param tile_size: dimensions of the tiles, in which the image will be separated (in pixels)
    :param xmin: left boundary if only a selection of the image should be analyzed
    :param xmax: right boundary if only a selection of the image should be analyzed
    :param ymin: upper boundary if only a selection of the image should be analyzed
    :param ymax: lower boundary if only a selection of the image should be analyzed
    """
    czi = CziFile(file)


    #load image with defined scene boundaries
    #adjust scene_w_factor and scene_h_factor if you want to select only a part of the scene
    scene_boxes = czi.get_all_scene_bounding_boxes()
    #scene_index defines which scene is used
    if scene_index in scene_boxes.keys():
        bbox_scene = scene_boxes[scene_index]
    else:
        showinfo('Info', f"Scene {scene_index+1} not found in {file}")
        ###print(f"Scene {scene_index+1} not found in {file}")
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


    #fallback for large images:
    total_pixel = scene_w_used*scene_h_used
    if total_pixel*scale_factor > 3E9*0.05:
        scale_factor_new = round(3E9*0.05/total_pixel, 3)
        #verify that tiles don't get too small:
        if tile_size*scale_factor_new > 4:
            scale_factor = scale_factor_new

    try:
        rgb = load_czi_tile(czi, bbox=tile_bbox, scale_factor=scale_factor)
    except Exception as e:
        print(f"Error loading file: {e}")


    # ---------------------------------------------------------
    # Generate Tissue Mask
    # ---------------------------------------------------------
    tissue_gray = np.mean(rgb, axis=-1, dtype=np.float32)
    
    if ignore_black == True:
        tissue_gray[tissue_gray == 0] = 255  
    

    #generate mask
    tissue_mask = tissue_gray <= tissue_threshold
    
    #generate histogram
    hist_tissue, bins_tissue = np.histogram(tissue_gray, bins=256, range=(0, 256))
                              

    #remove small objects from tissue mask
    min_tissue_size_reduced = round(min_tissue_size*scale_factor*scale_factor)
    tissue_mask = remove_small_objects(tissue_mask, max_size=min_tissue_size_reduced)
    
    
    # ---------------------------------------------------------
    # DAB mask 
    # ---------------------------------------------------------
   
    # Colour deconvolution after Ruifrok & Johnston in the H-DAB basis:
    # third vector = H x DAB, orthogonal by construction. 
    dab_od = AF.dab_od_channel(rgb)
    dab_od_thresh = AF.OD_FOR_GREY[int(round(dab_threshold))]
    dab_mask = dab_od > dab_od_thresh
    dab_mask[tissue_mask == 0] = 0
   
    #remove small objects from dab mask
    min_cell_size_reduced = round(min_cell_size*scale_factor*scale_factor)
    dab_mask = remove_small_objects(dab_mask, max_size=min_cell_size_reduced)

    # ---------------------------------------------------------
    # calculate percentage of DAB-positive cells
    # ---------------------------------------------------------
    
    dab_pos = np.count_nonzero(dab_mask)
    tissue_pos = np.count_nonzero(tissue_mask)
    if tissue_pos > 0:
        dab_perc = round(dab_pos*100/tissue_pos,4)
    else:
        dab_perc = 'NA'
    
    return dab_perc




# -------------------------------------------------------------------------
# ---------------------------------------------------------
# Tile-Script CZI
# ---------------------------------------------------------
# -------------------------------------------------------------------------


def tile_analysis(win_os,sample_path,file, root, pb, label, status_var, all_loop = True,dab_threshold = 190, tissue_threshold = 185, 
                  scale_factor = 1, scene_index=0, figure_scale=0.2, 
                  tile_size=2000, min_cell_size=300, min_tissue_size =50, edge_ratio=0.05, lim_factor = 0.001, 
                  xmin=None, xmax=None, ymin=None, ymax=None, 
                  save_indiv_fig=False, ignore_black=False, edge_def="corner", ovl_col = 'red', software= 'NA'):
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
    :param min_cell_size: minimal size (in pixel) for objects to be considered as "cells". If smaller, pixels are likely due to artefacts 
                          or background and will be removed within DAB-mask generation
    :param min_tissue_size: minimal size (in pixel) for objects to be considered as "tissue". If smaller, pixels are likely due to artefacts 
                          or background and will be removed within tissue-mask generation
   
    """
   
    """
    define filename, threshold for dab and tissue, factors to reduce the scene width and height (optional),
    scaling factor for the whole analysis, scene index and tile size, scaling factor for the final overview image
    path to excel file for tile exclusion and minimal cell size to remove small artefacts in DAB mask
    """
    
    st_time = time.perf_counter()
    starttime = datetime.datetime.now()
    czi = CziFile(file)
    dims = czi.dims
    size = czi.size
    dims_shape =czi.get_dims_shape()
    mosaic = czi.is_mosaic()

    pb.pack(padx=20, pady=10, fill = tk.X)
    label.pack()
    root.update_idletasks()
    status_var.set('Let us begin')
    root.update_idletasks()
    
    
    file_list = []

    rows = []
    
    pp = Path(file) 
    im_file = pp.name   ### local name of the image file with its extension


    #get scaling
    root = czi.meta  # already XML element!

    pixel_scaling = None
    
    try:
        scaling = {}
        for dist in root.findall(".//Scaling/Items/Distance"):
            axis = dist.attrib.get("Id")
            value = float(dist.find("Value").text)
            scaling[axis] = value * 1e6  # meter → µm
    
        pixel_scaling = scaling['X']
    
    except (AttributeError, TypeError, ValueError, KeyError):
    
        try:
            # --- Fallback for alternative structure in czi file ---
            value = root.find(".//Scaling/Items/Distance[@Id='X']/Value")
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

    if scene_index not in scene_boxes:
        showwarning('Error',
                    f"{im_file}: scene {scene_index+1} does not exist "
                    f"(file has {len(scene_boxes)} scene(s))")
        return None, None, [], {}, []
    bbox_scene = scene_boxes[scene_index]

    #get the scene width and height
    scene_w, scene_h = bbox_scene.w, bbox_scene.h
    pad = AF.tile_pad(min_cell_size, min_tissue_size, scale_factor)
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

    scale = figure_scale*scale_factor
    h_scaled = max(1, int(round(scene_h_used*scale)))
    w_scaled = max(1, int(round(scene_w_used*scale))) 
    mosaic_rgb = np.zeros((h_scaled, w_scaled, 3), dtype=np.uint8)
    mosaic_tissue_mask = np.zeros((h_scaled, w_scaled), dtype=bool)
    mosaic_dab_mask = np.zeros((h_scaled, w_scaled), dtype=bool)
    mosaic_grid_rgb = np.zeros((h_scaled, w_scaled,  3), dtype=np.uint8)


    #generate row-list for storage of relevant data for excel file
    rows = []
    #loop through tiles
    i=0 # tile number
   
    len_y = len(y_tiles)
    len_x = len(x_tiles)
    all_tiles = len_y * len_x
    pb['maximum'] = all_tiles
    pb['value'] = 0
 
   
    hist_tissue_total = []
    hist_dab_total =[]
    sum_hist_tissue_central = np.zeros(256).astype(np.int64)
    sum_hist_tissue_all = np.zeros(256).astype(np.int64)
    sum_hist_dab_central = np.zeros(256).astype(np.int64)
    sum_hist_dab_all = np.zeros(256).astype(np.int64)
    central_tile_count = 0
    coord_empty = []
    edge_tiles = []
    skipped_tiles = []

    
    pb.update()
    for y_pos, y in enumerate(y_tiles, start = 1):
        for x_pos, x in enumerate(x_tiles, start = 1):
            i += 1

            if pb['value'] < all_tiles: ### 100: ##len_x * len_y:
                pb['value'] += 1 ### 10
            else:
                pb['value'] = 0
                
            ptext = file + ": scene " + str(scene_index+1) + ': ' + "processing tile  " + str(i) + "/" +  str(all_tiles)
            status_var.set(ptext + ": y-position:" + f"{y_pos}/{len_y}  /  " + "x-position:" + f"{x_pos}/{len_x}")
            
            pb.update()
            

            # determine tile size exactly
            w_tile = min(tile_size, scene_w_used - x)
            h_tile = min(tile_size, scene_h_used - y)
   
            # read the tile with an overlap, clipped to the scene
            bx = bbox_scene.x + xmin + x
            by = bbox_scene.y + ymin + y
            px0, py0 = max(bbox_scene.x, bx - pad), max(bbox_scene.y, by - pad)
            px1 = min(bbox_scene.x + scene_w, bx + w_tile + pad)
            py1 = min(bbox_scene.y + scene_h, by + h_tile + pad)
            off_x, off_y = bx - px0, by - py0
            core = (slice(off_y, off_y + h_tile), slice(off_x, off_x + w_tile))

            tile_bbox = (px0, py0, px1 - px0, py1 - py0)

            # ---------------------------------
            # load tile
            # ---------------------------------
            try:
                rgb = load_czi_tile(czi, bbox=tile_bbox, scale_factor=scale_factor)
            except Exception as e:
                print(f"Error loading tile {i} at x={x}, y={y}: {e}")
                skipped_tiles.append((i, x, y))
                continue
            # ---------------------------------------------------------
            # Generate Tissue Mask
            # ---------------------------------------------------------

            #generate grayscale image
            tissue_gray = np.mean(rgb, axis=-1, dtype=np.float32)

            # the emptiness test belongs to the core, not to the overlap
            if not tissue_gray[core].any():
                coord_empty.append((x,y))
                continue

            if ignore_black == True:
                tissue_gray[tissue_gray == 0] = 255

            #generate mask
            tissue_mask = tissue_gray <= tissue_threshold
            #remove small objects from tissue mask
            tissue_mask = remove_small_objects(tissue_mask, max_size=min_tissue_size)
            

          
            
           
            # ---------------------------------------------------------
            # DAB mask 
            # ---------------------------------------------------------
           
            # Colour deconvolution after Ruifrok & Johnston in the H-DAB basis:
            # third vector = H x DAB, orthogonal by construction. 
            dab_od = AF.dab_od_channel(rgb)
            dab_od_thresh = AF.OD_FOR_GREY[int(round(dab_threshold))]
            dab_mask = dab_od > dab_od_thresh
            dab_mask[tissue_mask == 0] = 0
           
            #remove small objects
            dab_mask = remove_small_objects(dab_mask, max_size=min_cell_size)
            
            # -----------------------------------------------------
            # discard the overlap — everything below describes the core
            # -----------------------------------------------------
            rgb         = rgb[core]
            tissue_gray = tissue_gray[core]
            tissue_mask = tissue_mask[core]
            dab_mask    = dab_mask[core]
            dab_od      = dab_od[core]

            if edge_def == "corner":
                if has_almost_white_border(tissue_mask, edge_ratio, lim_factor):
                    tile_type = "edge tile"
                    edge_tiles.append(i)
                else:
                    tile_type = "central tile"
                    central_tile_count += 1

            elif edge_def == "ratio":
                tissue_fraction = np.count_nonzero(tissue_mask) / tissue_gray.size
                if tissue_fraction < 1-edge_ratio:
                    tile_type = "edge tile"
                    edge_tiles.append(i)
                else:
                    tile_type = "central tile"
                    central_tile_count += 1
                    
            ##############################
            ######### Histograms #########
            ##############################
            #generate list of all tissue histograms
            hist_tissue, bins_tissue = np.histogram(tissue_gray, bins=256, range=(0, 256))
            hist_tissue_total.append((hist_tissue, bins_tissue, (x, y, i)))
           
            
            #sum up central tile tissue histograms
            if tile_type == "central tile":
                sum_hist_tissue_central += hist_tissue
            sum_hist_tissue_all += hist_tissue
           
            #generate list of all dab histograms
            hist_dab = np.histogram(-dab_od, bins=AF.NEG_OD_EDGES)[0]
            bins_dab = AF.HIST_BINS   
            hist_dab_total.append((hist_dab, bins_dab, (x, y, i)))
           
            
            #sum up central dab tissue histograms
            if tile_type == "central tile":
                sum_hist_dab_central += hist_dab
            sum_hist_dab_all += hist_dab
            ##############################
            
           
            ##############################
            ######### Mosaic Images #########
            ##############################                
           
                
            # -----------------------------
            # Reduced images for mosaics
            # -----------------------------
        
            h_red = max(1, int(round(rgb.shape[0] * figure_scale)))
            w_red = max(1, int(round(rgb.shape[1] * figure_scale)))
        
            rgb_reduced = downscale_rgb(rgb, h_red, w_red)
        
            tissue_mask_reduced = resize(
                tissue_mask.astype(np.uint8),
                (h_red, w_red),
                anti_aliasing=False,
                preserve_range=True,
                order=0
            ).astype(bool)
            
            dab_mask_reduced = resize(
                dab_mask.astype(np.uint8),
                (h_red, w_red),
                anti_aliasing=False,
                preserve_range=True,
                order=0
            ).astype(bool)
            
            
            #add tile number
            
            grid_rgb_reduced = draw_tile_number_on_rgb(
                win_os,
                rgb_reduced=rgb_reduced,
                tile_id=i,
                tile_type=tile_type,
                figure_scale=scale
            )
            
            #add to mosaics:
                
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
        
            paste_tile(mosaic_rgb, rgb_reduced, x, y, scale)
            paste_tile(mosaic_grid_rgb, grid_rgb_reduced, x, y, scale)
            paste_tile(mosaic_tissue_mask, tissue_mask_reduced, x, y, scale)
            paste_tile(mosaic_dab_mask, dab_mask_reduced, x, y, scale)
        


            # ---------------------------------------------------------
            # calculate percentage of DAB-positive cells
            # ---------------------------------------------------------
           
            dab_pos = np.count_nonzero(dab_mask)
            tissue_pos = np.count_nonzero(tissue_mask)
            if tissue_pos > 0:
                dab_perc = round(dab_pos*100/tissue_pos,4)
            else:
                dab_perc = "NA"
               
            row =({"filename": im_file,
                   "scene": scene_index+1,
                   "x-position": x,
                   "y-position": y,
                   "x-position (original pixel)": xmin+x,
                   "y-position (original pixel)": ymin+y,
                   "Tilenumber": i,
                   "Tiletype": tile_type,
                   "Tissue Threshold": tissue_threshold,
                   "DAB Threshold": dab_threshold,
                   "DAB OD Threshold": dab_od_thresh,
                   "Tile size": tile_size,
                   "Tile height used": h_tile,
                   "Tile width used": w_tile,
                   "DAB positive pixels": dab_pos,
                   "tissue positive pixels": tissue_pos,
                   "% of DAB positive tissue": dab_perc})
           
            rows.append(row)
            del rgb, tissue_gray
            del dab_od
            del tissue_mask, dab_mask
                
    if len(rows) == 0:
        print(f"{im_file}, scene {scene_index+1}: no usable tile - scene skipped",
              flush=True)
        plt.close('all')
        return None, None, [], {}, []
    #generate dataframe
    df_samples = pd.DataFrame(rows)
    

    # ---------------------------------------------------------
    # Overlays
    # ---------------------------------------------------------
    mosaic_dab_overlay = AF.make_overlay_uint8(
        rgb_uint8=mosaic_grid_rgb,
        mask_bool=mosaic_dab_mask,
        color=  ovl_col, ### (255, 0, 0),
        alpha=0.5
    )

    mosaic_tissue_overlay = AF.make_overlay_uint8(
        rgb_uint8=mosaic_grid_rgb,
        mask_bool=mosaic_tissue_mask,
        color=ovl_col, ### (255, 0, 0),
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
  

    fig.suptitle(f'File "{im_file}"\nscene {scene_index+1}\nTile analysis\nTissue threshold = {tissue_threshold}\nDAB threshold = {dab_threshold}', 
                 fontweight='bold', fontsize=sup_title_fontsize)


    # summed histograms
    

    fs1 = 14
    fs2 = 12
    fs3 = 8

        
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
        "CZI-dimensions": dims,
        "CZI-size": size,
        "CZI-dimension": dims_shape,
        "Mosaic image?": mosaic,
        "Analysis started": starttime,
        "Analysis finished": endtime,
        "Analysis duration in seconds": round(e_time-st_time,1),
        "Tissue Threshold": tissue_threshold,
        "DAB Threshold": dab_threshold,
        "DAB OD Threshold": dab_od_thresh,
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
        "Tile overlap for size filter": pad,

        "Ratio for edge tiles": edge_ratio,
        "Minimal tissue size (to exclude granular artifacts on edge tiles)": min_tissue_size,
        "Minimal cell size (to exclude artefacts too small to be considered a cell)": min_cell_size,
        "Sample path for storage": sample_path,
        "Edge ratio": edge_ratio, 
        "Lim factor": lim_factor, 
        "Central tile count": central_tile_count,
        "Edge tile count": len(edge_tiles),
        "Skipped tiles": len(skipped_tiles),
        "Workers used": "single processing",
        "Tissue positive pixels (all tiles)": tissue_all,
        "Tissue positive pixels (central tiles)": tissue_central,
        "DAB positive pixels (all tiles)": dab_all,
        "DAB positive pixels (central tiles)": dab_central,
        "% of DAB positive pixels (all tiles)": dab_all_perc,
        "% of DAB positive pixels (central tiles)": dab_central_perc
        }

       
    
    scene_index_file = info_dict["Scene"]   #### swg
    
    
    
    excel_file = os.path.join(os.getcwd(), Path(im_file).stem + f"_sc{scene_index_file}_analysis.xlsx")
    
    
    with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
        pd.DataFrame(list(info_dict.items()), columns=["Name", "Value"]).to_excel(writer, sheet_name="Info", index=False)
        df_samples.to_excel(writer, sheet_name="Data", index=False)


    #save figures
    fig.savefig(f"{Path(im_file).stem}_sc{scene_index_file}_overview.png", dpi=300)
    
    f1 = f"{Path(im_file).stem}_sc{scene_index_file}_overview.png"
   
    sum_histo_fig.savefig(f"{Path(im_file).stem}_sc{scene_index_file}_histoSum.png", dpi=300)
    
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
        showinfo('Info', f"individual figures save to {fig_dir}")
        ###print(f"individual figures save to {fig_dir}")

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


def determineThreshold(dab_start, accErr, ctrlPath,scale_factor_pre, root, pb, pblabel, pb_status_var, *, 
                       tissue_threshold, min_cell_size, min_tissue_size, ignore_black):
    ### notice current dir and go back after this function
    
    dirBefore = os.getcwd()
    
    os.chdir(ctrlPath)
    dab_threshold_final = dab_start
    dab_threshold = dab_start
    accepted_error = accErr
    dab_perc = 0

    pblabel.pack()
    root.update_idletasks()
    pb_status_var.set('Let us begin')
    root.update_idletasks()
    
    while dab_perc < accepted_error and dab_threshold < 255:   
        dab_perc_dict = {}
        for filename in os.listdir(ctrlPath):
            if not filename.endswith(".czi"):
                continue
            czi = CziFile(filename)
            scene_boxes = czi.get_all_scene_bounding_boxes()
            
            roi_sel = False
            
            
            res = AF.checkROI(filename)
            if len(res) > 0:
                x0 = res[0]
                x1 = res[1]
                y0 = res[2]
                y1 = res[3]
                roi_sel = True

            pb_status_var.set(f"{filename}: scenes: {','.join(str(k+1) for k in scene_boxes)}")
            pb.update()
            for s in scene_boxes.keys():

                if roi_sel:
                    dab_perc_running = pre_check_low_res_fast(filename, scene_index=s,
                                                  scale_factor=scale_factor_pre, dab_threshold = dab_threshold, 
                                                  tissue_threshold=tissue_threshold, min_cell_size=min_cell_size, min_tissue_size=min_tissue_size,
                                                  ignore_black=ignore_black,
                                                  xmin = x0, xmax = x1,
                                                  ymin = y0, ymax = y1)
                else:
                    dab_perc_running = pre_check_low_res_fast(filename, scene_index=s,
                                                  scale_factor=scale_factor_pre, dab_threshold = dab_threshold,
                                                  tissue_threshold=tissue_threshold, min_cell_size=min_cell_size, min_tissue_size=min_tissue_size,
                                                  ignore_black=ignore_black)
                    
                dab_perc_dict[dab_perc_running] = filename + f" scene{s+1}"
                pb_status_var.set(f"{dab_perc_running}% DAB positive pixels with DAB-threshold of {dab_threshold} in {filename} scene{s+1}")
                pb.update()
                
        dab_perc = max(dab_perc_dict.keys())
        dab_threshold = dab_threshold + 1
    for value in dab_perc_dict.keys():
        if value >= accepted_error:
            dab_threshold_final = dab_threshold-2
            pb_status_var.set(f"Accepted error rate exceeded with DAB-threshold of {dab_threshold-1} in {dab_perc_dict[value]}. \
                              DAB-threshold set to {dab_threshold_final}")
            pb.update()    
    os.chdir(dirBefore)
    
    
    return dab_threshold_final


