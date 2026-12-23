# -*- coding: utf-8 -*-
# Copyright (c) 2020-2026 Salvador E. Tropea
# Copyright (c) 2020-2026 Instituto Nacional de Tecnología Industrial
# License: AGPL-3.0
# Project: KiBot (formerly KiPlot)
from contextlib import contextmanager
import os
import re
import json
from datetime import datetime
import shlex
from shutil import copy2
from sys import exit, exc_info
import tempfile
from traceback import extract_stack, format_list, print_tb
from typing import Optional, NoReturn, TYPE_CHECKING
from .misc import (EXIT_BAD_ARGS, W_DATEFORMAT, W_UNKVAR, WRONG_INSTALL, CORRUPTED_PRO, hide_stderr, KICAD_VERSION_9_0_5,
                   MOD_EXCLUDE_FROM_POS_FILES, MOD_EXCLUDE_FROM_BOM, MOD_BOARD_ONLY, MOD_SMD, MOD_THROUGH_HOLE, MOD_VIRTUAL,
                   MOD_ALLOW_MISSING_COURTYARD, KIPY_ERROR)
from .log import get_logger

logger = get_logger(__name__)
# KiCad 6 uses IUs for SVGs, with option for SVG_Precision
# KiCad 5 uses a very different scale based on inches
# KiCad 7 uses mm
KICAD5_SVG_SCALE = 116930/297002200
# Characters we don't want in a file name
INVALID_CHARS = r'[?%*:|"<>]'
KICAD_DYNAMIC_VARS = {'VARIANT', 'VARIANT_DESC', 'SHEETNAME', 'SHEETPATH', 'SHEETFILE'}


class ChamferedRectCorners(object):
    pass


class ViaDimension(object):
    def __init__(self, diameter, drill):
        self.m_Diameter = diameter
        self.m_Drill = drill


