# -*- coding: utf-8 -*-
## CZI_worker.py — worker script for tile processing of CZI image files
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
###from skimage.color import separate_stains, rgb2gray
###from skimage.color.colorconv import hdx_from_rgb

from skimage.morphology import remove_small_objects

from aicspylibczi import CziFile

from PIL import Image, ImageDraw, ImageFont

from skimage.transform import resize

import matplotlib as mpl
import ALL_FUNC as AF

mpl.rcParams['savefig.directory'] = '.'

#colors
midnight = '#072643'
methylene = '#64ade1'
aerospace = '#d54828'
apricot = '#f19c77'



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
    #else:
        #print("More than one Z-layer")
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


# ---------------------------------------------------------
# Draw  dashed grid of overview images
# ---------------------------------------------------------
def draw_grid(img, spacing=50, color=(0, 0, 0), thickness=1):
    """
    Draws grid onto image for pre-check procedure
    :param img: NumPy-Array (RGB)
    :param spacing: distance between grid lines in pixels
    :param color: grid color
    :param thickness: grid thickness
    """
    
    img2 = img.copy()


    pil_img = Image.fromarray(img2)
    draw = ImageDraw.Draw(pil_img)


    height, width = img2.shape[:2]


    # Vertikale Linien
    for x in range(0, width, spacing):
        draw.line([(x, 0), (x, height)], fill=color, width=thickness)


    # Horizontale Linien
    for y in range(0, height, spacing):
        draw.line([(0, y), (width, y)], fill=color, width=thickness)


    return np.array(pil_img)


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



GLOBAL_CFG = None
GLOBAL_CZI = None

def init_worker(cfg):
    global GLOBAL_CFG
    global GLOBAL_CZI

    GLOBAL_CFG = cfg
    GLOBAL_CZI = CziFile(cfg["file"])


