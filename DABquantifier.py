# -*- coding: utf-8 -*-
## DABquantifier.py — Main GUI script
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



PROGRAM_NAME = "DABquantifier"
software_version = "v1.5"
COPYRIGHT_YEARS = "2026"
COPYRIGHT_HOLDERS = (
"F. Schweiggert",
"J. Schweiggert",
)
HOLDERS = " & ".join(COPYRIGHT_HOLDERS)
PROJECT_URL = "https://github.com/joerg-swg/DABquantifier"
LICENSE_URL = "https://www.gnu.org/licenses/gpl-3.0.html"
CONTACT_EMAIL = "joerg.schweiggert@gmail.com"

software = PROGRAM_NAME + '_' + software_version

import os
import sys
from pathlib import Path


def _set_mpl_cache_dir():
    """Give matplotlib a persistent cache directory.

    PyInstaller's runtime hook sets MPLCONFIGDIR to a temporary directory
    that is new on every start, so the font cache is rebuilt every time.
    We therefore overwrite the variable instead of respecting it.
    """
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")
    target = Path(base) / "DABquantifier" / "matplotlib"
    try:
        target.mkdir(parents=True, exist_ok=True)
        os.environ["MPLCONFIGDIR"] = str(target)
    except OSError:
        pass          # fall back to matplotlib's own default


_set_mpl_cache_dir()


import tkinter as tk

from tkinter import ttk
from tkinter import filedialog as fd

from tkinter.messagebox import showinfo, askquestion, showwarning, showerror
from tkinter import scrolledtext

from tkinter.ttk import Style
from tkinter import font

from aicspylibczi import CziFile
import openslide

import CZI_FUNC as CZ
import OSL_FUNC as OSL
import ALL_FUNC as AF
import summarize_CZI as SUM_CZI
import summarize_OSL as SUM_OSL
from first_run import run_startup_notice

from matplotlib import pyplot as plt

import platform
import json
import time
import subprocess


bs = platform.system()
win_os = True

startdir = os.getcwd()
path2CZItile_ex=os.path.abspath("CZI_tile_executor.py")   ### absolute path to parallel CZI tile executor
path2OSLtile_ex=os.path.abspath("OSL_tile_executor.py")   ### absolute path to parallel OSL tile executor

pp = Path(startdir)

parent_dir = pp.parent

#print('startdir:',startdir)
#print('path to CZI_tile_executor.py: ', path2CZItile_ex)
#print('path to OSL_tile_executor.py: ', path2OSLtile_ex)

if (bs == 'Darwin'):
    win_os = False
else:
    win_os = True

window = None