class GS(object):
    """
    Class to keep the global settings.
    Is a static class, just a placeholder for some global variables.
    """
    # PCB name and useful parts
    pcb_file = None      # /.../dir/pcb.kicad_pcb
    pcb_no_ext = None    # /.../dir/pcb
    pcb_dir = None       # /.../dir
    pcb_basename = None  # pcb
    pcb_fname = None     # pcb.kicad_pcb
    pcb_last_dir = None  # dir
    # SCH name and useful parts
    sch_file = None      # /.../dir/file.sch
    sch_no_ext = None    # /.../dir/file
    sch_dir = None       # /.../dir
    sch_last_dir = None  # dir
    sch_basename = None  # file
    sch_fname = None     # file.kicad_sch
    # Project and useful parts
    pro_file = None      # /.../dir/file.kicad_pro (or .pro)
    pro_no_ext = None    # /.../dir/file
    pro_dir = None       # /.../dir
    pro_last_dir = None  # dir
    pro_basename = None  # file
    pro_fname = None     # file.kicad_pro (or .pro)
    pro_ext = '.pro'
    pro_variables = None  # KiCad 6 text variables defined in the project
    pro_bom_settings = None  # KiCad BoM settings from the project
    pro_bom_fmt_settings = None  # KiCad BoM file format options
    pro_bom_export_filename = ''  # KiCad BoM file name, for the extension
    vars_regex = re.compile(r'\$\{([^\}]+)\}')
    # Main output dir
    out_dir = None
    out_dir_in_cmd_line = False
    # Content of the "filters" preflight
    filter_file = None
    filters = None
    board = None
    sch = None
    debug_enabled = False
    debug_level = 0
    kibot_version = None
    n = datetime.now()
    on_windows = False
    on_macos = False
    kicad_version = ''
    kicad_conf_path = None
    kicad_share_path = None
    kicad_dir = 'kicad'
    kicad_cli = 'kicad-cli'
    kicad_plugins_dirs = []
    # KiCad version: major*1e6+minor*1e3+patch
    kicad_version_n = 0
    kicad_version_major = 0
    kicad_version_minor = 0
    kicad_version_patch = 0
    # Data from the SCH because it doesn't have a Python API
    sch_title = None
    sch_date = None
    sch_rev = None
    sch_comp = None
    sch_com = [None]*9
    # Data from the board title block
    pcb_title = None
    pcb_date = None
    pcb_rev = None
    pcb_comp = None
    pcb_com = [None]*9
    # Current variant/s
    variant = None
    # All the outputs
    outputs = None
    # Name for the output we are generating
    current_output = None
    test_boolean = True
    test_number = 5
    stackup = None
    # Preprocessor definitions
    cli_defines = {}
    ci_cd_detected = False
    stop_flag = False
    errors_ignored = False    # We ignored at least one error
    keep_temporals = False    # Selected from command line
    # KiCad API, filled by import_kicad_api() (called by detect_kicad())
    pn = None      # pcbnew module
    if TYPE_CHECKING:
        import kipy
        kp = kipy
    else:
        kp = None      # kipy (kicad-python) module
    # kipy details
    kp_pcb = None  # KiCad object used to load the PCB, I hope it can be unified
    enabled_layers = set()  # List of layers enabled in the last loaded PCB
    # Maximum recursive replace
    MAXDEPTH = 20
    MAXDEPTH_OUTPUTS = 20
    # VIATYPE, not exported by KiCad 5 (6, 7, 8 and 9 defines it the same way)
    # For KiCad 10 we adjust it
    VIATYPE_THROUGH = 3
    VIATYPE_BLIND_BURIED = 2
    VIATYPE_MICROVIA = 1
    #
    # KiCad layers from pcbnew or kicad-python
    # Collected in __main__.py mainly used by layers.py
    #
    # Default names
    DEFAULT_LAYER_NAMES = {}
    # Default descriptions
    DEFAULT_LAYER_DESC = {
        'F.Cu': 'Front copper',
        'B.Cu': 'Bottom copper',
        'F.Adhes': 'Front adhesive (glue)',
        'B.Adhes': 'Bottom adhesive (glue)',
        'F.Adhesive': 'Front adhesive (glue)',
        'B.Adhesive': 'Bottom adhesive (glue)',
        'F.Paste': 'Front solder paste',
        'B.Paste': 'Bottom solder paste',
        'F.SilkS': 'Front silkscreen (artwork)',
        'B.SilkS': 'Bottom silkscreen (artwork)',
        'F.Silkscreen': 'Front silkscreen (artwork)',
        'B.Silkscreen': 'Bottom silkscreen (artwork)',
        'F.Mask': 'Front soldermask (negative)',
        'B.Mask': 'Bottom soldermask (negative)',
        'Dwgs.User': 'User drawings',
        'User.Drawings': 'User drawings',
        'Cmts.User': 'User comments',
        'User.Comments': 'User comments',
        'Eco1.User': 'For user usage 1',
        'Eco2.User': 'For user usage 2',
        'User.Eco1': 'For user usage 1',
        'User.Eco2': 'For user usage 2',
        'Edge.Cuts': 'Board shape',
        'Margin': 'Margin relative to edge cut',
        'F.CrtYd': 'Front courtyard area',
        'B.CrtYd': 'Bottom courtyard area',
        'F.Courtyard': 'Front courtyard area',
        'B.Courtyard': 'Bottom courtyard area',
        'F.Fab': 'Front documentation',
        'B.Fab': 'Bottom documentation',
        'User.1': 'User layer 1',
        'User.2': 'User layer 2',
        'User.3': 'User layer 3',
        'User.4': 'User layer 4',
        'User.5': 'User layer 5',
        'User.6': 'User layer 6',
        'User.7': 'User layer 7',
        'User.8': 'User layer 8',
        'User.9': 'User layer 9',
    }
    DEFAULT_INNER_LAYER_NAMES = set()
    # ID to default (canonical) name table
    ID_2_DEFAULT_NAME = None
    # KiCad 6 renamed some layers, this the translation
    KICAD6_RENAME = {
        'F.Adhes': 'F.Adhesive',
        'B.Adhes': 'B.Adhesive',
        'F.SilkS': 'F.Silkscreen',
        'B.SilkS': 'B.Silkscreen',
        'Dwgs.User': 'User.Drawings',
        'Cmts.User': 'User.Comments',
        'Eco1.User': 'User.Eco1',
        'Eco2.User': 'User.Eco2',
        'F.CrtYd': 'F.Courtyard',
        'B.CrtYd': 'B.Courtyard',
    }
    F_Cu = None
    B_Cu = None
    F_Adhes = None
    B_Adhes = None
    F_Paste = None
    B_Paste = None
    F_SilkS = None
    B_SilkS = None
    F_Mask = None
    B_Mask = None
    F_Fab = None
    B_Fab = None
    Edge_Cuts = None
    Cmts_User = None
    #
    # Global defaults
    #
    # Options from command line
    cli_global_defs = {}
    # The variant value, but already solved
    solved_global_variant = None
    # This is used as default value for classes supporting "output" option
    def_global_output = '%f-%i%I%v.%x'
    def_work_layer = 'Margin'
    # The class that controls the global options
    class_for_global_opts = None
    # The last tree we used to configure it
    globals_tree = None
    # The value we use for the check_zone_fills example
    check_zone_fills_example = True
    # Global options
    global_allow_component_ranges = None
    global_always_warn_about_paste_pads = None
    global_cache_3d_resistors = None
    global_castellated_pads = None
    global_code_page_fallback = None
    global_colored_tht_resistors = None
    global_copper_thickness = None
    global_cross_footprints_for_dnp = None
    global_dnp_cross_top_layer = None
    global_dnp_cross_bottom_layer = None
    global_cross_no_body = None
    global_csv_accept_no_ref = None
    global_date_format = None
    global_date_time_format = None
    global_default_resistor_tolerance = None
    global_drc_exclusions_workaround = None
    global_dir = None
    global_disable_3d_alias_as_env = None
    global_drill_size_increment = None
    global_edge_connector = None
    global_edge_plating = None
    global_extra_pth_drill = None
    global_field_3D_model = None
    global_field_current = None
    global_field_dist_part_number = None
    global_field_distributor = None
    global_field_lcsc_part = None
    global_field_manufacturer = None
    global_field_package = None
    global_field_part_number = None
    global_field_power = None
    global_field_temp_coef = None
    global_field_tolerance = None
    global_field_voltage = None
    global_hide_excluded = None
    global_git_diff_strategy = None
    global_impedance_controlled = None
    global_invalidate_pcb_text_cache = None
    global_update_pcb_text_cache = None
    global_kiauto_time_out_scale = None
    global_kiauto_wait_start = None
    global_kicad_cross_mechanism = None
    global_layer_defaults = None
    global_include_components_from_pcb = None
    global_use_pcb_fields = None
    #  This value will overwrite GS.def_global_output if defined
    #  Classes supporting global "output" option must call super().__init__()
    #  after defining its own options to allow Optionable do the overwrite.
    global_output = None
    global_pcb_finish = None
    global_pcb_image_prefix = None
    global_pcb_material = None
    global_pcb_material_color = None
    global_remove_3D_models_for_dnp = None
    global_remove_solder_paste_for_dnp = None
    global_remove_solder_mask_for_dnp = None
    global_remove_adhesive_for_dnp = None
    global_resources_dir = None
    global_restore_project = None
    global_sch_image_prefix = None
    global_set_text_variables_before_output = None
    global_set_text_variables_sheet_title = None
    global_set_text_variables_sheet_title_min = None
    global_set_text_variables_sheet_title_default = None
    global_schematic_sheet_name_workaround = None
    global_silk_screen_color = None
    global_silk_screen_color_bottom = None
    global_silk_screen_color_top = None
    global_solder_mask_color = None
    global_solder_mask_color_bottom = None
    global_solder_mask_color_top = None
    global_solder_paste_color = None
    global_str_yes = None
    global_str_no = None
    global_time_format = None
    global_time_reformat = None
    global_units = None
    global_use_dir_for_preflights = None
    global_use_os_env_for_expand = None
    global_variant = None
    global_vrml_3d_model_workaround = None
    # Only for v7+
    global_allow_blind_buried_vias = None
    global_allow_microvias = None
    global_erc_grid = None
    global_kicad_dnp_applied = None
    global_kicad_dnp_applies_to_3D = None
    global_kicad_default_variant = None
    global_cross_using_kicad = None
    global_work_layer = None
    # Only for KiCad 9+
    global_disable_kicad_cross_on_fab = None
    # Only for KiCad 10+
    global_allow_blind_vias = None
    global_allow_buried_vias = None
    pasteable_cmd = shlex.join if hasattr(shlex, 'join') else lambda x: str(x)   # novermin

    @staticmethod
    def set_sch(name: str):
        if name:
            name = os.path.abspath(name)
            GS.sch_file = name
            GS.sch_fname = os.path.basename(name)
            GS.sch_basename = os.path.splitext(GS.sch_fname)[0]
            GS.sch_no_ext = os.path.splitext(name)[0]
            GS.sch_dir = os.path.dirname(name)
            GS.sch_last_dir = os.path.basename(GS.sch_dir)

    @staticmethod
    def set_pcb(name: str):
        if name:
            name = os.path.abspath(name)
            GS.pcb_file = name
            GS.pcb_fname = os.path.basename(name)
            GS.pcb_basename = os.path.splitext(GS.pcb_fname)[0]
            GS.pcb_no_ext = os.path.splitext(name)[0]
            GS.pcb_dir = os.path.dirname(name)
            GS.pcb_last_dir = os.path.basename(GS.pcb_dir)

    @staticmethod
    def set_pro(name: str):
        if name:
            name = os.path.abspath(name)
            GS.pro_file = name
            GS.pro_fname = os.path.basename(name)
            GS.pro_basename = os.path.splitext(GS.pro_fname)[0]
            GS.pro_no_ext = os.path.splitext(name)[0]
            GS.pro_dir = os.path.dirname(name)
            GS.pro_last_dir = os.path.basename(GS.pro_dir)

    @staticmethod
    def load_pro_variables():
        if GS.pro_variables is not None:
            return GS.pro_variables
        if GS.pro_file is None or GS.pro_ext == '.pro':
            return {}
        # Get the text_variables
        with open(GS.pro_file, 'rt') as f:
            pro_text = f.read()
        try:
            data = json.loads(pro_text)
        except Exception:
            GS.exit_with_error('Corrupted project {}'.format(GS.pro_file), CORRUPTED_PRO)
        GS.pro_variables = data.get('text_variables', {})
        logger.debug("Current text variables: {}".format(GS.pro_variables))
        return GS.pro_variables

    @staticmethod
    def load_pro_bom_settings():
        if GS.pro_bom_settings is not None:
            return GS.pro_bom_settings
        if GS.pro_file is None or GS.pro_ext == '.pro':
            return {}
        # Get the bom settings
        with open(GS.pro_file, 'rt') as f:
            pro_text = f.read()
        try:
            data = json.loads(pro_text)
        except Exception:
            GS.exit_with_error('Corrupted project {}'.format(GS.pro_file), CORRUPTED_PRO)
        schematic = data.get('schematic', {})
        GS.pro_bom_settings = schematic.get('bom_settings', {})
        GS.pro_bom_fmt_settings = schematic.get('bom_fmt_settings', {})
        GS.pro_bom_export_filename = schematic.get('bom_export_filename', '')
        logger.debug("Current bom_settings: {}".format(GS.pro_bom_settings))
        return GS.pro_bom_settings

    @staticmethod
    def load_pro_bom_fmt_settings():
        if GS.pro_bom_fmt_settings is None:
            GS.load_pro_bom_settings()
        return GS.pro_bom_fmt_settings

    @staticmethod
    def read_pro():
        if not GS.pro_file:
            return None
        # Note: We use binary mode to preserve the original end of lines
        # Otherwise git could see changes in the file
        with open(GS.pro_file, 'rb') as f:
            pro = f.read()
        prl_name = GS.pro_file[:-3]+'prl'
        prl = None
        if os.path.isfile(prl_name):
            with open(prl_name, 'rb') as f:
                prl = f.read()
        dru_name = GS.pro_file[:-3]+'dru'
        dru = None
        if os.path.isfile(dru_name):
            with open(dru_name, 'rb') as f:
                dru = f.read()
        return (pro, prl, dru)

    @staticmethod
    def write_pro(data):
        if not GS.pro_file or data is None:
            return
        with open(GS.pro_file, 'wb') as f:
            f.write(data[0])
        if data[1] is not None:
            with open(GS.pro_file[:-3]+'prl', 'wb') as f:
                f.write(data[1])
        if data[2] is not None:
            with open(GS.pro_file[:-3]+'dru', 'wb') as f:
                f.write(data[2])

    @staticmethod
    def load_sch_title_block():
        if GS.sch_title is not None:
            return
        assert GS.sch is not None
        GS.sch_title = GS.sch.title
        GS.sch_date = GS.sch.date
        GS.sch_rev = GS.sch.revision
        GS.sch_comp = GS.sch.company
        GS.sch_com = GS.sch.comment

    @staticmethod
    def format_date(d, fname, what):
        if not d:
            return datetime.fromtimestamp(os.path.getmtime(fname)).strftime(GS.global_date_time_format)
        elif GS.global_time_reformat:
            try:
                dt = datetime.fromisoformat(d)
            except ValueError as e:
                logger.warning(W_DATEFORMAT+"Trying to reformat {} time, but not in ISO format ({})".format(what, d))
                logger.warning(W_DATEFORMAT+"Problem: {}".format(e))
                logger.warning(W_DATEFORMAT+"You should enter the date in the title block using YYYY-MM-DD format")
                logger.warning(W_DATEFORMAT+"Then adjust `date_time_format` global variable to your preference")
                return d
            return dt.strftime(GS.global_date_format)
        return d

    @staticmethod
    def p2v_k7(point):
        """ KiCad v7 changed various wxPoint args to VECTOR2I.
            This helper changes the types accordingly """
        if GS.ki8:
            return GS.pn.VECTOR2I(point.x, point.y)
        elif GS.ki7:
            return GS.pn.VECTOR2I(point)
        return point

    def angle_pn(ang):
        if hasattr(GS.pn, 'EDA_ANGLE'):
            # Here we can't use KiCad version because the nasty pcb_transition can be patching it
            return GS.pn.EDA_ANGLE(ang*10, GS.pn.TENTHS_OF_A_DEGREE_T)
        return ang*10

    def angle_kp(ang):
        return GS.kp.geometry.Angle.from_degrees(ang)

    def angle_as_double(ang):
        if isinstance(ang, float):
            return ang
        # Here we can't use KiCad version because the nasty pcb_transition can be patching it
        return ang.AsDegrees()

    @staticmethod
    def get_modules_k6():
        return GS.board.GetFootprints()

    @staticmethod
    def get_modules_board_k6(board):
        return board.GetFootprints()

    @staticmethod
    def get_modules_kp():
        return GS.board.get_items(GS.kp.proto.common.types.KiCadObjectType.KOT_PCB_FOOTPRINT)

    @staticmethod
    def get_modules_board_kp(board):
        return board.get_items(GS.kp.proto.common.types.KiCadObjectType.KOT_PCB_FOOTPRINT)

    @staticmethod
    def get_tracks_kp(board=None):
        board = board or GS.board
        return board.get_tracks()

    @staticmethod
    def get_tracks_pn(board=None):
        board = board or GS.board
        return [t for t in board.GetTracks() if t.GetClass() == 'PCB_TRACK']

    @staticmethod
    def get_vias_kp(board=None):
        board = board or GS.board
        return board.get_vias()

    @staticmethod
    def get_vias_pn(board=None):
        board = board or GS.board
        return [t.Cast() for t in board.GetTracks() if t.GetClass() == 'PCB_VIA']

    @staticmethod
    def get_aux_origin_pn():
        if GS.board is None:
            return GS.pn.wxPoint(0, 0)
        settings = GS.board.GetDesignSettings()
        return settings.GetAuxOrigin()

    @staticmethod
    def get_aux_origin_kp():
        if GS.board is None:
            return GS.kp.geometry.Vector2.from_xy(0, 0)
        return GS.board.get_origin(GS.BOT_DRILL)

    @staticmethod
    def get_absolute_origin_pn():
        return GS.pn.wxPoint(0, 0)

    @staticmethod
    def get_absolute_origin_kp():
        if GS.board is None:
            return GS.kp.geometry.Vector2.from_xy(0, 0)
        return GS.board.get_origin(GS.BOT_GRID)

    @staticmethod
    def fp_get_texts_pn(footprint):
        """ Returns just texts associated with the footprint, not fields """
        return {gi.GetText().strip() for gi in footprint.GraphicalItems() if gi.GetClass() in ['MTEXT', 'PCB_TEXT']}

    @staticmethod
    def fp_get_texts_kp(footprint):
        return {item.value.strip() for item in footprint.definition.items
                if isinstance(item, (GS.kp.board_types.BoardText, GS.kp.board_types.BoardTextBox))}

    @staticmethod
    def fp_get_models_pn(footprint):
        return list(footprint.Models())

    @staticmethod
    def fp_get_models_kp(footprint):
        return footprint.definition.models

    @staticmethod
    def fp_set_models_pn(footprint, new_models):
        """ Sets the list of 3D models for the footprint """
        cur_models = footprint.Models()
        while not cur_models.empty():
            cur_models.pop()
        for model in reversed(new_models):
            cur_models.append(model)

    @staticmethod
    def fp_set_models_kp(footprint, new_models):
        """ Sets the list of 3D models for the footprint.
            It first removes the old ones, not needed if just changing the filenames """
        GS.fp_remove_all_models_kp(footprint)
        footprint.items = footprint.items+new_models

    @staticmethod
    def fp_remove_all_models_pn(footprint):
        rem_m_models = []
        models = footprint.Models()
        while not models.empty():
            rem_m_models.append(models.pop())
        return rem_m_models

    @staticmethod
    def fp_remove_all_models_kp(footprint):
        models = footprint.definition.models
        # TODO: this should have remove_items
        footprint.items = [item for item in footprint.definition.items
                           if not isinstance(item, GS.kp.board_types.Footprint3DModel)]
        return models

    @staticmethod
    def m3d_get_filename_pn(m3d):
        return m3d.m_Filename

    @staticmethod
    def m3d_get_filename_kp(m3d):
        return m3d.filename

    @staticmethod
    def m3d_set_filename_pn(m3d, filename):
        old = m3d.m_Filename
        m3d.m_Filename = filename
        return old

    @staticmethod
    def m3d_set_filename_kp(m3d, filename):
        old = m3d.filename
        m3d.filename = filename
        return old

    @staticmethod
    def update_items_kp(container, items):
        container.update_items(items)

    @staticmethod
    def update_items_pn(container, items):
        # PCBNew works on the actual data, no need to send it to KiCad
        pass

    @staticmethod
    def fp_get_position_pn(footprint):
        return footprint.GetPosition()

    @staticmethod
    def fp_get_position_kp(footprint):
        return footprint.position

    @staticmethod
    def fp_get_layer_kp(footprint):
        return footprint.layer

    @staticmethod
    def fp_get_layer_pn(footprint):
        return footprint.GetLayer()

    @staticmethod
    def fp_get_size_pn(footprint):
        r = footprint.GetFpPadsLocalBbox()
        return (r.GetWidth(), r.GetHeight())

    @staticmethod
    def fp_get_size_kp(footprint):
        pads = footprint.definition.pads
        if not pads:
            return (0, 0)
        bb = GS._compute_boundary_for_items_kp(GS.board, pads, exact=False)
        # This is the real box, the one we report is the one with 0 degrees orientation
        bb = GS.kp_rotate_box(bb, -footprint.orientation.degrees)
        return (bb.size.x, bb.size.y)

    @staticmethod
    def kp_box_corners(box):
        """Return fresh copies of the four corners of a box."""
        x0, y0 = box.pos.x, box.pos.y
        x1, y1 = x0 + box.size.x, y0 + box.size.y
        return [
            GS.kp.geometry.Vector2.from_xy(x0, y0),
            GS.kp.geometry.Vector2.from_xy(x1, y0),
            GS.kp.geometry.Vector2.from_xy(x1, y1),
            GS.kp.geometry.Vector2.from_xy(x0, y1),
        ]

    @staticmethod
    def kp_rotate_box(box, degrees, center=None):
        """
        Return the axis-aligned box enclosing `box` rotated by `degrees`.
        Rotates around the box's own center unless `center` is given.
        The input box is not modified.
        """
        if center is None:
            center = box.center()

        angle = GS.kp.geometry.Angle.from_degrees(degrees)
        # Vector2.rotate() modifies the point in place and also returns it
        corners = [p.rotate(angle, center) for p in GS.kp_box_corners(box)]
        return GS.kp.geometry.Box2.from_points(corners)

    @staticmethod
    def get_title_block_pn():
        return GS.board.GetTitleBlock()

    @staticmethod
    def get_title_block_kp():
        return GS.board.get_title_block_info()

    @staticmethod
    def tb_get_title_pn(tb):
        return tb.GetTitle()

    @staticmethod
    def tb_get_title_kp(tb):
        return tb.title

    @staticmethod
    def tb_set_title_pn(tb, text):
        tb.SetTitle(text)

    @staticmethod
    def tb_set_title_kp(tb, text):
        tb.title = text
        # TODO: Isn't this needed GS.board.update_items([tb])?

    @staticmethod
    def unit_name_to_scale_factor(units):
        if units == 'millimeters' or units == 'mm':
            return 1.0/GS.IU_PER_MM
        if units == 'mils':
            return 1.0/GS.IU_PER_MILS
        # Inches
        return 0.001/GS.IU_PER_MILS