def process_tile_parallel_worker(task):
    """
    Worker function for multiprocessing.
    Must live in a separate importable module on Windows.
    """
    file = GLOBAL_CFG["file"]
    scene_index = GLOBAL_CFG["scene_index"]
    win_os = GLOBAL_CFG["win_os"]
    xmin = GLOBAL_CFG["xmin"]
    xmax = GLOBAL_CFG["xmax"]
    ymin = GLOBAL_CFG["ymin"]
    ymax = GLOBAL_CFG["ymax"]
    tile_size = GLOBAL_CFG["tile_size"]
    edge_ratio = GLOBAL_CFG["edge_ratio"]
    lim_factor = GLOBAL_CFG["lim_factor"]
    tile_id = GLOBAL_CFG["tile_id"]
    dab_threshold = GLOBAL_CFG["dab_threshold"]
    tissue_threshold = GLOBAL_CFG["tissue_threshold"]
    scale_factor = GLOBAL_CFG["scale_factor"]
    figure_scale = GLOBAL_CFG["figure_scale"]
    min_cell_size = GLOBAL_CFG["min_cell_size"]
    min_tissue_size = GLOBAL_CFG["min_tissue_size"]
    edge_def = GLOBAL_CFG["edge_def"]
    ignore_black = GLOBAL_CFG["ignore_black"]
    pad = GLOBAL_CFG["pad"]
    scene_x = GLOBAL_CFG["scene_x"]
    scene_y = GLOBAL_CFG["scene_y"]
    scene_w = GLOBAL_CFG["scene_w"]
    scene_h = GLOBAL_CFG["scene_h"]
    
    x = task["x"]
    y = task["y"]
    
    tile_id = task["tile_id"]
    w_tile = task["w_tile"]
    h_tile = task["h_tile"]
    tile_bbox = task["tile_bbox"]
    scale = figure_scale*scale_factor
    try:

        # read the tile with an overlap, clipped to the scene
        bx, by, bw, bh = tile_bbox
        px0, py0 = max(scene_x, bx - pad), max(scene_y, by - pad)
        px1 = min(scene_x + scene_w, bx + bw + pad)
        py1 = min(scene_y + scene_h, by + bh + pad)
        off_x, off_y = bx - px0, by - py0
        core = (slice(off_y, off_y + bh), slice(off_x, off_x + bw))
        
        rgb = load_czi_tile(
            GLOBAL_CZI,
            bbox=(px0, py0, px1 - px0, py1 - py0),
            scale_factor=scale_factor,
            scene_index=scene_index
        )
        
        # ---------------------------------------------------------
        # Generate Tissue Mask
        # ---------------------------------------------------------
        
        #generate grayscale image
        tissue_gray = np.mean(rgb, axis=-1, dtype=np.float32)
        
        # the emptiness test belongs to the core, not to the overlap
        if not tissue_gray[core].any():
            return {
                "success": True,
                "empty": True,
                "tile_id": tile_id,
                "x": x,
                "y": y,
                "w_tile": w_tile,
                "h_tile": h_tile,
            }
        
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
            
        # ---------------------------------------------------------
        # discard the overlap — from here on everything describes the core
        # ---------------------------------------------------------
        rgb         = rgb[core]
        tissue_gray = tissue_gray[core]
        tissue_mask = tissue_mask[core]
        dab_mask    = dab_mask[core]
        dab_od      = dab_od[core]

        if edge_def == "corner":
            if has_almost_white_border(tissue_mask, edge_ratio, lim_factor):
                tile_type = "edge tile"
                is_central = False
            else:
                tile_type = "central tile"
                is_central = True

        elif edge_def == "ratio":
            tissue_fraction = np.count_nonzero(tissue_mask) / tissue_gray.size
            if tissue_fraction < 1-edge_ratio:
                tile_type = "edge tile"
                is_central = False
            else:
                tile_type = "central tile"
                is_central = True
        # -----------------------------
        # Histograms
        # -----------------------------
        hist_tissue, bins_tissue = np.histogram(tissue_gray, bins=256, range=(0, 256))
        hist_dab = np.histogram(-dab_od, bins=AF.NEG_OD_EDGES)[0]
        bins_dab = AF.HIST_BINS   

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
            tile_id=tile_id,
            tile_type=tile_type,
            figure_scale=scale
        )

        # -----------------------------
        # Tile metrics
        # -----------------------------
        dab_pos = int(np.count_nonzero(dab_mask))
        tissue_pos = int(np.count_nonzero(tissue_mask))

        if tissue_pos > 0:
            dab_perc = round(dab_pos * 100 / tissue_pos, 4)
        else:
            dab_perc = "NA"

        row = {
            "filename": file,
            "scene": scene_index + 1,
            "x-position": x,
            "y-position": y,
            "x-position (original pixel)": xmin+x,
            "y-position (original pixel)": ymin+y,
            "Tilenumber": tile_id,
            "Tiletype": tile_type,
            "Tissue Threshold": tissue_threshold,
            "DAB Threshold": dab_threshold,
            "DAB OD Threshold": dab_od_thresh,
            "Tile size": tile_size,
            "Tile height used": h_tile,
            "Tile width used": w_tile,
            "DAB positive pixels": dab_pos,
            "tissue positive pixels": tissue_pos,
            "% of DAB positive tissue": dab_perc
        }

        return {
            "success": True,
            "empty": False,
            "tile_id": tile_id,
            "x": x,
            "y": y,
            "w_tile": w_tile,
            "h_tile": h_tile,
            "tile_type": tile_type,
            "is_central": is_central,
            "row": row,
            "hist_tissue": hist_tissue,
            "bins_tissue": bins_tissue,
            "hist_dab": hist_dab,
            "bins_dab": bins_dab,
            "rgb_reduced": rgb_reduced,
            "grid_rgb_reduced": grid_rgb_reduced,
            "tissue_mask_reduced": tissue_mask_reduced,
            "dab_mask_reduced": dab_mask_reduced,
        }

    except Exception as e:
        return {
            "success": False,
            "empty": False,
            "tile_id": tile_id,
            "x": x,
            "y": y,
            "w_tile": w_tile,
            "h_tile": h_tile,
            "error": str(e)
        }