def gui_main():
    
    
    win = tk.Tk()
    
    label_width = 15
    label_font = font.Font(weight="bold")
    
    def resource_path(relpath):
        try:
            base = sys._MEIPASS
        except Exception:
            base = os.path.abspath(".")
        return os.path.join(base, relpath)
    
    if win_os:
        win_geom = "950x770" ### width x height
        fs_entry = ('Arial', 10)
        fs_text = ('Courier', 8)
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DABquantifier")
        icon = tk.PhotoImage(file=resource_path("dab_icon.png"))
        win.iconphoto(True, icon)
        
    else:
        win_geom = "1250x850"        
        fs_entry = ('Arial', 16)
        fs_text = ('Courier', 12)

    win.geometry(win_geom)  ### width x height
    win.title(f'{PROGRAM_NAME} {software_version}')
    
    # main
    gui = tk.Frame(win)
    gui.pack(fill=tk.BOTH, expand=1)
    
    # canvas
    xroot = tk.Canvas(gui)
    xroot.pack(side=tk.LEFT, fill=tk.BOTH, expand=1)
    
    # scrollbar
    xroot_scrollbar = tk.Scrollbar(gui, orient=tk.VERTICAL, command=xroot.yview)
    xroot_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    # configure the canvas
    xroot.configure(yscrollcommand=xroot_scrollbar.set)
    xroot.bind(
        '<Configure>', lambda e: xroot.configure(scrollregion=xroot.bbox("all"))  ### event configure: size has changed
    )
    
    root = tk.Frame(xroot)
    
    window = None    ### for enter / leave mouse events
    
    
    imTypes = [('CARL ZEISS', 'czi'), ('Leica', 'scn'), ('Hamamatsu', 'ndpi'), ('Aperio', 'svs'), ("3DHistech", 'mrxs')]
    
    label_font = font.Font(weight="bold")
        
    sel_image = tk.StringVar()
    sel_image.set('other')
    
    loop_meth = tk.IntVar()
    loop_meth.set(0)
    
    ign_excl = tk.IntVar()
    ign_excl.set(1)
    
    save_indiv_fig = tk.IntVar()
    save_indiv_fig.set(0)
    
    ignore_black = tk.IntVar()
    ignore_black.set(0)
    
    msg = tk.StringVar()    ### used to present messages
    msg.set('..........................')   ### default
    
    msg_wait = tk.StringVar()    ### used to present messages
    msg_wait.set('..........................')   ### default
    
    
    global sample_path   ### path to the directory where scan image files (original scans) are stored; 
                         ### there are somme file with special infos like ROI
    
    global out_path ### path where figures and other result files will be stored, 
                    ### default: same as sample_path 
    
    global filename    ### should be a pathname
    
    global image_file   ####should be a local filename
    
    global image_name   ### like image_file but no extension
    
    global image_suffix  ### eg. '.czi' (notice the dot)
    
    global image_type   ### eg. 'czi'
    
    global other_types
    
    global default_params
    
    
    default_params = {"DAB_thres" : 190, "Tissue_thres" : 190, "limit_factor" : 0.001, "scale_factor_pre" : 0.05, "scene_index" : 1, 
              "figure_scale" : 0.2, "tile_size" : 500, "min_cell_size" : 300, "min_tissue_size" : 50, "edge_ratio" : 0.05, "edge_def" : 'corner',
              'overlay_color' : 'red', 'scalebar_color' : 'black', "ignore_black": 0              
              }
    
    
    other_types = ['svs','tif','avs', 'dcm', 'ndpi', 'vms', 'vmu', 'scn', 'mrxs', 'tiff', 'svslide', 'bif']
    all_types = other_types + ['czi']

    
    im_scene_roi = {}  ### key: [imagefile,scene], value = [x0,x1,y0,y1]
    
    scale_factor_pre = 0.05
    scale_factor_tile = 1
    limit_factor = 0.001 ###e_14
    figure_scale = 0.2   
    
    image_type = ''   
    
    image_file = '' ###none selected / defined
    
    sample_path = ''
    
    children = []          ### running executor subprocesses

    def stop_children():
        """Terminate running executor subprocesses"""
        for p in list(children):
            if p.poll() is not None:      ### schon beendet
                continue
            try:
                if os.name == 'nt':
                    ### /T takes workers of ProcessPoolExecutor along,
                    ### a simple kill() would leave them orphaned
                    subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)],
                                   capture_output=True,
                                   creationflags=0x08000000)   ### CREATE_NO_WINDOW
                else:
                    p.terminate()
                    try:
                        p.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        p.kill()
            except Exception as e:
                print(f"could not stop child process {p.pid}: {e}")
        children.clear()
    
    
    filename =''
    
    sel_filevalue = tk.StringVar()    
    sel_filevalue.set('median')
    
    sel_winvalue = tk.StringVar()    
    sel_winvalue.set('mean')  
    
    sel_tilesel = tk.StringVar() 
    sel_tilesel.set('Central')  
    
    seq_par = tk.StringVar()  
    seq_par.set('parallel')
    
    seq_par_0 = tk.StringVar()  
    seq_par_0.set('parallel')
    
    sel_edef = tk.StringVar()
    sel_edef.set('corner')
    
    sel_overlay_col = tk.StringVar()
    sel_overlay_col.set('red')
    
    sel_scalebar_col = tk.StringVar()
    sel_scalebar_col.set('black')
    
    pb_status_var = tk.StringVar()   ### for progress bar   
    busy_status_var = tk.StringVar()   ### for progress bar  
    
    window = None
    
    style = Style()   ## e.g. to change color in a button to red
    style.configure('W.TButton', font =
                   ('calibri', 16, 'bold'),
                    foreground = 'red')
    
    
    def _on_mouse_wheel(event):
        xroot.yview_scroll(-1 * int((event.delta / 120)), "units")
        
    def leave_window(event):   ### popup toplevel window when mouse leaves field
        global window
        """
        if 0 < root.winfo_pointerx() - root.winfo_rootx() < c2_1.winfo_width():
            if 0 < root.winfo_pointery() - root.winfo_rooty() < c2_1.winfo_height():
                # Mouse still over button
                return None
        """
        if window is not None:
            window.destroy()
            window = None
        
    def create_window(event,txt):  ### popup toplevel window when mouse enters field
        global window
        ### global txt1
        if window is not None:
            # The window is already open
            return None
        window = tk.Toplevel(root)
    
        window.overrideredirect(True)
        label = tk.Label(window, text=txt, bg="red", fg="white")
        label.pack()
        window.update()
        # Move the window to the cursor's
        if window is not None:
            x = root.winfo_pointerx()
            y = root.winfo_pointery()-window.winfo_height()
            window.geometry("+%i+%i" % (x+20, y+20))
            window.bind("<Leave>", leave_window)       
        
        
    def select_imdir(): ### unfiltered file read
        global sample_path
        
        global image_type
        global default_params
        
        
        ft = sel_image.get()
        
        if ft == 'czi':
            image_type = 'czi'
        elif ft != 'czi' and typeEntry.get() == '':
            showwarning('Note', 'please specify image type')
            return
        elif ft != 'czi' and not typeEntry.get() in other_types:
            showwarning('Note', 'image type must be one of ' + str(other_types))
            return
        
        else:
            image_type = typeEntry.get()
        
    
        im_path_entry.configure(state = tk.NORMAL)   ### for delete / insert
        im_path_entry.delete(0,'end')
        
        if sample_path == '':
            st_dir = 'path/to/start'
        else:
            st_dir = sample_path
        sample_path = fd.askdirectory(parent = root, initialdir = st_dir, ###'path/to/start', 
                                  title = 'Please select directory, where your images are stored')
    
    
        if sample_path == '':   ### selection was cancelled
            return

        x = im_path_entry.get() ### previous selection?
        if x != '':
            im_path_entry.delete(0,'end')
            
        im_path_entry.insert(0,sample_path)    ### NB: path name
        im_path_entry.configure(state = tk.DISABLED)  ### user should not change it, use filedialog
        
        ### collect all image files to given image type
        file_list = []
        f_len = 0
        c = 0
        for f in os.listdir(sample_path):    ### local filenames 
            if f.endswith("." + image_type):
                file_list.append(f)
                if len(f) > f_len:
                    f_len = len(f)
                c = c + 1
                
        max_length = 200-f_len
        diff =  abs(max_length -  len(str(sample_path)))
        if len(str(sample_path)) > max_length:
            showinfo('Pathlength error', f'Path to directory of images is too long (by {diff} characters).\n'
                                         'Please move image folder to a parent directory')
        else:    
            showinfo('Note', 'There are ' + str(c) + ' files(s) in chosen directory with chosen image type\n\n')
        
        
        msg.set('working directory is ' + str(sample_path) + ', and all files are stored there, may be in appropriate subdirectories')
        os.chdir(sample_path)
        

        params_jsonfile = Path(image_type + '_params.json')
        if params_jsonfile.exists():

            if askquestion('Parameters', 'Load parameters from last session?') == 'yes':
            
                with open(params_jsonfile) as f:
                    par = json.load(f)
                del_settings()
                set_params(par)
        
        e_l1.delete(0,'end')
        
        
    def set_params(params):
        # parameter files written by older versions do not carry every key
        params = {**default_params, **params}
        e_11.insert(0,params['DAB_thres'])
        e_12.insert(0,params['Tissue_thres'])
        e_14.insert(0,params['limit_factor'])
        e_15.insert(0,params['scale_factor_pre'])
        e_21.insert(0,params['scene_index'])
        e_22a.insert(0,params['figure_scale'])
        e_22.insert(0,params['tile_size'])
        e_23.insert(0,params['min_cell_size'])
        e_24.insert(0,params['min_tissue_size'])
        e_13.insert(0,params['edge_ratio'])
        sel_edef.set(params['edge_def'])
        sel_overlay_col.set(params['overlay_color'])
        ignore_black.set(int(params['ignore_black']))
        sel_scalebar_col.set(params['scalebar_color'])
        
    def get_params():
        
        par = {}
        
        par['DAB_thres'] = e_11.get()
        par['Tissue_thres'] = e_12.get()
        par['limit_factor'] = e_14.get()
        par['scale_factor_pre'] = e_15.get()
        par['scene_index'] = e_21.get()
        par['figure_scale'] = e_22a.get()
        par['tile_size'] = e_22.get()
        par['min_cell_size'] = e_23.get()
        par['min_tissue_size'] = e_24.get()
        par['edge_ratio'] = e_13.get()
        par['edge_def'] = sel_edef.get()
        par['overlay_color'] = sel_overlay_col.get()
        par['ignore_black'] = ignore_black.get()
        return par
        
    
    def select_ufile(): ### unfiltered file read
        global filename
        global image_type
        global sample_path
        global image_file
        
        ft = sel_image.get()
        ff = ('image files', '.' + image_type)  #if tif, avs or dcm is selected
        for m in imTypes:
            if m[1] == image_type:
                ff = (m[0], '.'+m[1]);
                break
        
        filetypes = (  ### other_types
            ff,
            ('All files', '*.*')
        )
        
        if sample_path == '':
            init_dir = parent_dir
        else:
            init_dir = sample_path
        filename = fd.askopenfilename(
            initialdir = init_dir,
            title='Open a file',
            filetypes=filetypes)
    
        if filename == '':   ### selection was cancelled
            return
        
        e_l1.configure(state = tk.NORMAL)
    
        pp = Path(filename)
        sp = Path(sample_path)

        fp = pp.parent
        
        if str(fp) != str(sp):
            showwarning('Error', 'Image file must be selected from image directory')
            return
        
        
        image_suffix = pp.suffix
        if image_suffix != '.' + image_type:
            showwarning('Warning', 'selected file is not of defined image type - either change image type or select file again')
            return
    
        image_file = pp.name   ### local name of image file
        
        imName = pp.stem   ### name of image
        e_l1.delete(0,'end')
        e_l1.insert(0,pp.name)
        
        exp_jsonfile = Path(imName + '_roi.json')
        no_json = True
        if image_type == 'czi':
            
            exp_jsonfile = Path(imName + '_roi.json')
        
            exp_jsonfile1 = Path(imName + '_sc1_roi.json')
            exp_jsonfile2 = Path(imName + '_sc2_roi.json')
        
            no_json = True
            txt = 'json files with ROI:\n'
            if exp_jsonfile1.exists():
                #print('There is an associated json file for scene index 1')
                txt = txt + 'scene ' + str(1) + ' specific \n'
                no_json = False
            if exp_jsonfile2.exists():
                #print('There is an associated json file for scene index 2')
                txt = txt + 'scene ' + str(2) + ' specific \n'
                no_json = False
            
            ###exp_jsonfile = Path(imName + '_roi.json')
            if exp_jsonfile.exists(): 
                txt = txt + 'older version, supposed scene 1'
                no_json = False
                
        else:
            exp_jsonfile = Path(imName + '_roi.json')
            if exp_jsonfile.exists():
                no_json = False
                txt = "there is a json file"
        e1_l1.delete(0,'end')
        e2_l1.delete(0,'end')
        e1_l2.delete(0,'end')
        e2_l2.delete(0,'end')        
            
        if not no_json:
        
            showinfo('Info', txt)
        
    
    
    def sel_files():
        global sample_path
        global image_type
        
        global im_scene_roi
        im_scene_roi = {}
        flist = []
        for filename in os.listdir(sample_path):
            pp = Path(filename)        
            if not filename.endswith("."+image_type):
                continue
            else:
                flist.append(filename) 
                
                
                
        flist.sort()   #### list of all files of selected image type
        
        ftxt = ''    ### for display in text widget
        first = True
        for fname in flist:
            pp=Path(fname)    
            imName = pp.stem
            
            if image_type == 'czi':
     
                ### get scenes:
                czi = CziFile(fname)
                scene_boxes = czi.get_all_scene_bounding_boxes()
                scene_list = list(scene_boxes.keys())
                
                if len(scene_list) ==  0:
                    print('ERROR', fname, ' has no scenes')
                    continue
                for i in scene_list:
                    exp_jsonfile = Path(imName + '_sc' + str(i+1) + '_roi.json')
                    if exp_jsonfile.exists():
                        with open(exp_jsonfile) as f:
                            roi_data = json.load(f)
                            
                        x0 = roi_data['xmin']
                        x1 = roi_data['xmax']
                        y0 = roi_data['ymin']
                        y1 = roi_data['ymax']
                        
                        im_scene_roi[fname,'scene'+str(i+1)] = [x0,x1,y0,y1]
                        
                        if not first:
                            ftxt = ftxt + '\n' +  fname + " : " + str(i+1) + ' : ' + str([x0,x1,y0,y1])
                        else:
                            ftxt = ftxt +  fname + " : " + str(i+1) + ' : ' + str([x0,x1,y0,y1])
                    else:
                        
                        im_scene_roi[fname,'sc'+str(i+1)] = []
                        if not first:
                            ftxt = ftxt + '\n' +  fname + " : " + str(i+1) + ' : ' + str([])
                        else:
                            ftxt = ftxt +  fname + " :" + str(i+1) + ' : ' + str([])
                            
                    first = False
                
            else:
                
                exp_jsonfile = Path(imName +'_roi.json')
                if exp_jsonfile.exists():
                    with open(exp_jsonfile) as f:
                        roi_data = json.load(f)
                        
                    x0 = roi_data['xmin']
                    x1 = roi_data['xmax']
                    y0 = roi_data['ymin']
                    y1 = roi_data['ymax']
                    
                    im_scene_roi[fname] = [x0,x1,y0,y1]
                    
                    if not first:
                        ftxt = ftxt + '\n' +  fname + ' : ' +  str([x0,x1,y0,y1])
                    else:
                        ftxt = ftxt  + fname + ' : ' + str([x0,x1,y0,y1])
                else:
                    
                    im_scene_roi[fname] = []
                    if not first:
                        ftxt = ftxt + '\n' +  fname + ' : ' + str([])
                    else:
                        ftxt = ftxt  + fname + ' : ' + str([])
                first = False
    
            
        st_r.delete('1.0','end')        
        st_r.insert(tk.INSERT, ftxt)        
    
    
    def detThres_switch():   ### determine threshold
        global image_type
        global other_types
        
        if image_type in all_types: ###['czi','scn', 'ndpi','svs','mrxs']:
            detThres(image_type)
        else:
            showwarning('Sorry', 'illegal image type')
            
    def getImType():
        global image_type
        
        im_path_entry.configure(state = tk.NORMAL)   ### for delete / insert
        im_path_entry.delete(0,'end')
        
        
        if sel_image.get() == 'czi':
            image_type = 'czi'        
        else:
            image_type = 'other'
            
            
    def del_settings():
            e_11.delete(0,'end')
            e_12.delete(0,'end')
            e_13.delete(0,'end')
            e_14.delete(0,'end')
            e_15.delete(0,'end')
            ###e_16.delete(0,'end')
            
            e_21.delete(0,'end')
            e_22.delete(0,'end')
            e_22a.delete(0,'end')
            e_23.delete(0,'end')
            e_24.delete(0,'end')
            
            
            e1_l1.delete(0,'end')
            e2_l1.delete(0,'end')
            e1_l2.delete(0,'end')
            e2_l2.delete(0,'end')
    
    def init_batch():
        
        global sample_path
        
        st_r.delete('1.0','end') 
        
        if image_type == 'czi':
        
            dt = e_11.get()  
            
            if dt == '':
                e_11.insert(0,190) ###dab_thres.set(190)
    
            del_settings()    
                
                
            e_12.insert(0,185)    ### tissue threshold 
            e_13.insert(0,0.05) ### edge ratio
            e_14.insert(0,limit_factor)
            e_15.insert(0,scale_factor_pre)
            
            e_21.insert(0,1) 
            e_22.insert(0,2000) 
            e_22a.insert(0,figure_scale)
            e_23.insert(0,300)
            e_24.insert(0,50)
     
        elif image_type in other_types: ###['scn' , 'ndpi', 'svs', 'mrxs']:  ## == 'scn' or image_type == 'ndpi':
            dt = e_11.get()
            if dt == '':
                e_11.insert(0,190) ###dab_thres.set(190)
                
            del_settings()
                        
            e_12.insert(0,185)      ####tiss_thres.set(185)
            e_13.insert(0,0.05)     ### edge ratio
            e_14.insert(0,limit_factor)
            e_15.insert(0,scale_factor_pre)
            
            e_21.insert(0,1)        ###scene_index.set(0)     
            e_22.insert(0,2000)     ### tile_size.set(2000)
            e_22a.insert(0,figure_scale)
            e_23.insert(0,300)      ### min cell size
            e_24.insert(0,50)       ### min tissue size
            
            
        return
    
            
    def detThres(imType):
        
        global win_os
        ctrl_path = sample_path ### ctrl_path_entry.get() 
        if ctrl_path == '':
            showwarning("Warning",
                        "no image directory chosen yet - please use the "
                        "'select' button next to 'path to directory of images' first")
            return
        
        busy_status_var.set('')
        busyLabel.pack()
        busyLabel.update()
        root.update_idletasks()
        min_cell_size=int(e_23.get())
        min_tissue_size=int(e_24.get())
    
        accErr = e_01.get()
        
        scale_f_pre = e_15.get()
        
        if accErr == '':
            showwarning('Warning', 'insert an value for acc.err.')
            return
                
        dabSt = e_02.get()
        if dabSt == '':
            showwarning('Warning', 'insert dab startvalue ')
            return
    
        tiss_th_raw = e_12.get()
        if tiss_th_raw == '':
            showwarning('Warning', 'insert a value for the tissue threshold')
            return
        tiss_th = int(tiss_th_raw)

        if imType == 'czi':
            try:
                dabthresX = CZ.determineThreshold(
                    int(dabSt), float(accErr), ctrl_path, float(scale_f_pre),
                    root, busyBar, busyLabel, busy_status_var,
                    tissue_threshold=tiss_th, min_cell_size=min_cell_size, min_tissue_size=min_tissue_size,
                    ignore_black=ignore_black.get() == 1)
            except MemoryError:
                showinfo('Info', 'not enough memory')
                return

        elif imType in other_types:
            try:
                dabthresX = OSL.determineThreshold(
                    int(dabSt), float(accErr), ctrl_path, float(scale_f_pre), imType,
                    root, busyBar, busyLabel, busy_status_var,
                    tissue_threshold=tiss_th, min_cell_size=min_cell_size, min_tissue_size=min_tissue_size,
                    ignore_black=ignore_black.get() == 1)
            except MemoryError:
                showinfo('Info', 'not enough memory')
                return

        e_03.delete(0,'end')
        e_03.insert(0,dabthresX) ###dabthres.set(dabthresX)
     
            
        e_11.delete(0,'end')
        e_11.insert(0,dabthresX) ###dab_thres.set(dabthresX)
        
        showinfo('Info', 'Threshold determined')
        #busy_status_var.set('')
        #busyLabel.forget()
                
       
        
    def setROI():
        global filename
        global image_type
        
        plt.close('all')
        
        filename = e_l1.get()
        sc_ind = int(e_21.get())-1
        
        filename = filename.strip()
        
        if filename == '':
            showwarning('Error', 'no image file defined')
            return
        
        pp = Path(filename)
        
        imName = pp.stem
        
        if image_type == 'czi':
            
            if not sc_ind in [0,1]:
                showwarning('Info', 'scene index must be 1 or 2')
                return
            
            which, res = AF.checkROIczi(filename, sc_ind)
            
            if len(res) != 0:
            
                answer = askquestion('Note', "there is ROI definition for scene" + str(which+1) + ' - take it?')
                
                if answer == 'yes':
            
                    e1_l1.delete(0,'end')
                    e2_l1.delete(0,'end')
                    e1_l2.delete(0,'end')
                    e2_l2.delete(0,'end')
        
                    e1_l1.insert(0,res[0]) ### xmin.set(roi['xmin'])
                    e2_l1.insert(0,res[1]) ###  xmax.set(roi['xmax'])
                    e1_l2.insert(0,res[2]) ###  ymin.set(roi['ymin'])
                    e2_l2.insert(0,res[3])   ###  ymax.set(roi['ymax'])
                    
                    if which != sc_ind:
                        roi_info = {'imageFile': filename, 'xmin': res[0], 'xmax': res[1], 'ymin': res[2], 'ymax': res[3]}
                        AF.writeROI(filename, roi_info, image_type, sc_ind+1)
                    return
        
            else:  ###  len(res) == 0:
                
                showinfo('Info', 'there is no ROI file')
            
            roi = CZ.load_czi_overview(filename, scene_index = sc_ind)
    
           
            if len(roi) == 0:
                return
       
       
            e1_l1.delete(0,'end')
            e2_l1.delete(0,'end')
            e1_l2.delete(0,'end')
            e2_l2.delete(0,'end')
            
            e1_l1.insert(0,roi['xmin']) ### xmin.set(roi['xmin'])
            e2_l1.insert(0,roi['xmax']) ###  xmax.set(roi['xmax'])
            e1_l2.insert(0,roi['ymin']) ###  ymin.set(roi['ymin'])
            e2_l2.insert(0,roi['ymax'])   ###  ymax.set(roi['ymax'])
               
            ### safe ROI
               
            roi_info = {'imageFile': filename, 'xmin': roi['xmin'], 'xmax': roi['xmax'], 'ymin': roi['ymin'], 'ymax': roi['ymax']}
               
            AF.writeROI(filename, roi_info, image_type, sc_ind+1)
        
        if  image_type in other_types: 
            
            res = AF.checkROIother(filename)
            
            if len(res) != 0:
        
                answer = askquestion('Note', 'There is an associated json file -- take these ROI settings?')
                
                if answer == "yes":
                    
                    e1_l1.delete(0,'end')
                    e2_l1.delete(0,'end')
                    e1_l2.delete(0,'end')
                    e2_l2.delete(0,'end')
        
                    e1_l1.insert(0,res[0]) ### xmin.set(roi['xmin'])
                    e2_l1.insert(0,res[1]) ###  xmax.set(roi['xmax'])
                    e1_l2.insert(0,res[2]) ###  ymin.set(roi['ymin'])
                    e2_l2.insert(0,res[3])   ###  ymax.set(roi['ymax'])
                    
                    return
                
            roi = OSL.load_wsi_overview(filename)
            plt.close('all')
            if len(roi) == 0:
                return
            
            
            e1_l1.delete(0,'end')
            e2_l1.delete(0,'end')
            e1_l2.delete(0,'end')
            e2_l2.delete(0,'end')
        
            e1_l1.insert(0,roi['xmin']) ### xmin.set(roi['xmin'])
            e2_l1.insert(0,roi['xmax']) ###  xmax.set(roi['xmax'])
            e1_l2.insert(0,roi['ymin']) ###  ymin.set(roi['ymin'])
            e2_l2.insert(0,roi['ymax'])   ###  ymax.set(roi['ymax'])
            
            roi_info = {'imageFile': filename, 'xmin': roi['xmin'], 'xmax': roi['xmax'], 'ymin': roi['ymin'], 'ymax': roi['ymax']}
            AF.writeROI(filename, roi_info, image_type, -1)
            plt.close('all')
    

    def startPrecheck(): 
        global filename
        global image_file
        global image_type
        global win_os

        
        if image_type == 'czi':
            
            dab_th = int(e_11.get())
            tiss_th = int(e_12.get())
            sc_ind = int(e_21.get())-1
            scale_f = float(e_15.get())  ### scale_factor_pre
            tile_s = int(e_22.get())
            tcl = 2 ### int(e_13.get())
            tcu = 245 ### int(e_14.get())
            xx0 = e1_l1.get()
            if xx0 == '':
                x0 = None
            else:
                x0 = int(xx0)
            xx1 = e2_l1.get()    
            if xx1 == '':
                x1 = None
            else:
                x1 = int(xx1)    
            yy0 = e1_l2.get()
            if yy0 == '':
                y0 = None
            else:
                y0 = int(yy0)
            yy1 = e2_l2.get()    
            if yy1 == '':
                y1 = None
            else:
                y1 = int(yy1)    
                
                    
            try:
                file_list=CZ.pre_check_low_res(win_os,image_file, root, busyBar, busyLabel,busy_status_var, 
                                               dab_threshold=dab_th, tissue_threshold=tiss_th, scene_index=sc_ind,
                                      scale_factor = scale_f, tile_size=tile_s, xmin=x0,xmax=x1,ymin=y0,ymax=y1,
                                      tissue_threshold_type=None, dab_threshold_type=None, ignore_black = ignore_black.get() == 1,
                                      thresh_cutoff_lower=tcl, thresh_cutoff_upper=tcu, ovl_col = sel_overlay_col.get(), software = software)
            except MemoryError:
                showinfo('Info','not enough memory')
                return
            
            
            x = 'view generated images \n\n'
            ll = len(file_list)
            if ll:
                for i in range(ll-1):
                    x = x + file_list[i] + '\n\n and \n\n'
                x = x + file_list[ll-1] + '\n\n with your standard image viewer'
                showinfo('Info', x)
    
            
            
        elif image_type in other_types: ###== 'scn' or image_type == 'ndpi' or image_type == 'svs':
            
            dab_th = int(e_11.get())
            tiss_th = int(e_12.get())
            sc_ind = int(e_21.get())-1
            scale_f = float(e_15.get())
            tile_s = int(e_22.get())
            tcl = 2 ### int(e_13.get())
            tcu = 245 ### int(e_14.get())
            
            xx0 = e1_l1.get()
            if xx0 == '':
                x0 = None
            else:
                x0 = int(xx0)
            xx1 = e2_l1.get()    
            if xx1 == '':
                x1 = None
            else:
                x1 = int(xx1)    
            yy0 = e1_l2.get()
            if yy0 == '':
                y0 = None
            else:
                y0 = int(yy0)
            yy1 = e2_l2.get()    
            if yy1 == '':
                y1 = None
            else:
                y1 = int(yy1)
                
            if x0 == None:
                slide = openslide.OpenSlide(image_file)
    
                W_ori, H_ori = slide.level_dimensions[0]
                x0 = 0
                x1 = W_ori
                y0 = 0
                y1 = H_ori
            
            try:
                fig, rows, file_list = OSL.pre_check_low_res(win_os, image_file, root, busyBar, busyLabel, busy_status_var,
                                                             dab_threshold = dab_th, tissue_threshold = tiss_th,
                                      scale_factor = scale_f, tile_size=tile_s, xmin = x0, xmax = x1, ymin = y0, ymax = y1,
                                      tissue_threshold_type = None, dab_threshold_type = None, ignore_black = ignore_black.get() == 1,
                                      thresh_cutoff_lower = tcl, thresh_cutoff_upper = tcu, ovl_col = sel_overlay_col.get(), software = software)
            except MemoryError:
                showinfo('Info','not enough memory')
                return
        
            x = 'view generated images \n\n'
            ll = len(file_list)
            for i in range(ll-1):
                x = x + file_list[i] + '\n\n and \n\n'
            x = x + file_list[ll-1] + '\n\n with your standard image viewer'
            
            showinfo('Info', x)

    
    def parallel_ta(file, sample_path,all_loop,sc,x0,x1,y0,y1):
        children[:] = [p for p in children if p.poll() is None]
        
        ### get parameters:
            
        dab_th = int(e_11.get())
        tiss_th = int(e_12.get())
        edge_ratio = float(e_13.get())
        lim_factor = float(e_14.get())
        scale_f =  scale_factor_tile   ### float(e_16.get()) 
        sc_ind = int(e_21.get())-1
        tile_s = int(e_22.get())
        fig_scale = float(e_22a.get())
        min_cell_size=int(e_23.get())
        min_tissue_size=int(e_24.get())
        edge_def = sel_edef.get()
        ovl_col = sel_overlay_col.get()
        
        
        pb.pack(side=tk.TOP, fill = 'x', padx = 20, pady = 10)
        pblabel.pack(side = tk.TOP)
        pb_status_var.set('')
        pb.update()
        
        
        msg_wait.set('Please wait, parallel tile analysis is also time consuming .....')
        win.update_idletasks()
            
        if image_type == 'czi':
            
            starttime = time.perf_counter()
                
            if sc == None:
                sc = sc_ind
                
            if x0 == None:
                
                bounds = CZ.czi_size(file)
                
                x0 = bounds[sc][0]  
                x1 = bounds[sc][1]
                y0 = bounds[sc][2]
                y1 = bounds[sc][3]
                    
                    
            n_tiles = int((x1-x0)/tile_s + 1) * int((y1-y0)/tile_s + 1)
            pb['maximum'] = n_tiles
            
            args = [
                sample_path,
                file,
                str(dab_th),
                str(tiss_th),
                str(edge_ratio),
                str(lim_factor),
                str(scale_f),
                str(fig_scale),
                str(sc),
                str(tile_s),
                str(min_cell_size),
                str(min_tissue_size),
                edge_def,
                str(x0),
                str(x1),
                str(y0),
                str(y1),
                str(all_loop),
                ovl_col,
                software,
                str(save_indiv_fig.get() == 1),
                str(ignore_black.get() == 1)
            ]

            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--executor_czi"] + args
                
            else:
                cmd = [sys.executable,
                       path2CZItile_ex] + args
            
            pb.stop()
            pb.configure(
                mode="determinate",
                maximum=n_tiles,
                value=0
            )
            pb_status_var.set(f"0/{n_tiles} ({file} scene {sc + 1})")
            pb.update_idletasks()
            
            my_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace"
            )
            children.append(my_process)
            
            for line in my_process.stdout:
                line = line.strip()
                print(line, flush=True)
            
                if line.startswith("PROGRESS:"):
                    try:
                        _, done, total = line.split(":", maxsplit=2)
            
                        done = int(done)
                        total = int(total)
            
                        pb.configure(
                            mode="determinate",
                            maximum=total,
                            value=done
                        )
            
                        pb_status_var.set(
                            f"{done}/{total} ({file} scene {sc + 1})"
                        )
            
                        # Important in this blocking stdout loop
                        pb.update_idletasks()
                        pb.update()
            
                    except (ValueError, tk.TclError) as exc:
                        print(
                            f"Could not process progress line {line!r}: {exc}",
                            flush=True
                        )
            
            return_code = my_process.wait()
            if my_process in children:
                children.remove(my_process)
            ### print("RETURN CODE:", return_code)
            
            if return_code != 0:
                showerror(
                    "Error",
                    f"Parallel tile analysis failed with return code {return_code}."
                )
                return
    

            endtime = time.perf_counter()
            my_process.wait()
            
            print('duration:', endtime-starttime)
            
        else:  ### other_type
                
            starttime = time.perf_counter()
                        
            if x0 == None:
                slide = openslide.OpenSlide(file)
    
                W_ori, H_ori = slide.level_dimensions[0]
                x0 = 0
                x1 = W_ori
                y0 = 0
                y1 = H_ori
     
                
            n_tiles = int((x1-x0)/tile_s + 1) * int((y1-y0)/tile_s + 1)
            pb['maximum'] = n_tiles
            
            args = [
                sample_path,
                file,
                str(dab_th),
                str(tiss_th),
                str(edge_ratio),
                str(lim_factor),
                str(scale_f),
                str(fig_scale),
                str(sc),
                str(tile_s),
                str(min_cell_size),
                str(min_tissue_size),
                edge_def,
                str(x0),
                str(x1),
                str(y0),
                str(y1),
                str(all_loop),
                ovl_col,
                software,
                str(save_indiv_fig.get() == 1),
                str(ignore_black.get() == 1)
            ]
    
            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--executor_osl"] + args
                
            else:
                cmd = [sys.executable,
                       path2OSLtile_ex] + args
            
            pb.stop()
            pb.configure(
                mode="determinate",
                maximum=n_tiles,
                value=0
            )
            
            pb_status_var.set(f"0/{n_tiles} ({file})")
            pb.update_idletasks()
            
            my_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace"
            )
            children.append(my_process)
            
            for line in my_process.stdout:
                line = line.strip()
                print(line, flush=True)
            
                if line.startswith("PROGRESS:"):
                    try:
                        _, done, total = line.split(":", maxsplit=2)
            
                        done = int(done)
                        total = int(total)
            
                        pb.configure(
                            mode="determinate",
                            maximum=total,
                            value=done
                        )
            
                        pb_status_var.set(
                            f"{done}/{total} ({file})"
                        )
            
                        # Important in this blocking stdout loop
                        pb.update_idletasks()
                        pb.update()
            
                    except (ValueError, tk.TclError) as exc:
                        print(
                            f"Could not process progress line {line!r}: {exc}",
                            flush=True
                        )
            
            return_code = my_process.wait()
            if my_process in children:
                children.remove(my_process)
            
            if return_code != 0:
                showerror(
                    "Error",
                    f"Parallel tile analysis failed with return code {return_code}."
                )
                return
    

            endtime = time.perf_counter()
            my_process.wait()
            
            print('duration:', endtime-starttime)
            
        pb.forget()
        pblabel.forget()
            
 
    def tile_anal():  ### 
        
        global filename
        global sample_path
        global win_os
        global image_file
        global image_type
        
        dab_th = int(e_11.get())
        tiss_th = int(e_12.get())
        edge_ratio = float(e_13.get())
        lim_factor = float(e_14.get())   ### 0.001
        sc_ind = int(e_21.get())-1
        scale_f = scale_factor_tile 
        tile_s = int(e_22.get())
        min_cell_size=int(e_23.get())
        min_tissue_size=int(e_24.get())
        edge_def = sel_edef.get()
        ovl_col = sel_overlay_col.get()
        figure_scale = float(e_22a.get())
    
        
        xx0 = e1_l1.get()
        if xx0 == '':
            x0 = None
        else:
            x0 = int(xx0)
        xx1 = e2_l1.get()    
        if xx1 == '':
            x1 = None
        else:
            x1 = int(xx1)    
        yy0 = e1_l2.get()
        if yy0 == '':
            y0 = None
        else:
            y0 = int(yy0)
        yy1 = e2_l2.get()    
        if yy1 == '':
            y1 = None
        else:
            y1 = int(yy1)
            
        showinfo('Info','now tile analysis is performed (time consuming!)')
        
        msg_wait.set('Please wait, tile analysis is time consuming .....')
        win.update_idletasks() 
            
        if image_type == 'czi':
                                 
            all_loop = False
            
            if seq_par_0.get() == 'sequential':
                
                fig, sum_histo_fig, rows, info_dict, file_list =\
                    CZ.tile_analysis(win_os,sample_path, image_file,win, pb,pblabel, pb_status_var, all_loop, 
                                  dab_threshold=dab_th, tissue_threshold = tiss_th, scale_factor=scale_f, 
                                  scene_index=sc_ind, tile_size=tile_s,figure_scale = figure_scale,
                                  min_cell_size=min_cell_size, min_tissue_size=min_tissue_size,
                                  edge_ratio=edge_ratio, lim_factor = lim_factor, xmin=x0,xmax=x1,ymin=y0,ymax=y1, 
                                  save_indiv_fig=(save_indiv_fig.get() == 1),
                                  ignore_black=ignore_black.get() == 1,
                                  edge_def=edge_def,ovl_col = sel_overlay_col.get(), software=software)
                
                x = 'view generated images \n\n'
                ll = len(file_list)
                for i in range(ll-1):
                    x = x + file_list[i] + '\n\n and \n\n'
                if ll:
                    x = x + file_list[ll-1] + '\n\nwith your standard image viewer'
                    showinfo('Info', x)
                else:
                    showinfo('Info', 'no images were generated - please check the thresholds')

            else:
                    parallel_ta(image_file,sample_path,False,sc_ind,x0,x1,y0,y1)
                
        else:   ### other_types
            
            if seq_par_0.get() == 'sequential':
                fig, sum_histo_fig, rows, info_dict, file_list = OSL.tile_analysis_openslide(win_os, sample_path, 
                                                                                             image_file,win, pb,pblabel, 
                                                                                             pb_status_var,
                                                                                             dab_threshold=dab_th, 
                                                                                             tissue_threshold = tiss_th, 
                                                                                             figure_scale = figure_scale,
                                                                                             scale_factor=scale_f,
                                                                                             tile_size=tile_s,
                                                                                             min_cell_size=min_cell_size,
                                                                                             min_tissue_size=min_tissue_size,
                                                                                             edge_ratio=edge_ratio,
                                                                                             lim_factor = lim_factor,
                                                                                             xmin=x0, xmax=x1,
                                                                                             ymin=y0,ymax=y1, 
                                                                                             save_indiv_fig=(save_indiv_fig.get() == 1),
                                                                                             ignore_black=ignore_black.get() == 1,
                                                                                             edge_def = edge_def,
                                                                                             ovl_col = sel_overlay_col.get(),
                                                                                             software=software)
            
                x = 'view generated images \n\n'
                ll = len(file_list)
                if ll:
                    for i in range(ll-1):
                        x = x + file_list[i] + '\n\n and \n\n'
                    x = x + file_list[ll-1] + '\n\nwith your standard image viewer'
                    showinfo('Info', x)

            else:
                print('parallel part for OSL')
                
                all_loop = False
                parallel_ta(image_file,sample_path,all_loop,0,x0,x1,y0,y1)
           
        
        showinfo('Note', 'tile_analysis is finished!')
        
    
        ### unpack pbar 
        pb.forget()
        pblabel.forget()
    
        
    def tile_exclude():
        
        global filename
        global win_os
        global image_type
        global image_file
        
        dab_th = int(e_11.get())
        tiss_th = int(e_12.get())
        sc_ind = int(e_21.get())-1
        scale_f = float(e_15.get())   ### scale_factor_pre 
        tile_s = int(e_22.get())
        xx0 = e1_l1.get()
        if xx0 == '':
            x0 = None
        else:
            x0 = int(xx0)
        xx1 = e2_l1.get()    
        if xx1 == '':
            x1 = None
        else:
            x1 = int(xx1)    
        yy0 = e1_l2.get()
        if yy0 == '':
            y0 = None
        else:
            y0 = int(yy0)
        yy1 = e2_l2.get()    
        if yy1 == '':
            y1 = None
        else:
            y1 = int(yy1)
        
        if image_type == 'czi':
            try:    
                CZ.exclude_tiles_func_czi(win_os,image_file, root, busyBar, busyLabel, busy_status_var, dab_threshold = dab_th, 
                                          tissue_threshold = tiss_th, scale_factor= scale_f, scene_index=sc_ind, tile_size = tile_s, 
                                          xmin = x0, xmax = x1, ymin = y0, ymax = y1)
            except MemoryError:
                showinfo('Info','not enough memory')
                return
        
        elif image_type in other_types: ###[ 'scn', 'svs', 'ndpi']:
            try:
                OSL.exclude_tiles_func(win_os, image_file, root, busyBar, busyLabel, busy_status_var, dab_threshold = dab_th, 
                                       tissue_threshold = tiss_th,  scale_factor=scale_f, tile_size = tile_s, 
                                       xmin=x0, xmax=x1, ymin=y0, ymax=y1)
                
            except MemoryError:
                showinfo('Info','not enough memory')
                return
            
        else:
            showinfo('Note', 'image type '+ image_type + ' so far not implemented')
            
    
    def startAllPre():
        
        global sample_path
        global image_type
        
        allfiles = st_r.get('1.0',tk.END)
    
        list_of_all = allfiles.splitlines()
        
        all_loop = False
        
        if image_type == 'czi':
            
            showinfo('Info', 'all files in list with all the displayed scene will be prechecked')
            
            startAll_CZI_Pre(list_of_all,all_loop, sample_path)
            
        else:
            startAll_other_Pre(list_of_all, sample_path,all_loop)
        return 
    
    def startAllTile():
        
        global sample_path
        global image_type
        
        all_loop = False
        
        showinfo('Info', 'all files with all displayed scenes will be analyzed')
        
        allfiles = st_r.get('1.0',tk.END)
    
        list_of_all = allfiles.splitlines()
    
        if image_type == 'czi':
            startAll_CZI_Tile(list_of_all, sample_path,all_loop)
        else:
            startAll_other_Tile(list_of_all, sample_path,all_loop)
        return
        
    def startAll_other_Pre(list_of_all, sample_path,all_loop):
        
        
        dab_th = int(e_11.get())
        tiss_th = int(e_12.get())
        sc_ind = int(e_21.get())-1
        scale_f = float(e_15.get())   ### scale_factor_pre
        tile_s = int(e_22.get())
    
        tcl = 2  ###int(e_13.get())
        tcu = 245 ### int(e_14.get())
        
        for f in list_of_all:
            if f == '':
                continue
            [file,xxx] = f.split(':')
            file = file.strip()
            
            pp = xxx.replace('[', '')
            pp = pp.replace(',', '')
            pp = pp.replace(']', '')
            
            x = pp.split()
            
            res = []
            for i in x:
                res.append(int(i))
            
            if len(res) == 0:
                
                slide = openslide.OpenSlide(file)
    
                W_ori, H_ori = slide.level_dimensions[0]
                x0= 0
                x1 = W_ori
                y0 = 0
                y1 = H_ori
                
            else:
                
                x0 = res[0]
                x1 = res[1]
                y0 = res[2]
                y1 = res[3]
    
            try:
                fig, rows, file_list = OSL.pre_check_low_res(win_os, file, root, busyBar, busyLabel, busy_status_var,
                                                             dab_threshold = dab_th, tissue_threshold = tiss_th,
                                      scale_factor = scale_f, tile_size=tile_s, xmin = x0, xmax = x1, ymin = y0, ymax = y1,
                                      tissue_threshold_type = None, dab_threshold_type = None, ignore_black = ignore_black.get() == 1,
                                      thresh_cutoff_lower = tcl, thresh_cutoff_upper = tcu, ovl_col = sel_overlay_col.get(), software=software)
            except MemoryError:
                 showinfo('Info','may be --- not enough memory???')
        
        showinfo('Note', 'loop for precheck finished!')
        
    def startAll_other_Tile(list_of_all, sample_path,all_loop):
        
        dab_th = int(e_11.get())
        tiss_th = int(e_12.get())
        sc_ind = int(e_21.get())-1
        scale_f = scale_factor_tile #### float(e_16.get()) ###scale_factor_tile 
        tile_s = int(e_22.get())
        edge_ratio = float(e_13.get())
        min_cell_size=int(e_23.get())
        min_tissue_size=int(e_24.get())
        tcl = 2 ###int(e_13.get())
        tcu = 245 ###int(e_14.get())
        edge_def = sel_edef.get()        
        lim_factor = float(e_14.get())   
        figure_scale = float(e_22a.get())
        
        
        for fx in list_of_all:
            if fx == '':
                continue
            
            [file,xxx] = fx.split(':')
            file = file.strip()
            
            pp = xxx.replace('[', '')
            pp = pp.replace(',', '')
            pp = pp.replace(']', '')
            
            x = pp.split()
            
            res = []
            for i in x:
                res.append(int(i))
            
            if len(res) == 0:
                
                slide = openslide.OpenSlide(file)
    
                W_ori, H_ori = slide.level_dimensions[0]
                x0= 0
                x1 = W_ori
                y0 = 0
                y1 = H_ori
    
            else:
                
                x0 = res[0]
                x1 = res[1]
                y0 = res[2]
                y1 = res[3]
            
            
            if seq_par.get() == 'sequential':
                print('sequential part for OSL')
                
                fig, sum_histo_fig, rows, info_dict, file_list = OSL.tile_analysis_openslide(win_os, sample_path,file,win, 
                                                                                             pb,pblabel, pb_status_var,
                                                                                             dab_threshold=dab_th, 
                                                                                             tissue_threshold = tiss_th, scale_factor = scale_f,
                                                                                             edge_ratio = edge_ratio,
                                                                                             tile_size=tile_s,
                                                                                             min_cell_size=min_cell_size,
                                                                                             min_tissue_size=min_tissue_size,
                                                                                             lim_factor=lim_factor,
                                                                                             figure_scale = figure_scale,
                                                                                             xmin=x0, xmax=x1,
                                                                                             ymin=y0,ymax=y1, save_indiv_fig=(save_indiv_fig.get() == 1), 
                                                                                             edge_def = edge_def,
                                                                                             ovl_col = sel_overlay_col.get(), software=software)
    
            else:
                
                all_loop = False
                parallel_ta(file,sample_path,all_loop,0,x0,x1,y0,y1)
    
        showinfo('Note', 'loop for tile analysis finished!')
    
        pb.forget()
        pblabel.forget()
        
    
    
    def startAll_CZI_Pre(list_of_all, all_loop,sample_path):
        
        dab_th = int(e_11.get())
        tiss_th = int(e_12.get())
        sc_ind = int(e_21.get())-1
        scale_f = float(e_15.get())  ### scal_factor_pre
        tile_s = int(e_22.get())
        tcl = 2 ### int(e_13.get())
        tcu = 245 ###int(e_14.get())
        
        for fx in list_of_all:
            if fx == '':
                continue
    
            [file,sc,xxx] = fx.split(':')
            file = file.strip()
            sc = int(sc)-1
            
            pp = xxx.replace('[', '')
            pp = pp.replace(',', '')
            pp = pp.replace(']', '')
            
            x = pp.split()
            
            res = []
            for i in x:
                res.append(int(i))

            if len(res) == 0:
                czi = CziFile(file)
                scene_boxes = czi.get_all_scene_bounding_boxes()
                
                if sc in scene_boxes.keys():
                    
                    bbox_scene = scene_boxes[sc]
                    scene_w, scene_h = bbox_scene.w, bbox_scene.h
                    
                    res.append(0)
                    res.append(scene_w)
                    res.append(0)
                    res.append(scene_h)
                
            x0 = res[0]
            x1 = res[1]
            y0 = res[2]
            y1 = res[3]
                
            ### lets go:
            try:
                file_list=CZ.pre_check_low_res(win_os,file,root,busyBar, busyLabel, busy_status_var,
                                               dab_threshold=dab_th, tissue_threshold=tiss_th, scene_index=sc,
                                      scale_factor = scale_f, tile_size=tile_s, xmin=x0,xmax=x1,ymin=y0,ymax=y1,
                                      tissue_threshold_type=None, dab_threshold_type=None, ignore_black = ignore_black.get() == 1,
                                      thresh_cutoff_lower=tcl, thresh_cutoff_upper=tcu, ovl_col = sel_overlay_col.get(), software=software)
            except MemoryError:
                showinfo('Info','may be there is not enough memory')
                return
             
        showinfo('Note', 'loop for precheck finished!')
        
    def startAll_CZI_Tile(list_of_all, sample_path,all_loop):
        
        dab_th = int(e_11.get())
        tiss_th = int(e_12.get())
        sc_ind = int(e_21.get())-1
        scale_f = scale_factor_tile 
        tile_s = int(e_22.get())
        min_cell_size=int(e_23.get())
        min_tissue_size=int(e_24.get())
        edge_ratio = float(e_13.get()) ### edge_ratio
        edge_def = sel_edef.get()
        lim_factor = float(e_14.get())   
        figure_scale = float(e_22a.get())
        tcl = 2 
        tcu = 245 
        
        for fx in list_of_all:
            if fx == '':
                continue
    
            [file,sc,xxx] = fx.split(':')
            file = file.strip()
            ###sc = sc.strip()
            sc = int(sc)-1
            
            pp = xxx.replace('[', '')
            pp = pp.replace(',', '')
            pp = pp.replace(']', '')
            
            x = pp.split()
            
            res = []
            for i in x:
                res.append(int(i))

            if len(res) == 0:
                czi = CziFile(file)
                scene_boxes = czi.get_all_scene_bounding_boxes()
                
                if sc in scene_boxes.keys():
                    
                    bbox_scene = scene_boxes[sc]
                    scene_w, scene_h = bbox_scene.w, bbox_scene.h
                    
                    res.append(0)
                    res.append(scene_w)
                    res.append(0)
                    res.append(scene_h)
                     
            x0 = res[0]
            x1 = res[1]
            y0 = res[2]
            y1 = res[3]
    
            if seq_par.get() == 'sequential':    
                fig, sum_histo_fig, rows, info_dict, file_list =\
                    CZ.tile_analysis(win_os,sample_path,file,win, pb,pblabel, pb_status_var,all_loop=all_loop, dab_threshold=dab_th, 
                                     tissue_threshold = tiss_th, scale_factor = scale_f, scene_index = sc, tile_size=tile_s,
                                     min_cell_size=min_cell_size, min_tissue_size=min_tissue_size,
                                     lim_factor=lim_factor,
                                     figure_scale = figure_scale,
                                     edge_ratio=edge_ratio,xmin=x0,xmax=x1,ymin=y0,ymax=y1,edge_def = edge_def, 
                                     ovl_col = sel_overlay_col.get(), software=software)  
                    
    
            else:  ###parallel:
        
                parallel_ta(file, sample_path, False, sc ,x0,x1,y0,y1)

        pb.forget()
        pblabel.forget()    
        
        showinfo('Note', 'loop for tile analysis finished!')
        
        
    def summarize():
        global sample_path
        global image_type
        
        if image_type == 'czi':
            
            res = SUM_CZI.summarize_czi_xlsx(sample_path, root, busyBar, busyLabel, busy_status_var)
            
            if res == -1:
                showwarning('Warning', 'there is no ...analysis.xlsx file, may be wrong sample_path (' + sample_path + ')')
                return
          
        else:
            
            res = SUM_OSL.summarize_OSL_xlsx(sample_path, image_type, root, busyBar, busyLabel, busy_status_var)
            if res == -1:
                showwarning('Warning', 'there is no ...analysis.xlsx file, may be wrong sample_path (' + sample_path + ')')
                return
            
        showinfo('Note', 'summarizing is done')
    
        
    def close_up():
        global sample_path
        global image_type
        
        w_closeup_factor=int(wcf_e.get())
        h_closeup_factor=int(hcf_e.get())
        file_value=sel_filevalue.get()
        window_value=sel_winvalue.get()
       
        raw_tile = f_win_pos.get().strip()
        if raw_tile == '':
            top_left_tile = None
        else:
            try:
                top_left_tile = int(raw_tile)
            except ValueError:
                showwarning('Warning', 'Top left tile must be a whole number, or left empty '
                                       'to use the window value selection.')
                return
        
        tile_selection = sel_tilesel.get()
        if ign_excl.get() == 1:
            ignore_exclude=True 
        else:
            ignore_exclude=False
        scale_factor_whole = float(scfw_e.get())
        scale_factor_closeup = float(scfc_e.get())
        scale_bar_whole_mm = int(sc_e.get())
        scale_bar_closeup_um = int(sc_eX.get())
        
        ovl_col = sel_overlay_col.get()
        scalebar_col = sel_scalebar_col.get()
        
        filetypes = (
            ('analysis.xlsx', '*.xlsx'),
            # ('carl zeiss', '*.czi'),
            # ('hamamatsu', '*.ndpi'), 
            # ("Aperio", '*.svs'),
            # ("3DHistech", '*.mrxs'),
            ('All files', '*.*')
        )
        if file_value == 'special_xlsx':
            showinfo('Note', 'select your desired analysis-file (...analysis.xlsx), with respect to chosen image type')
            special_file = fd.askopenfilename(
                initialdir = sample_path if sample_path else parent_dir,
                title='Open a ...analysis.xlsx',
                filetypes=filetypes)
            
            if special_file == '':   ### selection was cancelled
                return
            
            ftmp = Path(special_file)   ### local name
        
            f_val = ftmp.name
                
        else:
            f_val = None
        
            
        if image_type == 'czi':
            
            res = SUM_CZI.czi_closeup(sample_path, root, busyBar, busyLabel, busy_status_var, f_val, w_closeup_factor, h_closeup_factor, file_value, window_value, top_left_tile,
                                 tile_selection, ignore_exclude, scale_factor_whole, scale_factor_closeup,
                                 scale_bar_whole_mm, scale_bar_closeup_um, ovl_col, scalebar_col)
            
            if res == -1:
                return
            
        else:
            
            res = SUM_OSL.osl_closeup(sample_path, image_type,root, busyBar, busyLabel, busy_status_var, f_val,w_closeup_factor, h_closeup_factor, file_value, window_value, top_left_tile,
                                 tile_selection, ignore_exclude, scale_factor_whole, scale_factor_closeup,
                                 scale_bar_whole_mm, scale_bar_closeup_um, ovl_col, scalebar_col)
            
            if res == -1:
                return
            
        showinfo('Note', 'closeup has finished')
        
    def my_exit():
        if any(p.poll() is None for p in children):
            if askquestion('Exit',
                           'An analysis is still running.\n\n'
                           'Stop it and exit? Results of the current file will be lost.') != 'yes':
                return
        stop_children()
        
        if image_type !='' and askquestion('settings', 
                       'save parameter setting for next session? (' + image_type + ')') == 'yes':
            
            
            
            params_jsonfile = Path(image_type + '_params.json')
            
            params = get_params()
            
            json_string = json.dumps(params)
            with open(params_jsonfile, 'w') as f:
                f.write(json_string)
            f.close()

        
        print('Bye bye ...')
        win.destroy()
        sys.exit()
        
    def load_npz():
        filetypes = (
            ('npz', '*.npz'),
            # ('carl zeiss', '*.czi'),
            # ('hamamatsu', '*.ndpi'), 
            # ("Aperio", '*.svs'),
            # ("3DHistech", '*.mrxs'),
            ('All files', '*.*')
        )
        
    
        npz_file = fd.askopenfilename(
            initialdir = sample_path if sample_path else parent_dir,
            title='Open a npz file',
            filetypes=filetypes)
    
        if npz_file == '':   ### selection was cancelled
            return
        try:
            s = AF.load_histo_fig(npz_file, root, busyBar, busyLabel, busy_status_var)
            showinfo('note', s)
        except (Exception) as exc:
            busyLabel.forget()
            showwarning('Error',
                        f'Could not render the histogram grid:\n\n{exc}')
            return
        
    ############################ GUI section #########################################
    
    ############## Frame 1 
    
    imType = ttk.Frame(root)
    imType.pack(side=tk.TOP,  padx = 10)
    
    imLabel = ttk.Label(imType, text = 'Choose image type (file extension):', width = 30)
    imLabel.pack(side=tk.LEFT)
        
    for m in [('czi', 'czi'), ('Other Type, one of ' + str(other_types), 'other')]:
        r = ttk.Radiobutton(imType, text = m[0], value = m[1], variable = sel_image, command = getImType)
        r.pack(side=tk.LEFT, padx = 10)
        
    typeEntry = ttk.Entry(imType, width = 10, font = fs_entry)
    typeEntry.pack(side = tk.LEFT)
    
    ############################ Frame 2
    
    imPath = ttk.Frame(root)
    imPath.pack(side=tk.TOP, padx = 10)
    
    imPathLabel = ttk.Label(imPath, text = 'path to directory of images:', width = 30)
    imPathLabel.pack(side = tk.LEFT)
    im_path_entry = tk.Entry(imPath, width = 80, font = fs_entry)
    im_path_entry.pack(side = tk.LEFT)
    
    im_path_cmd = ttk.Button(imPath,text='select', command = select_imdir)
    im_path_cmd.pack(side = tk.LEFT)
    
    
    ttk.Separator(root,orient = 'horizontal' ).pack(side = tk.TOP, fill = tk.X, expand = True, pady = 5)
    
    ###################################### Frame 3 
    
    fr_0 = ttk.Frame(root)
    fr_0.pack(side = tk.TOP, padx = 10)
    
    l_01 = ttk.Label(fr_0, text = 'acc. error (%):')
    l_01.pack(side = tk.LEFT)
    l_01.bind("<Enter>", lambda e: create_window(event = e, txt  = 'enter desired acceptance error\ni.e., the maximum percentage of DAB positive tissue\nacceptable for controls'))
    l_01.bind("<Leave>", leave_window)
    
    e_01 = ttk.Entry(fr_0, width = 5) ###, textvariable = acc_err)
    e_01.pack(side = tk.LEFT, padx = 3)
    
    l_02 = ttk.Label(fr_0, text = 'dab threshold start value:')
    l_02.pack(side = tk.LEFT)
    l_02.bind("<Enter>", lambda e: create_window(event = e, txt  = 'start value for loop'))
    l_02.bind("<Leave>", leave_window)
    
    e_02 = ttk.Entry(fr_0, width = 5) ###, textvariable = acc_err)
    e_02.pack(side = tk.LEFT, padx = 3)
    
    start0 = ttk.Button(fr_0, text = 'start loop to determine DAB threshold', command = detThres_switch)
    start0.pack(side = tk.LEFT, padx = 20)
    
    start0.bind("<Enter>", lambda e: create_window(event = e, txt  = 'run loop to determine DAB Threshold'))
    start0.bind("<Leave>", leave_window)
    
    
    l_03 = ttk.Label(fr_0, text = 'dab threshold final value:')
    l_03.pack(side = tk.LEFT)
    
    e_03 = ttk.Entry(fr_0, width = 5) ###, textvariable = dabthres)
    e_03.pack(side = tk.LEFT, padx = 3)
    
    ################################### Frame 4
    
    ttk.Separator(root,orient = 'horizontal' ).pack(side = tk.TOP, fill = tk.X, expand = True, pady = 5)
    
    lh1 = ttk.Label(root, text = 'parameters')
    lh1.pack(side = tk.TOP)
    
    fr_1 = ttk.Frame(root)   #### first subframe
    fr_1.pack(side = tk.TOP, padx=20)
    
    l_11 = ttk.Label(fr_1, text = 'DAB thresh:')
    l_11.pack(side = tk.LEFT)
    l_11.bind("<Enter>", lambda e: create_window(event = e, txt  = 'DAB threshold for DAB quantification (between 0 and 255)\n(higher values lead to a more sensitive DAB detection)'))
    l_11.bind("<Leave>", leave_window)
    e_11 = ttk.Entry(fr_1, width = 5) 
    e_11.pack(side = tk.LEFT, padx = 3)
    e_11.insert(0,default_params['DAB_thres'])
    

    
    l_12 = ttk.Label(fr_1, text = 'Tissue thresh:')
    l_12.pack(side = tk.LEFT)
    l_12.bind("<Enter>", lambda e: create_window(event = e, txt  = 'tissue threshold for tissue determination(between 0 and 255)\n(higher values lead to a more sensitive tissue detection)'))
    l_12.bind("<Leave>", leave_window)
    e_12 = ttk.Entry(fr_1, width = 5)
    e_12.pack(side = tk.LEFT, padx = 3)
    e_12.insert(0,default_params['Tissue_thres'])

    
    l_14 = ttk.Label(fr_1, text = 'limit factor:')
    l_14.pack(side = tk.LEFT)
    l_14.bind("<Enter>", lambda e: create_window(event = e, txt  = 'fraction of tissue-positive pixels in tile corner\n(if a tile contains less tissue-positive pixels in one\nof its four corners, it is classified as an edge tile)'))
    l_14.bind("<Leave>", leave_window)
    e_14 = ttk.Entry(fr_1, width = 5)
    e_14.pack(side = tk.LEFT, padx = 3)
    e_14.insert(0,default_params['limit_factor'])
   
    l_15 = ttk.Label(fr_1, text = 'scale factor:')
    l_15.pack(side = tk.LEFT)
    l_15.bind("<Enter>", lambda e: create_window(event = e, txt  = 'factor for downscaling for "precheck" & "exclude tiles" functions'))
    l_15.bind("<Leave>", leave_window)
    e_15 = ttk.Entry(fr_1, width = 5)
    e_15.pack(side = tk.LEFT, padx = 3)
    e_15.insert(0,default_params['scale_factor_pre'])
    
    l_21 = ttk.Label(fr_1, text = 'scene index:')
    l_21.pack(side = tk.LEFT)
    l_21.bind("<Enter>", lambda e: create_window(event = e, txt  = 'chose scene to be analyzed\n(relevant only for CZI images with multiple scenes)'))
    l_21.bind("<Leave>", leave_window)
    e_21 = ttk.Entry(fr_1, width = 5)
    e_21.pack(side = tk.LEFT, padx = 3)
    e_21.insert(0,default_params['scene_index'])

    
    l_22a = ttk.Label(fr_1, text = 'figure scale:')
    l_22a.pack(side = tk.LEFT)
    l_22a.bind("<Enter>", lambda e: create_window(event = e, txt  = 'factor for downscaling overview figures\n(capped at 2E9*0.2/(total pixels) to prevent memory overload)\ndoes not affect measurement values'))
    l_22a.bind("<Leave>", leave_window)
    e_22a = ttk.Entry(fr_1, width = 5)
    e_22a.pack(side = tk.LEFT, padx = 3)
    e_22a.insert(0,default_params['figure_scale'])

    
    
    save_ind_fig = ttk.Label(fr_1, text = 'save indiv. fig.:')
    save_ind_fig.pack(side=tk.LEFT, padx=5)
    save_ind_fig.bind("<Enter>", lambda e: create_window(event = e, txt  = 'saves each subfigure of the overview figure at mosaic resolution'))
    save_ind_fig.bind("<Leave>", leave_window)
    sv_b = ttk.Checkbutton(fr_1,text = "", takefocus = 0, variable = save_indiv_fig,
                            onvalue = 1, offvalue = 0)
    sv_b.pack(side=tk.LEFT)

    
    fr_2 = ttk.Frame(root)   ### second subframe
    fr_2.pack(side = tk.TOP, padx=20)

    
    l_22 = ttk.Label(fr_2, text = 'tile size:')
    l_22.pack(side = tk.LEFT)
    l_22.bind("<Enter>", lambda e: create_window(event = e, txt  = 'tile size for full resolution tile analysis in pixels\n(500 uses a 500x500 pixels tile)'))
    l_22.bind("<Leave>", leave_window)
    e_22 = ttk.Entry(fr_2, width = 5)
    e_22.pack(side = tk.LEFT, padx = 3)
    e_22.insert(0,default_params['tile_size'])
    
    
    l_23 = ttk.Label(fr_2, text = 'min cell size:')
    l_23.pack(side = tk.LEFT)
    l_23.bind("<Enter>", lambda e: create_window(event = e, txt  = 'objects consisting of this many connected pixels or fewer are not counted as DAB positive\n(object detections runs on extended tile to include objects at tile borders)'))
    l_23.bind("<Leave>", leave_window)
    e_23 = ttk.Entry(fr_2, width = 5)
    e_23.pack(side = tk.LEFT, padx = 3)
    e_23.insert(0,default_params['min_cell_size'])
    
    l_24 = ttk.Label(fr_2, text = 'min tissue size:')
    l_24.pack(side = tk.LEFT)
    l_24.bind("<Enter>", lambda e: create_window(event = e, txt  = 'objects consisting of this many connected pixels or fewer are not counted as tissue positive\n(object detections runs on extended tile to include objects at tile borders)'))
    l_24.bind("<Leave>", leave_window)
    e_24 = ttk.Entry(fr_2, width = 5)
    e_24.pack(side = tk.LEFT, padx = 3)
    e_24.insert(0,default_params['min_tissue_size'])
    
    l_13 = ttk.Label(fr_2, text = 'edge ratio:')
    l_13.pack(side = tk.LEFT)
    l_13.bind("<Enter>", lambda e: create_window(event = e, txt  = 'In corner mode, the value sets the size of the four corner windows\nthat are inspected: 0.05 means each window covers\n5 % of the tile width and 5 % of the tile height.\nIn ratio mode, this value is the minimum fraction of tissue-negative\npixels that makes a tile an edge tile.'))
    l_13.bind("<Leave>", leave_window)
    e_13 = ttk.Entry(fr_2, width = 5)
    e_13.pack(side = tk.LEFT, padx = 3)
    e_13.insert(0,default_params['edge_ratio'])
       
    l_25 = ttk.Label(fr_2, text = 'edge def.:')
    l_25.pack(side=tk.LEFT, padx = 3)
    l_25.bind("<Enter>", lambda e: create_window(event = e, txt  = 'corner applies the corner rule (see edge ratio & limit factor)\nratio instead uses edge ratio as the minimum fraction of tissue-negative pixels that makes a tile an edge tile.'))
    l_25.bind("<Leave>", leave_window)
    e_def = ttk.Combobox(fr_2, textvariable=sel_edef, width = 8)
    e_def['values'] = ['corner', 'ratio']
    e_def['state'] = 'readonly'
    e_def.pack(side = tk.LEFT)
    
    
    l_26 = ttk.Label(fr_2, text = 'overlay color:')
    l_26.pack(side=tk.LEFT, padx = 3)
    col_def = ttk.Combobox(fr_2, textvariable=sel_overlay_col, width = 6)
    col_def['values'] = ['red', 'blue', 'cyan','green','orange', 'white' ]
    col_def['state'] = 'readonly'
    col_def.pack(side = tk.LEFT)
    
    ignore_black_label = ttk.Label(fr_2, text = 'ignore black:')
    ignore_black_label.pack(side=tk.LEFT, padx=5)
    sv_b = ttk.Checkbutton(fr_2,text = "", takefocus = 0, variable = ignore_black,
                            onvalue = 1, offvalue = 0)
    sv_b.pack(side=tk.LEFT)
    ignore_black_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'Converts totally black pixels (RGB = 0,0,0) into white pixels (RGB = 255,255,255)\nMay be useful if unscanned regions are converted\nto total black by scanner settings.\nThese regions would then be falsely considered as tissue.\n Total black pixels within tissue regions are unfrequent.\nActivating this box therefore affects quantification only marginally.'))
    ignore_black_label.bind("<Leave>", leave_window)
    
    
    ttk.Separator(root,orient = 'horizontal' ).pack(side = tk.TOP, fill = tk.X, expand = True, pady = 5)
    ttk.Separator(root,orient = 'horizontal' ).pack(side = tk.TOP, fill = tk.X, expand = True, pady = 5)
    
    
    ##################### Frame 5 with two vertical subframes (single / batch area)
    
    fr_mid = ttk.Frame(root)
    fr_mid.pack(side = tk.TOP, fill = tk.X, padx = 10)
    
    fr_left = ttk.Frame(fr_mid)  ### left subframe, single area
    fr_left.pack(side = tk.LEFT)
    
    lb_l1 = tk.Label(fr_left, text = 'Single Area')
    lb_l1.pack(side = tk.TOP)
    
    b_l1 = tk.Button(fr_left, text = 'select image', command = select_ufile)
    b_l1.pack(side = tk.TOP, pady = 10)
    b_l1.bind("<Enter>", lambda e: create_window(event = e, txt  = 'image file must be of chosen type'))
    b_l1.bind("<Leave>", leave_window)
    
    e_l1 = tk.Entry(fr_left, width = 60)
    e_l1.pack(side = tk.TOP, fill = tk.X)
    
    
    b_l2 = tk.Button(fr_left, text = 'set ROI', command = setROI)
    b_l2.pack(side = tk.TOP, pady = 10)
    b_l2.bind("<Enter>", lambda e: create_window(event = e, txt  = 'set ROI for selected image (and selected scene for czi)'))
    b_l2.bind("<Leave>", leave_window)
    
    fr_l1 = tk.Frame(fr_left)
    fr_l1.pack(side=tk.TOP, pady = 5)
    
    l1_l1 = tk.Label(fr_l1, text = 'xmin')
    l1_l1.pack(side = tk.LEFT)
    e1_l1 = tk.Entry(fr_l1, width = 5)
    e1_l1.pack(side = tk.LEFT)
    
    
    l2_l1 = tk.Label(fr_l1, text = 'xmax')
    l2_l1.pack(side = tk.LEFT)
    e2_l1 = tk.Entry(fr_l1, width = 5)
    e2_l1.pack(side = tk.LEFT)
    
    
    fr_l2 = tk.Frame(fr_left)
    fr_l2.pack(side=tk.TOP, pady = 5)
    
    l1_l2 = tk.Label(fr_l2, text = 'ymin')
    l1_l2.pack(side = tk.LEFT)
    
    e1_l2 = tk.Entry(fr_l2, width = 5)
    e1_l2.pack(side = tk.LEFT)
    l1_l2 = tk.Label(fr_l2, text = 'ymax')
    l1_l2.pack(side = tk.LEFT)
    e2_l2 = tk.Entry(fr_l2, width = 5)
    e2_l2.pack(side = tk.LEFT)
    
    
    start4 = ttk.Button(fr_left, text = 'start precheck', width = 60, command = startPrecheck)
    start4.pack(side = tk.TOP)
    
    start4.bind("<Enter>", lambda e: create_window(event = e, txt  = 'start precheck (low resolution analysis)'))
    start4.bind("<Leave>", leave_window)
    
    
    tile_start_left = tk.Frame(fr_left)
    tile_start_left.pack(side =tk.TOP)
    
    
    start5a = ttk.Button(tile_start_left, text = 'start tile analysis', width = 20, command = tile_anal)
    start5a.pack(side=tk.LEFT)
    
    start5a.bind("<Enter>", lambda e: create_window(event = e, txt  = 'full resolution tile analysis is performed sequential or parallel'))
    start5a.bind("<Leave>", leave_window)
    
    for m in [('par', 'parallel'), ('seq', 'sequential')]:
        r = ttk.Radiobutton(tile_start_left, text = m[0], value = m[1], variable = seq_par_0)
        r.pack(side=tk.LEFT, padx = 10)
    
    
    start_excl = ttk.Button(fr_left, text = 'exclude tiles', width = 60, command = tile_exclude)
    start_excl.pack(side = tk.TOP)
    start_excl.bind("<Enter>", lambda e: create_window(event = e, txt  = 'Exclude tiles with artifacts.\nThis generates an Excel-file with all excluded tiles.\nThe summarize function will use this list to calculate the % of\nDAB positive tissue with or without the excluded tiles.\nPrecondition: tile analysis completed (needs analysis excel file)'))
    start_excl.bind("<Leave>", leave_window)
    
    
    
    fr_right = ttk.Frame(fr_mid)   ### right subframe, batch area
    fr_right.pack(side = tk.LEFT)
    
    lb_r1 = tk.Label(fr_right, text = 'Batch Area')
    lb_r1.pack(side = tk.TOP)
    
    b_r1 = tk.Button(fr_right, text = 'select images(s)', command = sel_files)
    b_r1.pack(side = tk.TOP)
    b_r1.bind("<Enter>", lambda e: create_window(event = e, txt  = 'All image files of chosen type are selected and listed below.\nSecond column gives scene index (czi only)\n& last column gives ROI (list may be empty, which means no ROI is applied).\nTo define a ROI, select the image in the "Single Area" and use the "setROI" function.\nClick again on "select image(s)" to use the ROI  in the Batch Area.\\nValues can be changed manually.'))
    b_r1.bind("<Leave>", leave_window)
    
    
    legend = tk.Label(fr_right, text = 'ImageFile : (SceneNr : )? : [ (ROI borders)? ] ')
    legend.pack(side = tk.TOP)
    
    st_r = scrolledtext.ScrolledText(fr_right, wrap = None, height = 8, width = 70, font = fs_text, bg = 'lightgrey')
    st_r.pack(side = tk.TOP,  fill = tk.X, padx = 15)
    
    
    start_batch1 = ttk.Button(fr_right, text = 'start precheck loop' , width = 58, command = startAllPre)
    start_batch1.pack(side = tk.TOP)
    
    start_batch1.bind("<Enter>", lambda e: create_window(event = e, txt  = 'start precheck (low resolution analysis) on all images listed above'))
    start_batch1.bind("<Leave>", leave_window)
    
    tile_start_right = tk.Frame(fr_right)
    tile_start_right.pack(side =tk.TOP)
    
    
    start_batch2a = ttk.Button(tile_start_right, text = 'start tile analysis loop', width = 20, command = startAllTile)
    start_batch2a.pack(side=tk.LEFT)
    
    start_batch2a.bind("<Enter>", lambda e: create_window(event = e, txt  = 'start full resolution tile analysis on all images listed above'))
    start_batch2a.bind("<Leave>", leave_window)
    
    for m in [('par', 'parallel'), ('seq', 'sequential')]:
        r = ttk.Radiobutton(tile_start_right, text = m[0], value = m[1], variable = seq_par)
        r.pack(side=tk.LEFT, padx = 10)

    
    ttk.Separator(root,orient = 'horizontal' ).pack(side = tk.TOP, fill = tk.X, expand = True, pady = 5)
    
    fm_14=ttk.Frame(root)
    fm_14.pack(side=tk.TOP)
    
    lnpz = ttk.Button(fm_14, text = 'load npz-file & save tile-specific histogram figure', width = 58, command = load_npz)
    lnpz.pack(side=tk.TOP)
    
    lnpz.bind("<Enter>", lambda e: create_window(event = e, 
                     txt  = 'Warning: time-consuming for large images with many tiles\nConsider using a ROI of the area you are interested in'))
    lnpz.bind("<Leave>", leave_window)
    
    summ = ttk.Button(fm_14, text = 'summarize' , width = 58, command = summarize)
    summ.pack(side = tk.TOP)
    
    summ.bind("<Enter>", lambda e: create_window(event = e, txt  = 'loop through all analysis.xlsx files of chosen type and summarize results'))
    summ.bind("<Leave>", leave_window)
    
    ttk.Separator(root,orient = 'horizontal' ).pack(side = tk.TOP, fill = tk.X, expand = True, pady = 5)
    
    fm_15 = ttk.Frame(root)
    fm_15.pack(side = tk.TOP, fill = tk.X)
    
    fm_15a = ttk.Frame(root)
    fm_15a.pack(side = tk.TOP)
    
    f_val_label = tk.Label(fm_15a, text = 'file value:')
    f_val_label.pack(side=tk.LEFT,padx = 5)
    f_val_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'Whether the image with the min , max or median\nDAB-positive percentage is selected. Special_xlsx lets\nyou pick one analysis file by hand instead.'))
    f_val_label.bind("<Leave>", leave_window)
    f_val = ttk.Combobox(fm_15a, textvariable=sel_filevalue, width = 10)
    f_val['values'] = ['max', 'min','median','special_xlsx']
    f_val['state'] = 'readonly'
    f_val.pack(side = tk.LEFT)
    
    f_win_label = tk.Label(fm_15a, text = 'window value:')
    f_win_label.pack(side=tk.LEFT,padx = 5)
    f_win_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'whether the close-up with the min , max or mean\nDAB-positive percentage within that image is selected'))
    f_win_label.bind("<Leave>", leave_window)
    f_win = ttk.Combobox(fm_15a, textvariable=sel_winvalue, width = 10)
    f_win['values'] = ['max', 'min','mean']
    f_win['state'] = 'readonly'
    f_win.pack(side = tk.LEFT)
    
    f_win_pos_label = ttk.Label(fm_15a, text = 'top left tile:')
    f_win_pos_label.pack(side=tk.LEFT,padx = 5)
    f_win_pos_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'chose top left tile of close-up window to show a specific\ninstead of the mean, min or max area\n(this ignores the "window value" selection)'))
    f_win_pos_label.bind("<Leave>", leave_window)
    f_win_pos = ttk.Entry(fm_15a, width = 5) 
    f_win_pos.pack(side = tk.LEFT)

    
    
    tile_label = tk.Label(fm_15a, text = 'tile selection:')
    tile_label.pack(side=tk.LEFT, padx = 5)
    tile_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'whether all tiles (Total) or only central tiles (Central)\nare considered for the close-up selection'))
    tile_label.bind("<Leave>", leave_window)
    f_tile = ttk.Combobox(fm_15a, textvariable=sel_tilesel, width = 10)
    f_tile['values'] = ['Central', 'Total']
    f_tile['state'] = 'readonly'
    f_tile.pack(side = tk.LEFT)
    
    ign_exclude = tk.Label(fm_15a, text = 'ignore exclude:')
    ign_exclude.pack(side=tk.LEFT, padx=5)
    ign_exclude.bind("<Enter>", lambda e: create_window(event = e, txt  = 'when active, excluded tiles are not considered for the close-up selection'))
    ign_exclude.bind("<Leave>", leave_window)
    ign_b = ttk.Checkbutton(fm_15a,text = "", takefocus = 0, variable = ign_excl,
                            onvalue = 1, offvalue = 0)
    ign_b.pack(side=tk.LEFT)
    
    
    fm_15b = ttk.Frame(root)
    fm_15b.pack(side = tk.TOP)
    
    hcf_label = tk.Label(fm_15a, text = 'h-close-up factor:')
    hcf_label.pack(side=tk.LEFT, padx = 5)
    hcf_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'how many tiles the close-up spans in height'))
    hcf_label.bind("<Leave>", leave_window)
    hcf_e = tk.Entry(fm_15a, width = 4)
    hcf_e.pack(side=tk.LEFT)
    hcf_e.insert(0,2)
    
    wcf_label = tk.Label(fm_15b, text = 'w-close-up factor:')
    wcf_label.pack(side=tk.LEFT, padx = 5)
    wcf_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'how many tiles the close-up spans in width'))
    wcf_label.bind("<Leave>", leave_window)
    wcf_e = tk.Entry(fm_15b, width = 4)
    wcf_e.pack(side=tk.LEFT)
    wcf_e.insert(0,2)
    
    sc_label = tk.Label(fm_15b, text = 'scale bar whole (mm):')
    sc_label.pack(side=tk.LEFT, padx=5)
    sc_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'length of the scale bar in the whole image, in mm'))
    sc_label.bind("<Leave>", leave_window)
    sc_e = tk.Entry(fm_15b, width = 4)
    sc_e.pack(side=tk.LEFT)
    sc_e.insert(0,2)
    
    sc_labelX = tk.Label(fm_15b, text = 'scale bar closeup (um):')
    sc_labelX.pack(side=tk.LEFT, padx = 5)
    sc_labelX.bind("<Enter>", lambda e: create_window(event = e, txt  = 'length of the scale bar in the close-up, in μm'))
    sc_labelX.bind("<Leave>", leave_window)
    sc_eX = tk.Entry(fm_15b, width = 4)
    sc_eX.pack(side=tk.LEFT)
    sc_eX.insert(0,200)
    
    sb_col_label = tk.Label(fm_15b, text = 'scale bar color:')
    sb_col_label.pack(side=tk.LEFT, padx = 5)
    sb_col_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'colour of the scale bar and its label.\nWhite stands out on dark tissue in the close-up,\nbut is invisible on the bright background\nof the whole-slide image.'))
    sb_col_label.bind("<Leave>", leave_window)
    sb_col_def = ttk.Combobox(fm_15b, textvariable=sel_scalebar_col, width = 6)
    sb_col_def['values'] = ['black', 'white']
    sb_col_def['state'] = 'readonly'
    sb_col_def.pack(side = tk.LEFT)
    
    scfw_label = tk.Label(fm_15b, text = 'scale factor whole:')
    scfw_label.pack(side=tk.LEFT, padx = 5)
    scfw_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'scale factor for the whole image'))
    scfw_label.bind("<Leave>", leave_window)
    scfw_e = tk.Entry(fm_15b, width = 4)
    scfw_e.pack(side=tk.LEFT)
    scfw_e.insert(0,0.1)
    
    scfc_label = tk.Label(fm_15b, text = 'scale factor closeup:')
    scfc_label.pack(side=tk.LEFT, padx = 5)
    scfc_label.bind("<Enter>", lambda e: create_window(event = e, txt  = 'scale factor closeup\n(please note that size-dependent object exclusion works only without downscaling)'))
    scfc_label.bind("<Leave>", leave_window)
    scfc_e = tk.Entry(fm_15b, width = 4)
    scfc_e.pack(side=tk.LEFT)
    scfc_e.insert(0,1)
    
    fm_15c = ttk.Frame(root)
    fm_15c.pack(side = tk.TOP, fill = tk.X)
    
    close_up = ttk.Button(fm_15c, text = 'close_up' , width = 58, command = close_up)
    close_up.pack(side = tk.TOP)
    
    close_up.bind("<Enter>", lambda e: create_window(event = e, txt  = 'produce close-up pictures'))
    close_up.bind("<Leave>", leave_window)
    
    
    ttk.Separator(root,orient = 'horizontal' ).pack(side = tk.TOP, fill = tk.X, expand = True, pady = 5)
    
    fm_19 = ttk.Frame(root)
    fm_19.pack(side=tk.TOP, fill = tk.X)
    
    l19_1 = tk.Label(fm_19, text = '   Note: ')
    l19_1.pack(side = tk.LEFT, padx = 6)
    m19_1 = tk.Message(fm_19, textvariable = msg, fg = 'red', width = 800)
    m19_1.pack(side = tk.LEFT, fill = tk.X)
    
    
    fm_22 = ttk.Frame(root)
    fm_22.pack(side=tk.TOP,fill=tk.X)
    # Progressbar
    pb = ttk.Progressbar(fm_22, mode="determinate", orient='horizontal' , maximum  = 100) 
    ###pb.pack(side = tk.TOP, fill="x", padx=20, pady=10)
    
    # Statusanzeige
    pblabel = ttk.Label(fm_22, textvariable=pb_status_var)
    ###pblabel.pack(side=tk.TOP)
    
    busyBar = ttk.Progressbar(fm_22, mode="indeterminate", orient='horizontal' , length = 200)
    ###busyBar.pack(side = tk.TOP)
    busyLabel = ttk.Label(fm_22, textvariable=busy_status_var)
    busyLabel.pack(side=tk.TOP)
    
    fm_24 = ttk.Frame(root)
    fm_24.pack(side=tk.TOP, fill = tk.X)

    
    discl = ttk.Label(fm_24, text = 'LEGAL DISCLAIMER', font = label_font, borderwidth = 10, relief="sunken")
    discl.bind("<Enter>", lambda e: create_window(event = e, 
                                                  txt  = f'{PROGRAM_NAME} {software_version} — Copyright (C) {COPYRIGHT_YEARS} {HOLDERS}\n'
                                                         f'FOR RESEARCH USE ONLY — not a medical device, not for diagnostic use.\n'
                                                         f'This program comes with ABSOLUTELY NO WARRANTY, to the extent permitted\n'
                                                         f'by applicable law. It is free software and you are welcome to redistribute\n'
                                                         f'it under the terms of the GNU General Public License, version 3 or later.\n'
                                                         f'Source code: {PROJECT_URL}\n'
                                                         f'Licence: {LICENSE_URL}\n'
                                                         f'Contact: {CONTACT_EMAIL}'
                                                        ))
    discl.bind("<Leave>", leave_window)
    discl.pack(side = tk.TOP, padx = 20, expand = True)
    
    c24_1 = ttk.Button(fm_24,text='exit', command = my_exit)
    c24_1.pack(side = tk.TOP, pady = 10)
    
    fm_25 = ttk.Frame(root)
    fm_25.pack(side=tk.TOP, fill = tk.X)
    
    cr = tk.Label(fm_25, text = f'{PROGRAM_NAME} {software_version} © {COPYRIGHT_YEARS} {HOLDERS} · '
                                 'GPL-3.0-or-later · NO WARRANTY, any liability is excluded · '
                                 'research use only · see LEGAL DISCLAIMER for details'
                                 )
    cr.pack(side = tk.RIGHT)
    
    xroot.create_window((0, 0), window=root, anchor="nw")
    xroot.configure(yscrollcommand=xroot_scrollbar.set)
    xroot.bind('<Configure>', lambda e: xroot.configure(scrollregion = xroot.bbox("all")))
    xroot.bind_all("<MouseWheel>", _on_mouse_wheel)
    
    
    run_startup_notice(
                 f'Copyright (C) {COPYRIGHT_YEARS} {HOLDERS}\n'
                 f'FOR RESEARCH USE ONLY.\n'
                 f'{PROGRAM_NAME} is not a medical device. It is not intended, and must not be '
                 f'used, for clinical diagnosis, for guiding patient treatment or for any other '
                 f'diagnostic procedure. Results must be reviewed by a qualified researcher.\n'
                 f'This program is free software: you can redistribute it and/or modify it under '
                 f'the terms of the GNU General Public License as published by the Free Software '
                 f'Foundation, either version 3 of the License, or (at your option) any later version.\n'
                 f'This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; '
                 f'without even the implied warranty of MERCHANTABILITY or FITNESS '
                 f'FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details. '
                 f'\n'
                 f'Any liability is excluded. To the extent that such an exclusion is not '
                 f'permitted by applicable law, liability is limited to the maximum extent '
                 f'that applicable law does permit.\n'
                 f'Source code: {PROJECT_URL}\n'
                 f'Contact: {CONTACT_EMAIL}\n', 
                 software_version, 
                 parent=win,
                 title=f'{PROGRAM_NAME} {software_version}'
                 )
                   

    
    win.protocol("WM_DELETE_WINDOW", my_exit)
    win.mainloop()


if __name__ == "__main__":
    import multiprocessing as mp
    mp.freeze_support()

    if len(sys.argv) > 1 and sys.argv[1] == "--executor_czi":
        from CZI_tile_executor import main as executor_main
        executor_main()
    elif len(sys.argv) > 1 and sys.argv[1] == "--executor_osl":
        from OSL_tile_executor import main as executor_main
        executor_main()
    else:
        gui_main()