#     @staticmethod
#     def unit_name_to_abrev(units):
#         if units == 'millimeters':
#             return 'mm'
#         if units == 'mils':
#             return 'mils'
#         # Inches
#         return 'in'

    @staticmethod
    def to_mm_k5(val):
        return float(val)/GS.IU_PER_MM

    @staticmethod
    def from_mm_k5(val):
        return int(val*GS.IU_PER_MM)

    @staticmethod
    def to_mils_k5(val):
        return val/GS.IU_PER_MILS

#     @staticmethod
#     def to_global_units(val):
#         scale = GS.unit_name_to_scale_factor(GS.global_units)
#         return str(val*scale)+' '+GS.unit_name_to_abrev(GS.global_units)

    @staticmethod
    def make_bkp(fname, suffix: str = '-bak'):
        bkp = fname+suffix
        if os.path.isfile(fname):
            os.replace(fname, bkp)

    @staticmethod
    def restore_bkp(fname, suffix: str = '-bak'):
        bkp = fname+suffix
        if not os.path.isfile(bkp):
            return
        if GS.keep_temporals and os.path.isfile(fname):
            # Keep the modified file, it's about to be replaced by the backup
            base, ext = os.path.splitext(fname)
            n = 1
            while True:
                keep = f'{base}-modified-{n}{ext}'
                if not os.path.exists(keep):
                    break
                n += 1
            copy2(fname, keep)
            logger.debug(f'Keeping a copy of the modified file as `{keep}`')
        os.replace(bkp, fname)

    @staticmethod
    def zones():
        return GS.pn.ZONES() if GS.ki6 else GS.pn.ZONE_CONTAINERS()

    @staticmethod
    def layers_contains(layers, id):
        if GS.ki6:
            return layers.Contains(id)
        return id in layers.Seq()

    @staticmethod
    def zone_get_first_layer(e):
        return e.GetFirstLayer() if GS.ki7 else e.GetLayer()

    @staticmethod
    def footprint_update_local_coords_ki7(fp):
        fp.SetLocalCoord()  # Update the local coordinates

    @staticmethod
    def dummy1(fp):
        """ KiCad 8 doesn't need footprint_update_local_coords """

    @staticmethod
    def expand_text_variables(text: str, extra_vars=None):
        vars = GS.load_pro_variables()
        new_text = ''
        last = 0
        text_l = len(text)
        for match in GS.vars_regex.finditer(text):
            vname = match.group(1)
            value = vars.get(vname, None)
            if value is None and extra_vars is not None:
                value = extra_vars.get(vname, None)
            if value is None and GS.global_use_os_env_for_expand:
                value = os.environ.get(vname, None)
            if value is None:
                value = '${'+vname+'}'
                if vname not in KICAD_DYNAMIC_VARS:
                    logger.warning(W_UNKVAR+"Unknown text variable `{}`".format(vname))
            if match.start():
                new_text += text[last:match.start()]
            new_text += value
            last = match.end()
        if last < text_l:
            new_text += text[last:text_l]
        if new_text != text:
            if GS.debug_level > 3:
                logger.debug('Replacing KiCad text variables: {} -> {}'.format(text, new_text))
        return new_text

    @staticmethod
    def is_layer_enabled_k5(id):
        return GS.board.IsLayerEnabled(id)

    @staticmethod
    def is_layer_enabled_kp(id) -> bool:
        return id in GS.enabled_layers

    @staticmethod
    def load_pcb_title_block():
        if GS.pcb_title is not None:
            return
        GS.pcb_title = ''
        GS.pcb_date = ''
        GS.pcb_rev = ''
        GS.pcb_comp = ''

        if GS.pn:
            title_block = GS.board.GetTitleBlock()
            date = title_block.GetDate()
            title = title_block.GetTitle()
            revision = title_block.GetRevision()
            company = title_block.GetCompany()
            comments = {num: title_block.GetComment(num) for num in range(9)}
        else:
            title_block = GS.board.get_title_block_info()
            date = title_block.date
            title = title_block.title
            revision = title_block.revision
            company = title_block.company
            comments = title_block.comments

        GS.pcb_date = GS.format_date(GS.expand_text_variables(date), GS.pcb_file, 'PCB')
        GS.pcb_title = GS.expand_text_variables(title)
        if not GS.pcb_title:
            GS.pcb_title = GS.pcb_basename
        GS.pcb_rev = GS.expand_text_variables(revision)
        GS.pcb_comp = GS.expand_text_variables(company)
        for num in range(9):
            GS.pcb_com[num] = GS.expand_text_variables(comments.get(num, ''))
        logger.debug("PCB title: `{}`".format(GS.pcb_title))
        logger.debug("PCB date: `{}`".format(GS.pcb_date))
        logger.debug("PCB revision: `{}`".format(GS.pcb_rev))
        logger.debug("PCB company: `{}`".format(GS.pcb_comp))
        for num in range(9):
            logger.debug("PCB comment {}: `{}`".format(num+1, GS.pcb_com[num]))

    @staticmethod
    def check_pcb():
        if not GS.pcb_file:
            GS.exit_with_error('No PCB file found (*.kicad_pcb), use -b to specify one.', EXIT_BAD_ARGS)

    @staticmethod
    def check_sch():
        if not GS.sch_file:
            GS.exit_with_error('No SCH file found (*.sch), use -e to specify one.', EXIT_BAD_ARGS)

    @staticmethod
    def check_pro():
        if not GS.pro_file:
            GS.exit_with_error('No project file found (*.kicad_pro/*.pro).', EXIT_BAD_ARGS)

    @staticmethod
    def copy_project(new_pcb_name: str, dry=False):
        pro_name = GS.pro_file
        if pro_name is None or not os.path.isfile(pro_name):
            return None, None, None
        pro_copy = os.path.splitext(new_pcb_name)[0]+GS.pro_ext
        if not dry:
            logger.debug(f'Copying project `{pro_name}` to `{pro_copy}`')
            copy2(pro_name, pro_copy)
        # Also copy the PRL
        prl_name = pro_name[:-3]+'prl'
        prl_copy = None
        if os.path.isfile(prl_name):
            prl_copy = pro_copy[:-3]+'prl'
            if not dry:
                logger.debug(f'Copying project local settings `{prl_name}` to `{prl_copy}`')
                copy2(prl_name, prl_copy)
        # ... and the DRU
        dru_name = pro_name[:-3]+'dru'
        dru_copy = None
        if os.path.isfile(dru_name):
            dru_copy = pro_copy[:-3]+'dru'
            if not dry:
                logger.debug(f'Copying project custom design rules `{dru_name}` to `{dru_copy}`')
                copy2(dru_name, dru_copy)
        return pro_copy, prl_copy, dru_copy

    @staticmethod
    def copy_project_names(pcb_name: str, ref_dir):
        pro_copy, prl_copy, dru_copy = GS.copy_project(pcb_name, dry=True)
        files = []
        if pro_copy:
            files.append(os.path.join(ref_dir, os.path.basename(pro_copy)))
        if prl_copy:
            files.append(os.path.join(ref_dir, os.path.basename(prl_copy)))
        if dru_copy:
            files.append(os.path.join(ref_dir, os.path.basename(dru_copy)))
        return files

    @staticmethod
    def copy_project_sch(sch_dir):
        """ Copy the project file to the temporal dir """
        ext = GS.pro_ext
        source = GS.pro_file
        prj_file = os.path.join(sch_dir, GS.sch_basename+ext)
        if source is not None and os.path.isfile(source):
            logger.debug('Copying project `{}` to `{}`'.format(source, prj_file))
            copy2(source, prj_file)
            GS.fix_page_layout(prj_file)  # Alias for KiConf.fix_page_layout
        else:
            logger.debug('Creating dummy project file `{}`'.format(prj_file))
            # Create a dummy project file to avoid warnings
            f = open(prj_file, 'wt')
            f.close()

    @staticmethod
    def get_pcb_and_pro_names(name: str):
        n = os.path.splitext(name)[0]
        if GS.ki5:
            return [name, n+'.pro']
        # All possible names, not just the ones that exist, they could be created in the process
        # When removing we check they actually exist
        return [name, n+'.kicad_pro', n+'.kicad_pro-bak', n+'.kicad_prl', n+'.kicad_prl-bak', n+'.kicad_dru',
                n+'.kicad_dru-bak']

    @staticmethod
    def remove_pcb_and_pro(name: str):
        """ Used to remove temporal PCB and project files """
        for fn in GS.get_pcb_and_pro_names(name):
            if os.path.isfile(fn):
                os.remove(fn)

    @staticmethod
    def load_board():
        """ Will be repplaced by kiplot.py """
        raise AssertionError()

    @staticmethod
    def exec_with_retry():
        """ Will be repplaced by kiplot.py """
        raise AssertionError()

    @staticmethod
    def load_board_low_level(file):
        with hide_stderr():
            board = GS.pn.LoadBoard(file)
        return board

    @staticmethod
    def load_sch():
        """ Will be repplaced by kiplot.py """
        raise AssertionError()

    @staticmethod
    def get_useful_layers(useful, layers, include_copper=False):
        """ Filters layers selecting the ones from useful """
        from .layer import Layer
        if include_copper:
            # This is a list of layers that we could add
            useful = {la._id for la in Layer.solve(useful)}
            # Now filter the list of layers using the ones we are interested on
            return [la for la in layers if (include_copper and la.is_copper()) or la._id in useful]
        # Similar but keeping the sorting of useful
        use = {la._id for la in layers}
        return [la for la in Layer.solve(useful) if la._id in use]

    @staticmethod
    def ensure_tool(context, name: str):
        """ Looks for a mandatory dependency """
        return GS.check_tool_dep(context, name, fatal=True)

    @staticmethod
    def check_tool(context, name: str):
        """ Looks for a dependency """
        return GS.check_tool_dep(context, name, fatal=False)

    @staticmethod
    def reload_project(pro_name: str):
        if pro_name is None:
            return
        sm = GS.pn.GetSettingsManager()
        sm.UnloadProject(GS.board.GetProject(), False)
        assert sm.LoadProject(pro_name)
        # If we use the old project KiCad SIGSEGV
        GS.board = None

    @staticmethod
    def get_resource_path(name: str):
        # Try relative to the script
        dir_name = os.path.join(os.path.dirname(__file__), 'resources', name)
        if os.path.isdir(dir_name):
            return dir_name
        # Try using the system level path
        dir_name = os.path.join(os.path.sep, 'usr', 'share', 'kibot', name)
        if os.path.isdir(dir_name):
            return dir_name
        GS.exit_with_error('Missing resource directory `{}`'.format(name), WRONG_INSTALL)

    @staticmethod
    def create_eda_rect_k9(tlx, tly, brx, bry):
        # TODO: Might be fixed in the release
        return GS.pn.BOX2I(GS.pn.VECTOR2I(tlx, tly), GS.pn.VECTOR2L(brx-tlx, bry-tly))

    @staticmethod
    def create_eda_rect_k7(tlx, tly, brx, bry):
        return GS.pn.BOX2I(GS.pn.VECTOR2I(tlx, tly), GS.pn.VECTOR2I(brx-tlx, bry-tly))

    @staticmethod
    def create_eda_rect_k5(tlx, tly, brx, bry):
        return GS.pn.EDA_RECT(GS.pn.wxPoint(tlx, tly), GS.pn.wxSize(brx-tlx, bry-tly))

    @staticmethod
    def create_eda_rect_kp(tlx, tly, brx, bry):
        return GS.kp.geometry.Box2.from_xywh(tlx, tly, brx-tlx, bry-tly)

    @staticmethod
    def inflate_box_pn(box, amount):
        box.Inflate(amount)

    @staticmethod
    def inflate_box_kp(box, amount):
        box.inflate(amount)

    @staticmethod
    def get_rect_for(bound):
        if GS.ki7:
            pos = bound.GetPosition()
            return GS.pn.wxRect(GS.pn.wxPoint(pos.x, pos.y), GS.pn.wxSize(bound.GetWidth(), bound.GetHeight()))
        return bound.getWxRect()

    @staticmethod
    def get_pad_orientation_in_radians(pad):
        return pad.GetOrientation().AsRadians() if GS.ki7 else pad.GetOrientationRadians()

    @staticmethod
    def get_footprint_orientation_in_radians(footprint):
        return footprint.GetOrientation().AsRadians() if GS.ki7 else footprint.GetOrientationRadians()

    @staticmethod
    def fp_get_orientation_in_degrees_k5(footprint):
        return footprint.GetOrientationDegrees()

    @staticmethod
    def fp_get_orientation_in_degrees_k7(footprint):
        return footprint.GetOrientation().AsDegrees()

    @staticmethod
    def fp_get_orientation_in_degrees_kp(footprint):
        return footprint.orientation.degrees

    @staticmethod
    def get_pad_orientation_in_degrees_k5(pad):
        return pad.GetOrientationDegrees()

    @staticmethod
    def get_pad_orientation_in_degrees_k7(pad):
        return pad.GetOrientation().AsDegrees()

    @staticmethod
    def get_pad_orientation_in_degrees_kp(pad):
        return pad.padstack.angle.degrees

    @staticmethod
    def iu_to_svg(values, svg_precision):
        """ Converts 1 or more values from KiCad internal IUs to the units used for SVGs.
            For tuples we assume the result is SVG coordinates, for 1 value a scale """
        if GS.ki5:
            if isinstance(values, tuple):
                return tuple(int(round(x*KICAD5_SVG_SCALE)) for x in values)
            return values*KICAD5_SVG_SCALE
        if GS.ki7:
            if isinstance(values, tuple):
                return tuple(map(GS.to_mm, values))
            return GS.to_mm(values)
        # KiCad 6
        mult = 10.0 ** (svg_precision - 6)
        if isinstance(values, tuple):
            return tuple(int(round(x*mult)) for x in values)
        return values*mult

    @staticmethod
    def svg_round(val):
        """ KiCad 5/6 uses integers for SVG units, KiCad 7 uses mm and hence floating point """
        if GS.ki7:
            return val
        return int(round(val))

    # @staticmethod
    # def create_wxpoint(x, y):
    #     return GS.pn.wxPoint(x, y)

    @staticmethod
    def is_valid_pcb_shape(g):
        return g.GetShape() != GS.pn.S_SEGMENT or g.GetLength() > 0

    @staticmethod
    def v2p(v):
        if GS.ki7:
            return GS.pn.wxPoint(v.x, v.y)
        return v

    @staticmethod
    def get_start_point_pn(g):
        shape = g.GetShape()
        if shape == GS.pn.S_CIRCLE:
            # Circle start is circle center
            return GS.v2p(g.GetStart())+GS.pn.wxPoint(g.GetRadius(), 0)
        return GS.v2p(g.GetStart())

    @staticmethod
    def get_start_point_kp(g):
        if isinstance(g, GS.kp.board_types.BoardRectangle):
            return g.top_left
        if isinstance(g, GS.kp.board_types.BoardCircle):
            return g.radius_point
        if isinstance(g, GS.kp.board_types.BoardPolygon):
            return g.polygons[0].outline.nodes[0].point
        if hasattr(g, 'start'):
            return g.start
        raise AssertionError(f"Unknown shape {g}\n{dir(g)}")

    @staticmethod
    def get_end_point_pn(g):
        shape = g.GetShape()
        if GS.ki6:
            if shape == GS.pn.S_CIRCLE:
                # This is closed start == end
                return GS.v2p(g.GetStart())+GS.pn.wxPoint(g.GetRadius(), 0)
            if shape == GS.pn.S_RECT:
                # Also closed start == end
                return GS.v2p(g.GetStart())
            return GS.v2p(g.GetEnd())
        if shape == GS.pn.S_ARC:
            return GS.v2p(g.GetArcEnd())
        if shape == GS.pn.S_CIRCLE:
            return GS.v2p(g.GetArcStart())
        return GS.v2p(g.GetEnd())

    @staticmethod
    def get_end_point_kp(g):
        if isinstance(g, GS.kp.board_types.BoardRectangle):
            return g.top_left
        if isinstance(g, GS.kp.board_types.BoardCircle):
            return g.radius_point
        if isinstance(g, GS.kp.board_types.BoardPolygon):
            return g.polygons[0].outline.nodes[0].point
        if hasattr(g, 'end'):
            return g.end
        raise AssertionError(f"Unknown shape {g}\n{dir(g)}")

    @staticmethod
    def get_shape_pn(shape):
        return shape.ShowShape()

    @staticmethod
    def get_shape_kp(g):
        if isinstance(g, GS.kp.board_types.BoardRectangle):
            return "Rectangle"
        if isinstance(g, GS.kp.board_types.BoardCircle):
            return "Circle"
        if isinstance(g, GS.kp.board_types.BoardPolygon):
            return "Polygon"
        cls = type(g).__name__
        if cls.startswith('Board'):
            return cls[5:]
        raise AssertionError(f"Unknown shape {g}\n{dir(g)}")

    @staticmethod
    def board_hit_test_kp(item, point):
        return GS.board.hit_test(item, point)

    @staticmethod
    def board_hit_test_pn(item, point):
        return item.HitTest(point)

    @staticmethod
    def get_shape_bbox_pn(s, exact=True):
        """ Bounding box without the width of the trace """
        if not exact:
            return s.GetBoundingBox()
        width = s.GetWidth()
        s.SetWidth(0)
        bbox = s.GetBoundingBox()
        s.SetWidth(width)
        return bbox

    @staticmethod
    def get_shape_bbox_kp(s, exact=True):
        return GS._compute_boundary_for_items_kp(GS.board, [s], exact=exact)

    @staticmethod
    def create_module_element(m):
        if GS.ki8:
            return GS.pn.PCB_SHAPE(m)
        if GS.ki6:
            return GS.pn.FP_SHAPE(m)
        return GS.pn.EDGE_MODULE(m)

    @staticmethod
    def create_track(parent):
        if GS.ki6:
            return GS.pn.PCB_TRACK(parent)
        return GS.pn.TRACK(parent)

    @staticmethod
    def create_puntual_track(parent, position, layer):
        track = GS.create_track(parent)
        track.SetStart(position)
        track.SetEnd(position)
        track.SetLayer(layer)
        track.SetWidth(0)
        parent.Add(track)
        return track

    @staticmethod
    def fill_zones(board, zones=None):
        if zones is None:
            zones = board.Zones()
        GS.pn.ZONE_FILLER(board).Fill(zones)
        board.BuildConnectivity()

    @staticmethod
    def get_kiauto_video_name(cmd):
        """ Compute the name for the video captured by KiAuto """
        command = os.path.basename(cmd[0])[:-3]
        subcommand = next(filter(lambda x: x[0] != '-' and (not x[0].isdigit() or x[1] == 'd'), cmd[1:]))
        if command == 'pcbnew':
            return command+'_'+subcommand+'_screencast.ogv'
        if command == 'eeschema':
            return subcommand+'_'+command+'_screencast.ogv'
        return command+'_screencast.ogv'

    @staticmethod
    def add_extra_options(cmd, variant=None):
        is_gitlab_ci = 'GITLAB_CI' in os.environ
        video_remove = (not GS.debug_enabled) and is_gitlab_ci
        if GS.debug_enabled:
            cmd.insert(1, '-'+'v'*GS.debug_level)
        if GS.debug_enabled or is_gitlab_ci:
            # Forcing record on GitLab CI/CD (black magic)
            cmd.insert(1, '-r')
        if GS.global_kiauto_time_out_scale:
            cmd.insert(1, str(GS.global_kiauto_time_out_scale))
            cmd.insert(1, '--time_out_scale')
        if GS.global_kiauto_wait_start:
            cmd.insert(1, str(GS.global_kiauto_wait_start))
            cmd.insert(1, '--wait_start')
        if variant:
            cmd.insert(1, variant)
            cmd.insert(1, '--variant')
        return cmd, video_remove

    @staticmethod
    def SetExcludeEdgeLayer(po, exclude_edge_layer):
        if not GS.ki7:
            po.SetExcludeEdgeLayer(exclude_edge_layer)

    @staticmethod
    def SetSvgPrecision(po, svg_precision):
        if GS.ki7:
            po.SetSvgPrecision(svg_precision)
        elif GS.ki6:
            po.SetSvgPrecision(svg_precision, False)
        # No ki5 equivalent

    @staticmethod
    def trace_dump():
        if GS.debug_enabled:
            logger.error('Trace stack:')
            (type, value, traceback) = exc_info()
            if traceback is None:
                print(''.join(format_list(extract_stack()[:-2])))
            else:
                print_tb(traceback)

    @staticmethod
    def exit_with_error(msg, level, run_error=None, hints=None) -> NoReturn:
        GS.trace_dump()
        if isinstance(msg, (tuple, list)):
            for m in msg:
                logger.error(m)
        elif msg:
            logger.error(msg)
        if run_error:
            if not msg:
                logger.error('Running {} returned {}'.format(run_error.cmd, run_error.returncode))
            if run_error.output:
                out = run_error.output.decode()
                logger.debug('- Output from command: '+out)
                if hints:
                    for h in hints:
                        if h[0] in out:
                            logger.error(h[1])
        if level >= 0:
            exit(level)
        GS.errors_ignored = True

    @staticmethod
    def create_fp_lib(lib_name: str):
        """ Create a new footprints lib. You must provide a path.
            Doesn't fail if the lib is there.
            .pretty extension is forced. """
        if not lib_name.endswith('.pretty'):
            lib_name += '.pretty'
        # FootprintLibCreate(PATH) doesn't check if the lib is there and aborts (no Python exception) if the directory exists
        # So you must check it first and hence the abstraction is lost.
        # This is why we just use os.makedirs
        os.makedirs(lib_name, exist_ok=True)
        return lib_name

    @staticmethod
    @contextmanager
    def create_file(name: str, bin=False):
        os.makedirs(os.path.dirname(name), exist_ok=True)
        with open(name, 'wb' if bin else 'w') as f:
            yield f

    @staticmethod
    def write_to_file(content, name: str):
        with GS.create_file(name, bin=isinstance(content, bytes)) as f:
            f.write(content)

    @staticmethod
    def get_fields_k6(footprint):
        """ Returns a dict with the field/value for the fields in a FOOTPRINT (aka MODULE)
            Note: KiCad 6/7 only returns `properties` """
        return footprint.GetProperties()

    @staticmethod
    def get_fields_k8(footprint):
        """ Returns a dict with the field/value for the fields in a FOOTPRINT (aka MODULE)
            Note: KiCad 8+ returns real fields (Value, Footprint, etc.) """
        # KiCad 8 defines a special object (PCB_FIELD) and its iterator
        return {f.GetName(): f.GetText() for f in footprint.GetFields()}

    @staticmethod
    def get_fields_kp(footprint):
        """ Returns a dict with the field/value for the fields in a FOOTPRINT (aka MODULE) """
        fields = {}
        # Internal fields
        fields[footprint.reference_field.name] = footprint.reference_field.text.value
        fields[footprint.value_field.name] = footprint.value_field.text.value
        fields[footprint.datasheet_field.name] = footprint.datasheet_field.text.value
        fields[footprint.description_field.name] = footprint.description_field.text.value
        # Add the Footprint, to match the schematic
        fields['Footprint'] = footprint.definition.id.library+':'+footprint.definition.id.name
        # User defined fields
        for item in footprint.definition.items:
            if isinstance(item, GS.kp.board_types.Field):
                fields[item.name] = item.text.value
        return fields

    @staticmethod
    def fp_set_fields_k6(footprint, flds):
        """ Sets the fields in a FOOTPRINT (aka MODULE) from a dict """
        footprint.SetProperties(flds)

    @staticmethod
    def fp_set_fields_k8(footprint, flds):
        """ Sets the fields in a FOOTPRINT (aka MODULE) from a dict. """
        new_fields = [fld for fld in flds.keys() if not footprint.HasField(fld)]
        footprint.SetFields(flds)
        # New fields are added as visible, so we must hide them (OMG!)
        for fld in new_fields:
            footprint.GetFieldByName(fld).SetVisible(False)

    @staticmethod
    def fp_set_fields_k10(footprint, flds):
        """ Sets the fields in a FOOTPRINT (aka MODULE) from a dict """
        new_fields = [fld for fld in flds.keys() if not footprint.HasField(fld)]
        footprint.SetFields(flds)
        # New fields are added as visible, so we must hide them (OMG!)
        for fld in new_fields:
            footprint.GetField(fld).SetVisible(False)

    @staticmethod
    def _set_internal_field_kp(field, flds, clear_missing) -> bool:
        name = field.name
        if name not in flds:
            # Undefined (not specified)
            if clear_missing:
                # Erase it
                new_value = ''
            else:
                # Skip it, this is how KiCad works
                return False
        else:
            # Defined (specified)
            new_value = flds[name]
        if new_value == field.text.value:
            return False
        logger.debugl(3, f"- Changing field {name} = `{field.text.value}` to `{new_value}`")
        field.text.value = new_value
        return True

    @staticmethod
    def fp_set_fields_kp(footprint, flds, clear_missing=True):
        """ Sets the fields in a FootprintInstance from a dict.
            Note that KiCad 7-10 never removes them, just modifies or adds new ones.
            The `clear_missing` is more aggressive if a field is not specified we clear it.
            Note that we never remove the Field because it contains information like position, layer, etc.
            We just clear it to make it invisible, but is easy to revert """
        if flds is None:
            return
        logger.debugl(3, f"Setting fields for {footprint.reference_field.text.value}")
        changed = False
        # Reference, Value, Datasheet and Description
        changed |= GS._set_internal_field_kp(footprint.reference_field, flds, clear_missing)
        changed |= GS._set_internal_field_kp(footprint.value_field, flds, clear_missing)
        changed |= GS._set_internal_field_kp(footprint.datasheet_field, flds, clear_missing)
        changed |= GS._set_internal_field_kp(footprint.description_field, flds, clear_missing)

        # Handle the footprint, not sure if really necessary
        new_fp = flds.get('Footprint')
        if new_fp is not None:
            cur_fp = GS.fp_get_lib_and_name(footprint)
            if cur_fp != new_fp:
                sep = new_fp.split(':')
                if len(sep) == 2:
                    footprint.definition.id.library = sep[0]
                    footprint.definition.id.name = sep[1]
                    changed = True

        found = {footprint.reference_field.name, footprint.value_field.name, footprint.datasheet_field.name,
                 footprint.description_field.name, 'Footprint'}
        # User defined fields
        # Modified fields
        for i in footprint.definition.items:
            if not isinstance(i, GS.kp.board_types.Field):
                # Not a Field
                continue
            if i.name in found:
                # Internal Field
                continue
            if i.name not in flds:
                if clear_missing:
                    new_value = ''
                else:
                    # We don't remove same as KiCad 7-10
                    continue
            else:
                new_value = flds[i.name]
            found.add(i.name)
            if i.text.value == new_value:
                continue
            logger.debugl(3, f"- Changing field {i.name} = `{i.text.value}` to `{new_value}`")
            i.text.value = new_value
            changed = True
        # Added fields
        for name, value in flds.items():
            if name in found:
                continue
            field = GS.kp.board_types.Field()
            field.name = name
            field.visible = False
            field.text.value = value
            footprint.definition.add_item(field)
            logger.debugl(3, f"- Adding field {name} = `{value}`")
            changed = True
        if changed:
            GS.board.update_items(footprint)

    @staticmethod
    def fp_clear_fields_k8(footprint):
        """ Clears the content of all fields in a FOOTPRINT (aka MODULE)
            We don't remove them because the API fails when using Delete/Remove and
            because we want to keep some attributes """
        for f in footprint.GetFields():
            footprint.SetField(f.GetName(), '')

    @staticmethod
    def fp_clear_fields_k6(footprint):
        """ Clears the content of all fields in a FOOTPRINT (aka MODULE)
            We don't remove them because the API fails when using Delete/Remove and
            because we want to keep some attributes """
        footprint.SetProperties({})

    @staticmethod
    def get_shown_text(obj, allow_extra_text=True, a_depth=0):
        if GS.ki8:  # 8
            return obj.GetShownText(allow_extra_text, a_depth)
        if GS.ki7:  # 7
            return obj.GetShownText()
        if GS.ki6:  # 6
            return obj.GetShownText(a_depth, allow_extra_text)
        return obj.GetShownText()  # 5

    @staticmethod
    def compute_group_boundary(g):
        x1 = y1 = x2 = y2 = None
        for item in g.GetItems():
            bb = GS.get_shape_bbox(item) if hasattr(item, 'GetWidth') else item.GetBoundingBox()
            start = bb.GetOrigin()
            end = bb.GetEnd()
            if x1 is None:
                x1 = x2 = start.x
                y1 = y2 = start.y
            for p in [start, end]:
                x2 = max(x2, p.x)
                y2 = max(y2, p.y)
                x1 = min(x1, p.x)
                y1 = min(y1, p.y)
        return x1, y1, x2, y2

    @staticmethod
    def _merge_boundary_boxes(current, added):
        if current is None:
            return added
        current.Merge(added)
        return current

    @staticmethod
    def boundary_box_to_corners(bb):
        if bb is None:
            return (0, 0, 0, 0)
        start = bb.GetOrigin()
        end = bb.GetEnd()
        return (start.x, start.y, end.x, end.y)

    @staticmethod
    def _compute_boundary_k6(board, layers, classes, exact=True):
        """ KiCad 6 to 10 flexible boundary box computation.
            The `exact` argument applies only to `shapes` and makes them 0 width.
            This is needed to compute the exact board size, otherwise we get the line width computed.
            `layers` is a set of layers and `classes` a set of KiCad class objects. """
        res = None
        for d in board.GetDrawings():
            if d.GetClass() in classes and (layers is None or d.GetLayer() in layers):
                res = GS._merge_boundary_boxes(res, GS.get_shape_bbox(d, exact))
        # Now inside footprints
        for m in board.GetFootprints():
            for gi in m.GraphicalItems():
                if gi.GetClass() in classes and (layers is None or gi.GetLayer() in layers):
                    res = GS._merge_boundary_boxes(res, GS.get_shape_bbox(gi, exact))
        return GS.boundary_box_to_corners(res)

    @staticmethod
    def compute_boundary_layers_k6(board, layers, include_text=True):
        classes = {'PCB_SHAPE', 'MGRAPHIC'}
        if include_text:
            classes.add('PTEXT')     # KiCad 6
            classes.add('PCB_TEXT')  # KiCad 7+
        return GS._compute_boundary_k6(board, layers, classes, exact=False)

    @staticmethod
    def compute_pcb_boundary_k6(board, exact=True):
        return GS._compute_boundary_k6(board, {GS.Edge_Cuts}, {'PCB_SHAPE', 'MGRAPHIC'}, exact=exact)

    @staticmethod
    def item_in_layers(item, layers) -> bool:
        if layers is None:  # Means any layer
            return True
        if hasattr(item, 'layer'):
            return item.layer in layers
        if hasattr(item, 'padstack'):  # Pad
            return not set(item.padstack.layers).isdisjoint(layers)
        if hasattr(item, 'layers'):  # Zone
            return not set(item.layers).isdisjoint(layers)
        raise AssertionError(f"Unknown PCB item: {item} {type(item)}")

    @staticmethod
    def _compute_boundary_for_items_kp(board, items, exact=True):
        boxes = board.get_item_bounding_box(items)
        if exact:
            # Reduce all boxes by the stroke width
            for b, d in zip(boxes, items):
                b.inflate(-d.attributes.stroke.width)
        bb = GS.kp.geometry.Box2.from_pos_size(boxes[0].pos, boxes[0].size)
        if len(boxes) > 1:
            for b in boxes[1:]:
                bb.merge(b)
        return bb

    @staticmethod
    def _compute_boundary_kp(board, layers, items, classes, exact=True):
        if items is None:
            items = [GS.KOT_PCB_SHAPE, GS.KOT_PCB_FOOTPRINT, GS.KOT_PCB_PAD, GS.KOT_PCB_TRACE,
                     GS.KOT_PCB_VIA, GS.KOT_PCB_TEXT, GS.KOT_PCB_TEXTBOX, GS.KOT_PCB_TABLE,
                     GS.KOT_PCB_TABLECELL, GS.KOT_PCB_ARC, GS.KOT_PCB_DIMENSION, GS.KOT_PCB_ZONE,
                     GS.KOT_PCB_BARCODE, GS.KOT_PCB_REFERENCE_IMAGE]
        if classes is not None:
            classes = tuple(classes)
        if layers is None:
            shapes = board.get_items(items)
        else:
            shapes = [d for d in board.get_items(items) if GS.item_in_layers(d, layers)]
        # Also inside footprints
        if GS.kp.proto.common.types.KOT_PCB_FOOTPRINT not in items:
            for m in GS.get_modules():
                for gi in m.definition.items:
                    if (classes is None or isinstance(gi, classes)) and GS.item_in_layers(gi, layers):
                        shapes.append(gi)
        if not len(shapes):
            return 0, 0, 0, 0
        bb = GS._compute_boundary_for_items_kp(board, shapes, exact)
        return bb.pos.x, bb.pos.y, bb.pos.x+bb.size.x, bb.pos.y+bb.size.y

    @staticmethod
    def compute_boundary_layers_kp(board, layers, include_text=True):
        if include_text:
            items = classes = None
            # items += [GS.KOT_PCB_TEXT, GS.KOT_PCB_TEXTBOX, GS.KOT_PCB_TABLE, GS.KOT_PCB_TABLECELL, GS.KOT_PCB_DIMENSION]
            # classes += [GS.kp.board_types.BoardText, GS.kp.board_types.BoardTextBox]
        else:
            items = [GS.KOT_PCB_SHAPE, GS.KOT_PCB_PAD, GS.KOT_PCB_TRACE, GS.KOT_PCB_VIA, GS.KOT_PCB_ARC, GS.KOT_PCB_ZONE]
            classes = [GS.kp.board_types.BoardShape]
        return GS._compute_boundary_kp(board, layers, items, classes, exact=False)

    @staticmethod
    def compute_pcb_boundary_kp(board, exact=True):
        """ Just the PCB edge """
        return GS._compute_boundary_kp(board, {GS.Edge_Cuts},
                                       [GS.kp.proto.common.types.KiCadObjectType.KOT_PCB_SHAPE],
                                       [GS.kp.board_types.BoardShape], exact=exact)

    @staticmethod
    def compute_pcb_full_boundary_kp(board):
        """ All, PCB and extra items """
        return GS.compute_boundary_layers_kp(board, None, include_text=True)

    @staticmethod
    def bbox_merge_pn(bbox, other_bbox):
        bbox.Merge(other_bbox)

    @staticmethod
    def bbox_merge_kp(bbox, other_bbox):
        bbox.merge(other_bbox)

    @staticmethod
    def bbox_get_position_pn(bbox):
        return bbox.GetPosition()

    @staticmethod
    def bbox_get_position_kp(bbox):
        return bbox.pos

    @staticmethod
    def bbox_get_center_pn(bbox):
        return bbox.GetCenter()

    @staticmethod
    def bbox_get_center_kp(bbox):
        return GS.kp.geometry.Vector2.from_xy(round(bbox.pos.x+bbox.size.x/2), round(bbox.pos.y+bbox.size.y/2))

    @staticmethod
    def bbox_get_end_pn(bbox):
        return bbox.GetEnd()

    @staticmethod
    def bbox_get_end_kp(bbox):
        return bbox.pos+bbox.size

    @staticmethod
    def bbox_contains_kp(bbox, elem):
        if isinstance(elem, GS.kp.geometry.Box2):
            # For another box we check both ends are inside
            return GS.bbox_contains_kp(bbox, elem.pos) and GS.bbox_contains_kp(bbox, elem.pos+elem.size)
        # For a single point
        rel_pos = elem-bbox.pos
        size = bbox.size

        if size.x < 0:
            size.x = -size.x
            rel_pos.x += size.x

        if size.y < 0:
            size.y = -size.y
            rel_pos.y += size.y

        return (rel_pos.x >= 0) and (rel_pos.y >= 0) and (rel_pos.y <= size.y) and (rel_pos.x <= size.x)

    @staticmethod
    def bbox_contains_pn(bbox, elem):
        return bbox.Contains(elem)

    @staticmethod
    def get_pcb_center_mm_kp(board=None, full=False):
        if board is None:
            board = GS.board
        if board is None:
            return 0, 0
        x1, y1, x2, y2 = GS.compute_pcb_full_boundary_kp(board) if full else GS.compute_pcb_boundary_kp(board)
        return GS.to_mm((x1+x2)/2), GS.to_mm((y1+y2)/2)

    @staticmethod
    def get_pcb_center_mm_pn(board=None, full=False):
        if board is None:
            board = GS.board
        if board is None:
            return 0, 0
        bb = GS.board.ComputeBoundingBox(not full)
        center = bb.GetCenter()
        return GS.to_mm(center.x), GS.to_mm(center.y)

    @staticmethod
    def tmp_file(content=None, prefix: Optional[str] = None, suffix: Optional[str] = None, dir=None, what=None, a_logger=None,
                 binary=False, indent=False):
        mode = 'wb' if binary else 'wt'
        prefix = 'kibot_'+(prefix if prefix is not None else '')
        with tempfile.NamedTemporaryFile(mode=mode, delete=False, suffix=suffix, prefix=prefix, dir=dir) as f:
            if what is not None:
                if a_logger is None:
                    a_logger = logger
                a_logger.debug(('- ' if indent else '')+f'Writing {what} to {f.name}')
            if content:
                f.write(content)
        return f.name

    @staticmethod
    def mkdtemp(mod):
        return tempfile.mkdtemp(prefix='tmp-kibot-'+mod+'-')

    @staticmethod
    def set_global_options_tree(tree):
        glb = GS.class_for_global_opts()
        glb.set_tree(tree)
        GS.globals_tree = tree
        return glb

    @staticmethod
    def save_pcb(pcb_file=None, board=None):
        if pcb_file is None:
            pcb_file = GS.pcb_file
        if board is None:
            board = GS.board
        GS.make_bkp(pcb_file)
        # KiCad likes to write the project every time we save the PCB
        # But KiCad doesn't read the exclusions, so they get lost
        # As a workaround we restore the project, there is no need to change it
        prj = GS.read_pro()
        logger.debugl(2, f"Saving PCB file to `{pcb_file}`")
        if GS.pn:
            board.Save(pcb_file)
        else:
            board.save_as(pcb_file, overwrite=True, include_project=False)
        GS.write_pro(prj)

    # Naive stop mechanism, abstracted in case we need something more complex
    @staticmethod
    def reset_stop_flag():
        GS.stop_flag = False

    @staticmethod
    def set_stop_flag():
        GS.stop_flag = True

    @staticmethod
    def get_stop_flag():
        return GS.stop_flag

    @staticmethod
    def move_board_items_pn(vector):
        any((x.Move(vector) for x in GS.get_modules()))
        any((x.Move(vector) for x in GS.board.GetDrawings()))
        any((x.Move(vector) for x in GS.board.GetTracks()))
        any((x.Move(vector) for x in GS.board.Zones()))

    @staticmethod
    def move_board_items_kp(vector):
        all = GS.get_modules()
        all += GS.board.get_shapes()
        all += GS.board.get_tracks()
        all += GS.board.get_vias()
        all += GS.board.get_zones()
        all += GS.board.get_text()
        all += GS.board.get_dimensions()
        all += GS.board.get_barcodes()
        all += GS.board.get_reference_images()
        all += GS.board.get_tables()
        for item in all:
            item.move(vector)
        GS.board.update_items(all)

    @staticmethod
    def sanitize_file_name(name: str):
        # sanitize the name to avoid characters illegal in file systems
        if GS.on_windows:
            # Here \ *is* valid
            if len(name) >= 2 and name[0].isalpha() and name[1] == ':':
                # This name starts with a drive letter, : is valid in the first 2
                name = name[:2]+re.sub(INVALID_CHARS, '_', name[2:])
            else:
                name = re.sub(INVALID_CHARS, '_', name)
        else:
            name = name.replace('\\', '/')
            name = re.sub(INVALID_CHARS, '_', name)
        return name

    @staticmethod
    def module_position(m) -> str:
        pos = GS.fp_get_position(m)
        return f'({GS.to_mm(pos.x)}, {GS.to_mm(pos.y)}) mm'

    @staticmethod
    def layer_is_inner_k5(id):
        return id > GS.F_Cu and id < GS.B_Cu

    @staticmethod
    def layer_is_inner_k9(id):
        return GS.pn.IsInnerCopperLayer(id)

    @staticmethod
    def layer_is_inner_kp(id):
        return GS.kp.util.board_layer.is_copper_layer(id) and id != GS.F_Cu and id != GS.B_Cu

    @staticmethod
    def layer_is_copper_pn(id):
        return GS.pn.IsCopperLayer(id)

    @staticmethod
    def layer_is_copper_kp(id):
        return GS.kp.util.board_layer.is_copper_layer(id)

    @staticmethod
    def inner_layer_index_k5(id):
        return id

    @staticmethod
    def inner_layer_index_k9(id):
        return int(id/2-1)

    @staticmethod
    def inner_layer_index_kp(id):
        return id-GS.F_Cu

    @staticmethod
    def copper_layer_to_ordinal_k5(n):
        """ Converts a KiCad layer number to its position.
            F.Cu will be 0 and B.Cu the last """
        return GS.board.GetCopperLayerCount()-1 if n == GS.B_Cu else n

    @staticmethod
    def copper_layer_to_ordinal_k9(n):
        """ Converts a KiCad layer number to its position.
            F.Cu will be 0 and B.Cu the last """
        ordinal = GS.pn.CopperLayerToOrdinal(n)
        # Adjust to the current PCB
        if ordinal == GS.pn.CopperLayerToOrdinal(GS.pn.B_Cu):
            ordinal = GS.board.GetCopperLayerCount()-1
        return ordinal

    @staticmethod
    def copper_layer_to_ordinal_kp(n):
        """ Converts a KiCad layer number to its position.
            F.Cu will be 0 and B.Cu the last """
        return GS.board.get_copper_layer_count()-1 if n == GS.B_Cu else n-GS.F_Cu

    @staticmethod
    def ordinal_to_copper_layer_k9(n):
        """ From an ordinal layer position where F.Cu is 0 and B.Cu is the last
            returns the KiCad layer number """
        if n >= GS.board.GetCopperLayerCount()-1:
            return GS.B_Cu
        if n <= 0:
            return GS.F_Cu
        return (n+1)*2

    @staticmethod
    def ordinal_to_copper_layer_k5(n):
        """ From an ordinal layer position where F.Cu is 0 and B.Cu is the last
            returns the KiCad layer number """
        if n >= GS.board.GetCopperLayerCount()-1:
            return GS.B_Cu
        if n <= 0:
            return GS.F_Cu
        return n

    @staticmethod
    def ordinal_to_copper_layer_kp(n):
        """ From an ordinal layer position where F.Cu is 0 and B.Cu is the last
            returns the KiCad layer number """
        if n >= GS.board.get_copper_layer_count()-1:
            return GS.B_Cu
        if n <= 0:
            return GS.F_Cu
        return GS.kp.util.board_layer.layer_from_canonical_name(f'In{n}.Cu')

    @staticmethod
    def get_via_width_k5(via):
        return via.GetWidth()

    @staticmethod
    def get_via_width_k9(via):
        # On KiCad 9 we can have a different width for each layer
        # To potentially support more than 32 layers (and they aren't currently supported) the code became a nightmare
        start = GS.copper_layer_to_ordinal(via.TopLayer())
        end = GS.copper_layer_to_ordinal(via.BottomLayer())
        res = [via.GetWidth(GS.ordinal_to_copper_layer(layer)) for layer in range(start, end+1)]
        return res

    @staticmethod
    def get_via_width_kp(via):
        res = [max(ps.size.x, ps.size.y) for ps in via.padstack.copper_layers]
        return res

    @staticmethod
    def set_via_width(via, w):
        if not GS.ki9:
            return via.SetWidth(w)
        # On KiCad 9 we can have a different width for each layer
        # To potentially support more than 32 layers (and they aren't currently supported) the code became a nightmare
        start = GS.copper_layer_to_ordinal(via.TopLayer())
        end = GS.copper_layer_to_ordinal(via.BottomLayer())
        if not isinstance(w, list):
            w = [w]*(end-start+1)
        for layer, width in zip(range(start, end+1), w):
            via.SetWidth(GS.ordinal_to_copper_layer(layer), width)

    @staticmethod
    def get_embed_dir(fname):
        ki_ver = f'{GS.kicad_version_major}.{GS.kicad_version_minor}'
        if GS.on_windows:
            return os.path.expanduser(os.path.join('~', 'AppData', 'Local', 'KiCad', ki_ver, 'embed', fname))
        return os.path.expanduser(os.path.join('~', '.cache', 'kicad', ki_ver, 'embed', fname))

    @staticmethod
    def EDA_TEXT_GetTextBox(obj, a_line=-1):
        if GS.kicad_version_n >= KICAD_VERSION_9_0_5:
            # Wonderful! before the other, no default, etc.
            return obj.GetTextBox(None, a_line)
        return obj.GetTextBox(a_line)

    @staticmethod
    def kicad_variant_name(variant):
        return variant.name if variant and variant.type == 'kicad' and GS.ki10 else None

    @staticmethod
    def fp_get_reference_k5(footprint):
        return footprint.GetReference()

    @staticmethod
    def fp_get_reference_kp(footprint):
        return footprint.reference_field.text.value

    @staticmethod
    def fp_get_attributes_pn(footprint):
        attrs = footprint.GetAttributes()
        return (bool(attrs & MOD_SMD),
                bool(attrs & MOD_THROUGH_HOLE),
                (attrs & MOD_VIRTUAL) == MOD_VIRTUAL,
                bool(attrs & MOD_BOARD_ONLY),
                bool(attrs & MOD_EXCLUDE_FROM_POS_FILES),
                bool(attrs & MOD_EXCLUDE_FROM_BOM))

    @staticmethod
    def fp_set_exclude_from_bom_pn(footprint, value):
        attrs = footprint.GetAttributes()
        old_in_bom = bool(attrs & MOD_EXCLUDE_FROM_BOM)
        if value:
            footprint.SetAttributes(attrs | MOD_EXCLUDE_FROM_BOM)
        else:
            footprint.SetAttributes(attrs & (~MOD_EXCLUDE_FROM_BOM))
        return old_in_bom

    @staticmethod
    def fp_set_dnp_k8(footprint, value):
        old_dnp = footprint.IsDNP()
        footprint.SetDNP(value)
        return old_dnp

    @staticmethod
    def fp_set_dnp_k5(footprint, value) -> bool:
        return False

    @staticmethod
    def fp_get_attributes_kp(footprint):
        attrs = footprint.attributes
        return (attrs.mounting_style == GS.FMS_SMD,
                attrs.mounting_style == GS.FMS_THROUGH_HOLE,
                attrs.mounting_style == GS.FMS_UNSPECIFIED,
                attrs.not_in_schematic,
                attrs.exclude_from_position_files,
                attrs.exclude_from_bill_of_materials)

    @staticmethod
    def fp_set_exclude_from_bom_kp(footprint, value):
        old_in_bom = footprint.attributes.exclude_from_bill_of_materials
        if value != old_in_bom:
            footprint.attributes.exclude_from_bill_of_materials = value
            GS.board.update_items(footprint)
        return old_in_bom

    @staticmethod
    def fp_set_dnp_kp(footprint, value):
        old_dnp = footprint.attributes.do_not_populate
        if value != old_dnp:
            footprint.attributes.do_not_populate = value
            GS.board.update_items(footprint)
        return old_dnp

    @staticmethod
    def fp_get_allow_missing_courtyard_pn(footprint):
        return footprint.GetAttributes() & MOD_ALLOW_MISSING_COURTYARD

    @staticmethod
    def fp_get_allow_missing_courtyard_kp(footprint):
        return footprint.attributes.exempt_from_courtyard_requirement

    @staticmethod
    def fp_get_mounting_style_str_pn(footprint):
        return footprint.GetTypeName()

    @staticmethod
    def fp_get_mounting_style_str_kp(footprint):
        return GS.FMS_TO_STR.get(footprint.attributes, 'UKNOWN')

    @staticmethod
    def fp_get_sheet_path_str_pn(footprint):
        return footprint.GetPath().AsString()

    @staticmethod
    def fp_get_sheet_path_str_kp(footprint):
        return '/'+'/'.join((p.value for p in footprint.sheet_path.path))

    @staticmethod
    def fp_get_id_str_pn(footprint):
        return footprint.m_Uuid.AsString()

    @staticmethod
    def fp_get_id_str_kp(footprint):
        return footprint.id.value

    @staticmethod
    def fp_get_value_pn(footprint):
        return footprint.GetValue()

    @staticmethod
    def fp_get_value_kp(footprint):
        return footprint.value_field.text.value

    @staticmethod
    def fp_is_bottom_pn(footprint):
        return footprint.IsFlipped()

    @staticmethod
    def fp_is_bottom_kp(footprint):
        return footprint.layer == GS.B_Cu

    @staticmethod
    def fp_get_pads_pn(footprint):
        return footprint.Pads()

    @staticmethod
    def fp_get_pads_kp(footprint):
        return footprint.definition.pads

    @staticmethod
    def fp_get_lib_and_name_kp(footprint, separated=False):
        if separated:
            return footprint.definition.id.library, footprint.definition.id.name
        return footprint.definition.id.library+':'+footprint.definition.id.name

    @staticmethod
    def fp_get_lib_and_name_pn(footprint, separated=False):
        id = footprint.GetFPID()
        if separated:
            return str(id.GetLibNickname()), str(id.GetLibItemName())
        return id.GetUniStringLibId()

    @staticmethod
    def pad_get_net_name_pn(pad):
        return pad.GetNetname()

    @staticmethod
    def pad_get_net_name_kp(pad):
        return pad.net.name

    @staticmethod
    def pad_get_net_class_pn(pad):
        return pad.GetNetClassName()

    @staticmethod
    def pad_get_net_class_kp(pad):
        classes = GS.board.get_netclass_for_nets(pad.net)
        res = classes.get(pad.net.name)
        return 'Default' if res is None else res.name

    @staticmethod
    def pad_get_position_pn(pad):
        return pad.GetCenter()

    @staticmethod
    def pad_get_position_kp(pad):
        return pad.position

    @staticmethod
    def pad_get_fab_property_pn(pad):
        return pad.GetProperty()

    @staticmethod
    def pad_get_fab_property_kp(pad):
        return pad.fab_property

    @staticmethod
    def pad_has_hole_pn(pad):
        return pad.HasHole()

    @staticmethod
    def pad_has_hole_kp(pad):
        return pad.padstack.drill.diameter.x != 0

    @staticmethod
    def pad_get_number_pn(pad):
        return pad.GetNumber()

    @staticmethod
    def pad_get_number_kp(pad):
        return pad.number

    @staticmethod
    def pad_get_drill_size_pn(pad):
        return pad.GetDrillSize()

    @staticmethod
    def pad_get_drill_size_kp(pad):
        return pad.padstack.drill.diameter

    @staticmethod
    def pad_get_attribute_pn(pad):
        return pad.GetAttribute()

    @staticmethod
    def pad_get_attribute_kp(pad):
        return pad.pad_type

    @staticmethod
    def pad_get_size_pn(pad, layer):
        return pad.GetSize()

    @staticmethod
    def pad_get_size_kp(pad, layer):
        for ps in pad.padstack.copper_layers:
            if ps.layer == layer:
                return ps.size
        return None

    @staticmethod
    def pad_is_on_layer_pn(board, pad, layer):
        return pad.IsOnLayer(layer)

    @staticmethod
    def pad_is_on_layer_kp(board, pad, layer):
        return board.check_padstack_presence_on_layers(pad, layer)[pad][layer]

    @staticmethod
    def pad_get_shape_pn(pad, layer):
        return pad.GetShape()

    @staticmethod
    def pad_get_shape_kp(pad, layer):
        for ps in pad.padstack.copper_layers:
            if ps.layer == layer:
                return ps.shape
        return None

    @staticmethod
    def pad_get_trapezoid_delta_pn(pad, layer):
        return pad.GetDelta()

    @staticmethod
    def pad_get_trapezoid_delta_kp(pad, layer):
        for ps in pad.padstack.copper_layers:
            if ps.layer == layer:
                return ps.trapezoid_delta
        return None

    @staticmethod
    def pad_get_corner_rounding_ratio_pn(pad, layer):
        return pad.GetRoundRectCornerRadius()

    @staticmethod
    def pad_get_corner_rounding_ratio_kp(pad, layer):
        for ps in pad.padstack.copper_layers:
            if ps.layer == layer:
                return ps.corner_rounding_ratio
        return None

    @staticmethod
    def pad_get_chamfer_ratio_pn(pad, layer):
        return pad.GetChamferRectRatio()

    @staticmethod
    def pad_get_chamfer_ratio_kp(pad, layer):
        for ps in pad.padstack.copper_layers:
            if ps.layer == layer:
                return ps.chamfer_ratio
        return None

    @staticmethod
    def pad_get_chamfer_positions_pn(pad, layer):
        corners = pad.GetChamferPositions()
        res = ChamferedRectCorners()
        res.top_left = corners & 1
        res.top_right = corners & 2
        res.bottom_left = corners & 4
        res.bottom_right = corners & 8
        return res

    @staticmethod
    def pad_get_chamfer_positions_kp(pad, layer):
        for ps in pad.padstack.copper_layers:
            if ps.layer == layer:
                return ps.chamfered_corners
        return None

    @staticmethod
    def get_nets_by_name_pn(board):
        return board.GetNetsByName()

    @staticmethod
    def get_nets_by_name_kp(board):
        return {n.name: n.code for n in board.get_nets()}

    @staticmethod
    def get_predefined_track_widths_pn(board):
        return board.GetTrackWidthList()

    @staticmethod
    def get_predefined_track_widths_kp(board):
        return [t.width for t in board.get_design_rules().rules.predefined_sizes.tracks]

    @staticmethod
    def get_predefined_via_sizes_pn(board):
        return board.GetViasDimensionsList()

    @staticmethod
    def get_predefined_via_sizes_kp(board):
        return [ViaDimension(v.diameter, v.drill) for v in board.get_design_rules().rules.predefined_sizes.vias]

    @staticmethod
    def pcb_set_variant_pn(variant):
        if variant is None:
            return None
        old_variant = GS.board.GetCurrentVariant()
        GS.board.SetCurrentVariant(variant)
        logger.debug(f"Switching the PCB to {variant} (was {old_variant})")
        return old_variant

    @staticmethod
    def pcb_set_variant_kp(variant):
        if variant is None:
            return None
        logger.error("KiPy needs to implement PCB variants "
                     "https://gitlab.com/kicad/code/kicad-python/-/work_items/117")
        return None

    @staticmethod
    def empty_list_of_layers_pn():
        return GS.pn.LSET()

    @staticmethod
    def empty_list_of_layers_kp() -> list:
        return []

    @staticmethod
    def add_layer_to_list_pn(ll, layer) -> None:
        ll.addLayer(layer)

    @staticmethod
    def add_layer_to_list_kp(ll, layer) -> None:
        ll.append(layer)

    @staticmethod
    def kp_start_for_pcb() -> None:
        try:
            GS.kp_pcb = GS.kp.KiCad(client_name=f"KiBot ({os.getpid()})", headless=True, file_path=GS.pcb_file)
        except Exception as e:
            GS.exit_with_error(f"Error starting KiCad API server: {e}", KIPY_ERROR)

    @staticmethod
    def via_get_drill_pn(via):
        return via.GetDrill()

    @staticmethod
    def via_get_drill_kp(via):
        return via.drill_diameter

    @staticmethod
    def via_get_type_pn(via):
        return via.GetViaType()

    @staticmethod
    def via_get_type_kp(via):
        return via.type

    @staticmethod
    def track_get_width_pn(t):
        return t.GetWidth()

    @staticmethod
    def track_get_width_kp(t):
        return t.width

    @staticmethod
    def set_version_pointers():
        """ Used to setup function pointers according to the API and its version """
        GS.kikit_units_to_kicad = {'mm': GS.IU_PER_MM, 'cm': 10*GS.IU_PER_MM, 'dm': 100*GS.IU_PER_MM,
                                   'm': 1000*GS.IU_PER_MM, 'mil': GS.IU_PER_MILS, 'inch': 1000*GS.IU_PER_MILS,
                                   'in': 1000*GS.IU_PER_MILS}
        if GS.pn is not None:
            if GS.ki10:
                # fp_set_fields_kp and fp_set_fields_pn are different and only used for pn/kp code
                GS.fp_set_fields_pn = GS.fp_set_fields_k10
            elif GS.ki8:
                GS.fp_set_fields_pn = GS.fp_set_fields_k8
            else:
                GS.fp_set_fields_pn = GS.fp_set_fields_k6
            if GS.ki7:
                GS.fp_get_orientation_in_degrees = GS.fp_get_orientation_in_degrees_k7
                GS.get_pad_orientation_in_degrees = GS.get_pad_orientation_in_degrees_k7
                GS.create_eda_rect = GS.create_eda_rect_k7
            else:
                GS.fp_get_orientation_in_degrees = GS.fp_get_orientation_in_degrees_k5
                GS.get_pad_orientation_in_degrees = GS.get_pad_orientation_in_degrees_k5
                GS.create_eda_rect = GS.create_eda_rect_k5
            if GS.ki8:
                GS.get_fields = GS.get_fields_k8
                GS.fp_clear_fields_pn = GS.fp_clear_fields_k8
                GS.fp_set_dnp = GS.fp_set_dnp_k8
            else:
                GS.get_fields = GS.get_fields_k6
                GS.fp_clear_fields_pn = GS.fp_clear_fields_k6
                GS.fp_set_dnp = GS.fp_set_dnp_k5
            if GS.ki9:
                GS.layer_is_inner = GS.layer_is_inner_k9
                GS.ordinal_to_copper_layer = GS.ordinal_to_copper_layer_k9
                GS.copper_layer_to_ordinal = GS.copper_layer_to_ordinal_k9
                GS.inner_layer_index = GS.inner_layer_index_k9
                GS.create_eda_rect = GS.create_eda_rect_k9
                GS.get_via_width = GS.get_via_width_k9
            else:
                GS.layer_is_inner = GS.layer_is_inner_k5
                GS.ordinal_to_copper_layer = GS.ordinal_to_copper_layer_k5
                GS.copper_layer_to_ordinal = GS.copper_layer_to_ordinal_k5
                GS.inner_layer_index = GS.inner_layer_index_k5
                GS.get_via_width = GS.get_via_width_k5
            GS.is_layer_enabled = GS.is_layer_enabled_k5
            GS.layer_is_copper = GS.layer_is_copper_pn
            GS.get_modules = GS.get_modules_k6
            GS.get_modules_board = GS.get_modules_board_k6
            GS.get_tracks = GS.get_tracks_pn
            GS.get_vias = GS.get_vias_pn
            GS.compute_pcb_boundary = GS.compute_pcb_boundary_k6
            GS.compute_boundary_layers = GS.compute_boundary_layers_k6
            GS.to_mm = GS.to_mm_k5
            GS.from_mm = GS.from_mm_k5
            GS.to_mils = GS.to_mils_k5
            GS.get_aux_origin = GS.get_aux_origin_pn
            GS.get_absolute_origin = GS.get_absolute_origin_pn
            GS.get_pcb_center_mm = GS.get_pcb_center_mm_pn
            GS.fp_get_reference = GS.fp_get_reference_k5
            GS.fp_get_attributes = GS.fp_get_attributes_pn
            GS.fp_get_sheet_path_str = GS.fp_get_sheet_path_str_pn
            GS.fp_get_id_str = GS.fp_get_id_str_pn
            GS.fp_get_value = GS.fp_get_value_pn
            GS.fp_is_bottom = GS.fp_is_bottom_pn
            GS.fp_get_position = GS.fp_get_position_pn
            GS.fp_get_size = GS.fp_get_size_pn
            GS.fp_get_layer = GS.fp_get_layer_pn
            GS.fp_get_pads = GS.fp_get_pads_pn
            GS.fp_get_lib_and_name = GS.fp_get_lib_and_name_pn
            GS.fp_get_allow_missing_courtyard = GS.fp_get_allow_missing_courtyard_pn
            GS.fp_get_mounting_style_str = GS.fp_get_mounting_style_str_pn
            GS.fp_get_texts = GS.fp_get_texts_pn
            GS.fp_get_models = GS.fp_get_models_pn
            GS.fp_set_models = GS.fp_set_models_pn
            GS.fp_remove_all_models = GS.fp_remove_all_models_pn
            GS.fp_set_exclude_from_bom = GS.fp_set_exclude_from_bom_pn
            GS.m3d_get_filename = GS.m3d_get_filename_pn
            GS.m3d_set_filename = GS.m3d_set_filename_pn
            GS.pad_get_net_name = GS.pad_get_net_name_pn
            GS.pad_get_net_class = GS.pad_get_net_class_pn
            GS.pad_get_position = GS.pad_get_position_pn
            GS.pad_get_fab_property = GS.pad_get_fab_property_pn
            GS.pad_has_hole = GS.pad_has_hole_pn
            GS.pad_get_number = GS.pad_get_number_pn
            GS.pad_get_drill_size = GS.pad_get_drill_size_pn
            GS.pad_get_attribute = GS.pad_get_attribute_pn
            GS.pad_get_size = GS.pad_get_size_pn
            GS.pad_is_on_layer = GS.pad_is_on_layer_pn
            GS.pad_get_shape = GS.pad_get_shape_pn
            GS.pad_get_trapezoid_delta = GS.pad_get_trapezoid_delta_pn
            GS.pad_get_corner_rounding_ratio = GS.pad_get_corner_rounding_ratio_pn
            GS.pad_get_chamfer_ratio = GS.pad_get_chamfer_ratio_pn
            GS.pad_get_chamfer_positions = GS.pad_get_chamfer_positions_pn
            GS.pcb_set_variant = GS.pcb_set_variant_pn
            GS.inflate_box = GS.inflate_box_pn
            GS.get_start_point = GS.get_start_point_pn
            GS.get_end_point = GS.get_end_point_pn
            GS.get_shape = GS.get_shape_pn
            GS.board_hit_test = GS.board_hit_test_pn
            GS.get_shape_bbox = GS.get_shape_bbox_pn
            GS.bbox_merge = GS.bbox_merge_pn
            GS.bbox_get_position = GS.bbox_get_position_pn
            GS.bbox_get_end = GS.bbox_get_end_pn
            GS.bbox_contains = GS.bbox_contains_pn
            GS.bbox_get_center = GS.bbox_get_center_pn
            GS.move_board_items = GS.move_board_items_pn
            GS.angle = GS.angle_pn
            GS.empty_list_of_layers = GS.empty_list_of_layers_pn
            GS.add_layer_to_list = GS.add_layer_to_list_pn
            GS.track_get_width = GS.track_get_width_pn
            GS.via_get_drill = GS.via_get_drill_pn
            GS.via_get_type = GS.via_get_type_pn
            GS.get_nets_by_name = GS.get_nets_by_name_pn
            GS.get_predefined_track_widths = GS.get_predefined_track_widths_pn
            GS.get_predefined_via_sizes = GS.get_predefined_via_sizes_pn
            GS.update_items = GS.update_items_pn
            GS.get_title_block = GS.get_title_block_pn
            GS.tb_get_title = GS.tb_get_title_pn
            GS.tb_set_title = GS.tb_set_title_pn
        elif GS.kp is not None:
            GS.fp_get_orientation_in_degrees = GS.fp_get_orientation_in_degrees_kp
            GS.get_pad_orientation_in_degrees = GS.get_pad_orientation_in_degrees_kp
            GS.layer_is_inner = GS.layer_is_inner_kp
            GS.layer_is_copper = GS.layer_is_copper_kp
            GS.ordinal_to_copper_layer = GS.ordinal_to_copper_layer_kp
            GS.copper_layer_to_ordinal = GS.copper_layer_to_ordinal_kp
            GS.is_layer_enabled = GS.is_layer_enabled_kp
            GS.inner_layer_index = GS.inner_layer_index_kp
            GS.get_modules = GS.get_modules_kp
            GS.get_modules_board = GS.get_modules_board_kp
            GS.get_tracks = GS.get_tracks_kp
            GS.get_vias = GS.get_vias_kp
            GS.get_via_width = GS.get_via_width_kp
            GS.compute_pcb_boundary = GS.compute_pcb_boundary_kp
            GS.compute_boundary_layers = GS.compute_boundary_layers_kp
            GS.to_mm = GS.kp.util.units.to_mm
            GS.from_mm = GS.kp.util.units.from_mm
            GS.to_mils = GS.kp.util.units.to_mils
            GS.create_eda_rect = GS.create_eda_rect_kp
            GS.inflate_box = GS.inflate_box_kp
            GS.get_fields = GS.get_fields_kp
            GS.get_aux_origin = GS.get_aux_origin_kp
            GS.get_absolute_origin = GS.get_absolute_origin_kp
            GS.get_pcb_center_mm = GS.get_pcb_center_mm_kp
            GS.fp_get_reference = GS.fp_get_reference_kp
            GS.fp_get_attributes = GS.fp_get_attributes_kp
            GS.fp_get_sheet_path_str = GS.fp_get_sheet_path_str_kp
            GS.fp_get_id_str = GS.fp_get_id_str_kp
            GS.fp_get_value = GS.fp_get_value_kp
            GS.fp_is_bottom = GS.fp_is_bottom_kp
            GS.fp_get_position = GS.fp_get_position_kp
            GS.fp_get_size = GS.fp_get_size_kp
            GS.fp_get_pads = GS.fp_get_pads_kp
            GS.fp_get_layer = GS.fp_get_layer_kp
            GS.fp_get_lib_and_name = GS.fp_get_lib_and_name_kp
            GS.fp_get_allow_missing_courtyard = GS.fp_get_allow_missing_courtyard_kp
            GS.fp_get_mounting_style_str = GS.fp_get_mounting_style_str_kp
            GS.fp_get_texts = GS.fp_get_texts_kp
            GS.fp_get_models = GS.fp_get_models_kp
            GS.fp_set_models = GS.fp_set_models_kp
            GS.fp_remove_all_models = GS.fp_remove_all_models_kp
            GS.fp_set_dnp = GS.fp_set_dnp_kp
            GS.fp_set_exclude_from_bom = GS.fp_set_exclude_from_bom_kp
            GS.m3d_get_filename = GS.m3d_get_filename_kp
            GS.m3d_set_filename = GS.m3d_set_filename_kp
            GS.pad_get_net_name = GS.pad_get_net_name_kp
            GS.pad_get_net_class = GS.pad_get_net_class_kp
            GS.pad_get_position = GS.pad_get_position_kp
            GS.pad_get_fab_property = GS.pad_get_fab_property_kp
            GS.pad_has_hole = GS.pad_has_hole_kp
            GS.pad_get_number = GS.pad_get_number_kp
            GS.pad_get_drill_size = GS.pad_get_drill_size_kp
            GS.pad_get_attribute = GS.pad_get_attribute_kp
            GS.pad_get_size = GS.pad_get_size_kp
            GS.pad_is_on_layer = GS.pad_is_on_layer_kp
            GS.pad_get_shape = GS.pad_get_shape_kp
            GS.pad_get_trapezoid_delta = GS.pad_get_trapezoid_delta_kp
            GS.pad_get_corner_rounding_ratio = GS.pad_get_corner_rounding_ratio_kp
            GS.pad_get_chamfer_ratio = GS.pad_get_chamfer_ratio_kp
            GS.pad_get_chamfer_positions = GS.pad_get_chamfer_positions_kp
            GS.pcb_set_variant = GS.pcb_set_variant_kp
            GS.get_start_point = GS.get_start_point_kp
            GS.get_end_point = GS.get_end_point_kp
            GS.get_shape = GS.get_shape_kp
            GS.board_hit_test = GS.board_hit_test_kp
            GS.get_shape_bbox = GS.get_shape_bbox_kp
            GS.bbox_merge = GS.bbox_merge_kp
            GS.bbox_get_position = GS.bbox_get_position_kp
            GS.bbox_get_end = GS.bbox_get_end_kp
            GS.bbox_contains = GS.bbox_contains_kp
            GS.bbox_get_center = GS.bbox_get_center_kp
            GS.move_board_items = GS.move_board_items_kp
            GS.angle = GS.angle_kp
            GS.empty_list_of_layers = GS.empty_list_of_layers_kp
            GS.add_layer_to_list = GS.add_layer_to_list_kp
            GS.track_get_width = GS.track_get_width_kp
            GS.via_get_drill = GS.via_get_drill_kp
            GS.via_get_type = GS.via_get_type_kp
            GS.get_nets_by_name = GS.get_nets_by_name_kp
            GS.get_predefined_track_widths = GS.get_predefined_track_widths_kp
            GS.get_predefined_via_sizes = GS.get_predefined_via_sizes_kp
            GS.update_items = GS.update_items_kp
            GS.get_title_block = GS.get_title_block_kp
            GS.tb_get_title = GS.tb_get_title_kp
            GS.tb_set_title = GS.tb_set_title_kp
