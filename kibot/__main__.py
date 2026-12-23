# -*- coding: utf-8 -*-
# Copyright (c) 2020-2026 Salvador E. Tropea
# Copyright (c) 2020-2026 Instituto Nacional de Tecnología Industrial
# Copyright (c) 2018 John Beard
# License: AGPL-3.0
# Project: KiBot (formerly KiPlot)
# Adapted from: https://github.com/johnbeard/kiplot
"""KiBot: KiCad automation tool for documents generation

Usage:
  kibot [-b BOARD] [-e SCHEMA] [-c CONFIG] [-d OUT_DIR] [-s PRE]
         [-q | -v...] [-L LOGFILE] [-C | -i | -n] [-m MKFILE] [-A] [-g DEF] ...
         [-E DEF] ... [--defs-from-env] [--defs-from-project] [-w LIST] [-D | -W]
         [--fail-on-warnings] [-F] [--warn-ci-cd] [--warn-all] [--banner N]
         [--gui | --internal-check] [--keep-temporals] [-I INJECT]
         [--variant VAR] ... [TARGET...]
  kibot [-v...] [-b BOARD] [-e SCHEMA] [-c PLOT_CONFIG] [--banner N]
         [-E DEF] ... [--defs-from-env] [--config-outs]
         [--only-pre|--only-groups] [--only-names] [--output-name-first] --list
  kibot [-v...] [-c PLOT_CONFIG] [--banner N] [-E DEF] ... [--only-names]
        [--sub-pcbs] [-e SCHEMA] --list-variants
  kibot [-v...] [-b BOARD] [-d OUT_DIR] [-p | -P] [--banner N] --example
  kibot [-v...] [-d OUT_DIR] [--banner N] --schema
  kibot [-v...] [--start PATH] [-d OUT_DIR] [--dry] [--banner N]
         [-t, --type TYPE]... --quick-start
  kibot [-v...] [--rst] [-d OUT_DIR] --help-filters
  kibot [-v...] [--markdown|--json|--rst] --help-dependencies
  kibot [-v...] [--rst] --help-global-options
  kibot [-v...] --help-list-offsets
  kibot [-v...] [--rst] --help-list-outputs
  kibot [-v...] --help-list-rotations
  kibot [-v...] --help-output=HELP_OUTPUT
  kibot [-v...] [--rst] [-d OUT_DIR] --help-outputs
  kibot [-v...] [--rst] [-d OUT_DIR] --help-preflights
  kibot [-v...] [--rst] [-d OUT_DIR] --help-variants
  kibot [-v...] --help-banners
  kibot [-v...] [--rst] --help-errors
  kibot -h | --help
  kibot --version

Arguments:
  TARGET    Outputs to generate, default is all

Options:
  -A, --no-auto-download           Disable dependencies auto-download
  -b BOARD, --board-file BOARD     The PCB .kicad-pcb board file
  --banner N                       Display banner number N (-1 == random)
  -c CONFIG, --plot-config CONFIG  The plotting config file to use
  -C, --cli-order                  Generate outputs using the indicated order
  --config-outs                    Configure all outputs before listing them
  -d OUT_DIR, --out-dir OUT_DIR    The output directory [default: .]
  -D, --dont-stop                  Try to continue if an output fails.
                                   Note that currently this is for outputs
  --defs-from-env                  Use the environment vars as preprocessor
                                   values
  --defs-from-project              Use the KiCad vars as preprocessor values.
                                   They are stored in the project file
  -e SCHEMA, --schematic SCHEMA    The schematic file (.sch/.kicad_sch)
  -E DEF, --define DEF             Define preprocessor value (VAR=VAL)
  -F, --fail-on-ignored            Return an error code if we skipped a fail.
                                   Used in conjunction with -D/--dont-stop
                                   and --fail-on-warnings options
  --fail-on-warnings               Return an error code if we informed warnings.
                                   If --fail-on-ignored is enabled we also
                                   return error for filtered warnings
  -g DEF, --global-redef DEF       Overwrite a global value (VAR=VAL)
  --gui                            Open a graphic dialog
  --internal-check                 Run some outputs internal checks
  -i, --invert-sel                 Generate the outputs not listed as targets
  -I, --gui-inject INJECT          Inject events to the GUI from INJECT file
  --keep-temporals                 Keep temporal files (most of them)
  -l, --list                       List available outputs, preflights and
                                   groups (in the config file).
                                   You don't need to specify an SCH/PCB unless
                                   using --config-outs
  --list-variants                  List the available variants and exit
  -L, --log LOGFILE                Log to LOGFILE using maximum debug level.
                                   Is independent of what is logged to stderr
  -m MKFILE, --makefile MKFILE     Generate a Makefile (no targets created)
  -n, --no-priority                Don't sort targets by priority
  -p, --copy-options               Copy plot options from the PCB file
  --only-names                     Print only the names. Note that for --list
                                   if no other --only-* option is provided it
                                   also acts as a virtual --only-outputs
  --only-groups                    Print only the groups.
  --only-pre                       Print only the preflights
  --output-name-first              Use the output name first when listing
  -P, --copy-and-expand            As -p but expand the list of layers
  -q, --quiet                      Remove information logs
  --schema                         Create a schema for the KiBot configs.
  -s PRE, --skip-pre PRE           Skip preflights, comma separated or `all`
  --sub-pcbs                       When listing variants also include sub-PCBs
  -v, --verbose                    Show debugging information
  -V, --version                    Show program's version number and exit
  --variant VAR                    Generate the VAR variant. Can be specified
                                   multiple times to generate more than one
                                   variant. Specifying ALL (uppercase) will
                                   generate all available variants.
                                   If you also want to generate the default
                                   case, no variant, include NONE in the
                                   list of variants
  -w, --no-warn LIST               Exclude the mentioned warnings (comma sep)
  -W, --stop-on-warnings           Stop on warnings
  --warn-all                       Enables some common use warnings
  --warn-ci-cd                     Don't disable warnings expected on CI/CD
                                   environments
  -x, --example                    Create a template configuration file

Quick start options:
  --quick-start                    Generates demo config files and their outputs
  --dry                            Just generate the config files
  --start PATH                     Starting point for the search [default: .]
  -t, --type TYPE                  Generate examples only for the indicated type/s

Help options:
  -h, --help                       Show this help message and exit
  --help-banners                   Show all available banners
  --help-dependencies              List dependencies in human readable format
  --help-errors                    List of error levels
  --help-filters                   List supported filters and details
  --help-global-options            List supported global variables
  --help-list-offsets              List footprint offsets (JLCPCB)
  --help-list-outputs              List supported outputs
  --help-list-rotations            List footprint rotations (JLCPCB)
  --help-output HELP_OUTPUT        Help for this particular output
  --help-outputs                   List supported outputs and details
  --help-preflights                List supported preflights and details
  --help-variants                  List supported variants and details

"""
# Avoid passing KiCad faults to the user
import wx
from typing import Sequence

if hasattr(wx, "DisableAsserts"):
    wx.DisableAsserts()

from datetime import datetime
from glob import glob
import locale
import os
import platform
import re
import subprocess
import sys
from sys import path as sys_path
import warnings
warnings.filterwarnings('ignore', message='.*SWIG-based Python.*', module='pcbnew')
from . import __version__, __copyright__, __license__
# Import log first to set the domain
from . import log
log.set_domain('kibot')
logger = log.init()
from .docopt import docopt
# GS will import pcbnew, so we must solve the nightly setup first
# Check if we have to run the nightly KiCad build
nightly = False
if os.environ.get('KIAUS_USE_NIGHTLY'):  # pragma: no cover (nightly)
    # Path to the Python module
    pcbnew_path = '/usr/lib/kicad-nightly/lib/python3/dist-packages'
    sys_path.insert(0, pcbnew_path)
    # This helps other tools like iBoM to pick-up the right pcbnew module
    if 'PYTHONPATH' in os.environ:
        os.environ['PYTHONPATH'] += os.pathsep+pcbnew_path
    else:
        os.environ['PYTHONPATH'] = pcbnew_path
    nightly = True
from .banner import get_banner, BANNERS
from .error import KiPlotConfigurationError
from .gs import GS
from . import dep_downloader
from .misc import (EXIT_BAD_ARGS, W_VARCFG, NO_PCBNEW_MODULE, hide_stderr, TRY_INSTALL_CHECK, W_ONWIN, FAILED_EXECUTE,
                   W_ONMAC, IGNORED_ERRORS, GOT_WARNINGS, W_NOCONFIG, W_NOLIBS, W_NOKIENV, W_KIAUTO, W_NODEFSYMLIB,
                   W_MISLIBTAB, MISSING_TOOL, MIN_KICAD_VERSION)
from .pre_base import BasePreFlight
from .config_reader import (create_schema, print_outputs_help, print_output_help, print_preflights_help, create_example,
                            print_global_options_help, print_dependencies, print_variants_help, print_errors,
                            print_list_rotations, print_list_offsets, print_filters_help)
from .kiplot import (generate_outputs, load_actions, config_output, generate_makefile, generate_examples, solve_schematic,
                     solve_board_file, solve_project_file, check_board_file, exec_with_retry, load_config)
from .registrable import RegOutput
GS.kibot_version = __version__
CI_CD_WARNINGS = ((W_NOCONFIG, ''),  # 8: Unable to find KiCad configuration file `{cfg}`
                  (W_NOKIENV, ''),   # 9: KiCad config without environment.vars section
                  (W_NOLIBS, '(3D models|user templates)'),  # 10: Missing user templates and 3D models
                  (W_NODEFSYMLIB, ''),                       # 11 Missing default symbol library table
                  (W_MISLIBTAB, ''),                         # 148: Missing default system footprint table ...
                  (W_KIAUTO, 'Missing KiCad main config file'),  # From KiAuto
                  (W_KIAUTO, 'Missing default system table'),    # From KiAuto
                  )


def list_pre_and_outs_names(logger, outputs, do_config, only_pre, only_groups):
    pf = BasePreFlight.get_in_use_names()
    if only_pre:
        for c in sorted(pf):
            logger.info(c)
        return
    if only_groups:
        for g in sorted(RegOutput.get_group_names()):
            logger.info(g)
        return
    if outputs:
        for o in sorted(outputs, key=lambda x: x.name.lower()):
            if do_config:
                config_output(o, dry=False)
            logger.info(o.name)


def list_pre_and_outs(logger, outputs, do_config, only_names: Sequence[str], only_pre, only_groups, output_name_first):
    if only_names:
        return list_pre_and_outs_names(logger, outputs, do_config, only_pre, only_groups)
    pf = BasePreFlight.get_in_use_objs()
    groups = RegOutput.get_groups()
    if pf and not only_groups:
        BasePreFlight.configure_all()
        logger.info('Available pre-flights:')
        for c in pf:
            logger.info('- '+str(c))
        logger.info("")
    if outputs and not only_pre and not only_groups:
        fmt = "name: comment/description [type]" if output_name_first else "'comment/description' (name) [type]"
        logger.info("Available outputs: format is: `{}`".format(fmt))
        for o in outputs:
            # Note: we can't do a `dry` config because some layer and field names can be validated only if we
            # load the schematic and the PCB.
            if do_config:
                config_output(o, dry=False)
            if output_name_first:
                logger.info('- {}: {} [{}]'.format(o.name, o.comment, o.type))
            else:
                logger.info('- '+str(o))
        logger.info("")
    if groups and not only_pre:
        logger.info("Available groups:")
        for g, items in groups.items():
            logger.info('- '+g+': '+', '.join(items))
        logger.info("")
    if pf:
        logger.info("You can use e.g. `kibot --skip-pre preflight_name1,preflight_name2` to")
        logger.info("skip specific preflights (or pass `all` to skip them all).")
        logger.info("")
    if outputs:
        logger.info("You can use e.g. `kibot output_name1 output_name2` to generate only")
        logger.info("specific outputs by name.")
        logger.info("")
    if groups:
        logger.info("You can use the name of a group instead of an output name.")
        logger.info("")


def list_variants(logger, only_names: Sequence[str], sub_pcbs):
    variants = RegOutput.get_variants()
    if not variants:
        if not only_names:
            logger.info('No variants defined')
        return
    if only_names:
        for name in sorted(variants.keys()):
            v = variants[name]
            if sub_pcbs and v.sub_pcbs:
                for s in v.sub_pcbs:
                    logger.info(f'{name}[{s.name}]')
            else:
                logger.info(name)
        return
    logger.info("Available variants: 'comment/description' (name) [type]")
    for name in sorted(variants.keys()):
        logger.info('- '+str(variants[name]))
        v = variants[name]
        if sub_pcbs and v.sub_pcbs:
            for s in v.sub_pcbs:
                logger.info(f'  - {s.name}')


def solve_config(a_plot_config, quiet: bool, gui):
    plot_config = a_plot_config
    if not plot_config:
        plot_configs = glob('*.kibot.yaml')+glob('*.kiplot.yaml')+glob('*.kibot.yaml.gz')+glob('*.kibot.yml')
        if len(plot_configs) == 1:
            plot_config = plot_configs[0]
            if not quiet:
                logger.info('Using config file: '+os.path.relpath(plot_config))
        elif len(plot_configs) > 1:
            plot_config = plot_configs[0]
            logger.warning(W_VARCFG + 'More than one config file found in current directory.\n'
                           '  Using '+plot_config+' if you want to use another use -c option.')
        else:
            if gui:
                return ''
            GS.exit_with_error('No config file found (*.kibot.yaml), use -c to specify one.', EXIT_BAD_ARGS)
    if not os.path.isfile(plot_config):
        GS.exit_with_error("Plot config file not found: "+plot_config, EXIT_BAD_ARGS)
    logger.debug('Using configuration file: `{}`'.format(plot_config))
    return plot_config


def set_locale():
    """ Try to set the locale for all the cataegories.
        If it fails try with LC_NUMERIC (the one we need for tests). """
    try:
        locale.setlocale(locale.LC_ALL, '')
        return
    except locale.Error:
        pass
    try:
        locale.setlocale(locale.LC_NUMERIC, '')
        return
    except locale.Error:
        pass


def import_kicad_api():
    GS.pn = None
    GS.kp = None
    # Try to import the SWIG interface (KiCad 5-10)
    try:
        import pcbnew
        GS.pn = pcbnew
    except ImportError:
        pass

    if GS.pn is None:
        # No SWIG interface, try kicad-python API (KiCad 11-)
        try:
            import kipy
            GS.kp = kipy
        except ImportError:
            pass
        if GS.kp is None:
            GS.exit_with_error(["Failed to import the Python API."
                                " Is KiCad installed?"
                                " Do you need to add it to PYTHONPATH?",
                                TRY_INSTALL_CHECK], NO_PCBNEW_MODULE)


def get_kicad_version_pn():
    try:
        GS.kicad_version = GS.pn.GetBuildVersion()
    except AttributeError:
        GS.exit_with_error(f"Unknown KiCad version, please install KiCad {MIN_KICAD_VERSION} or newer", NO_PCBNEW_MODULE)
    try:
        # Debian sid may 2021 mess:
        really_index = GS.kicad_version.index('really')
        GS.kicad_version = GS.kicad_version[really_index+6:]
    except ValueError:
        pass


def get_kicad_version_kp():
    kicad_cli = 'kicad-cli-nightly' if nightly else 'kicad-cli'
    try:
        res = subprocess.run([kicad_cli, 'version'], check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as e:
        GS.exit_with_error(f"Failed to execute `{kicad_cli}`, wrong KiCad installation ({e})", MISSING_TOOL)
    GS.kicad_version = res.stdout.decode('ascii').rstrip()


def get_kicad_version():
    if GS.pn is not None:
        get_kicad_version_pn()
    else:
        get_kicad_version_kp()

    m = re.search(r'(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?', GS.kicad_version)
    if m is None:
        GS.exit_with_error(f"Unable to detect KiCad version, got: `{GS.kicad_version}`", NO_PCBNEW_MODULE)
    GS.kicad_version_major = int(m.group(1))
    GS.kicad_version_minor = int(m.group(2))
    GS.kicad_version_patch = int(m.group(3))
    GS.kicad_version_subpatch = 0 if m.group(4) is None else int(m.group(4))
    GS.kicad_version_n = (GS.kicad_version_major*10000000+GS.kicad_version_minor*10000+GS.kicad_version_patch*10 +
                          GS.kicad_version_subpatch)
    GS.ki5 = GS.kicad_version_major < 6
    GS.ki6 = GS.kicad_version_major >= 6
    GS.ki6_only = GS.kicad_version_major == 6
    GS.ki7 = GS.kicad_version_major >= 7
    GS.ki8 = GS.kicad_version_major >= 8
    GS.ki9 = GS.kicad_version_major >= 9
    GS.ki10 = GS.kicad_version_major >= 10
    GS.ki11 = GS.kicad_version_major >= 11 or (GS.kicad_version_major == 10 and GS.kicad_version_minor == 99)


def get_layers_info_pn():
    pcbnew = GS.pn
    GS.DEFAULT_LAYER_NAMES = {
        'F.Cu': pcbnew.F_Cu,
        'B.Cu': pcbnew.B_Cu,
        'F.Adhes': pcbnew.F_Adhes,
        'B.Adhes': pcbnew.B_Adhes,
        'F.Paste': pcbnew.F_Paste,
        'B.Paste': pcbnew.B_Paste,
        'F.SilkS': pcbnew.F_SilkS,
        'B.SilkS': pcbnew.B_SilkS,
        'F.Mask': pcbnew.F_Mask,
        'B.Mask': pcbnew.B_Mask,
        'Dwgs.User': pcbnew.Dwgs_User,
        'Cmts.User': pcbnew.Cmts_User,
        'Eco1.User': pcbnew.Eco1_User,
        'Eco2.User': pcbnew.Eco2_User,
        'Edge.Cuts': pcbnew.Edge_Cuts,
        'Margin': pcbnew.Margin,
        'F.CrtYd': pcbnew.F_CrtYd,
        'B.CrtYd': pcbnew.B_CrtYd,
        'F.Fab': pcbnew.F_Fab,
        'B.Fab': pcbnew.B_Fab,
    }
    # Add all the Inner layers
    for i in range(1, 31):
        name = 'In'+str(i)+'.Cu'
        GS.DEFAULT_INNER_LAYER_NAMES.add(name)
        GS.DEFAULT_LAYER_NAMES[name] = (i+1)*2 if GS.ki9 else pcbnew.In1_Cu+i-1
        GS.DEFAULT_LAYER_DESC[name] = 'Inner layer '+str(i)
    if GS.ki6:
        # Add all the User.N layers
        step = 2 if GS.ki9 else 1
        for i in range(1, 46 if GS.ki9 else 10):
            name = 'User.'+str(i)
            GS.DEFAULT_LAYER_NAMES[name] = pcbnew.User_1+(i-1)*step
            GS.DEFAULT_LAYER_DESC[name] = 'User layer '+str(i)
    # Common layer IDs
    GS.F_Cu = pcbnew.F_Cu
    GS.B_Cu = pcbnew.B_Cu
    GS.F_Adhes = pcbnew.F_Adhes
    GS.B_Adhes = pcbnew.B_Adhes
    GS.F_Paste = pcbnew.F_Paste
    GS.B_Paste = pcbnew.B_Paste
    GS.F_SilkS = pcbnew.F_SilkS
    GS.B_SilkS = pcbnew.B_SilkS
    GS.F_Mask = pcbnew.F_Mask
    GS.B_Mask = pcbnew.B_Mask
    GS.F_Fab = pcbnew.F_Fab
    GS.B_Fab = pcbnew.B_Fab
    GS.Edge_Cuts = pcbnew.Edge_Cuts
    GS.Cmts_User = pcbnew.Cmts_User
    # Available plotter formats
    GS.PLOT_FORMAT_HPGL = pcbnew.PLOT_FORMAT_HPGL
    GS.PLOT_FORMAT_GERBER = pcbnew.PLOT_FORMAT_GERBER
    GS.PLOT_FORMAT_POST = pcbnew.PLOT_FORMAT_POST
    GS.PLOT_FORMAT_DXF = pcbnew.PLOT_FORMAT_DXF
    GS.PLOT_FORMAT_PDF = pcbnew.PLOT_FORMAT_PDF
    GS.PLOT_FORMAT_SVG = pcbnew.PLOT_FORMAT_SVG
    # Drill Marks
    if hasattr(pcbnew, 'DRILL_MARKS_NO_DRILL_SHAPE'):
        GS.NO_DRILL_SHAPE = pcbnew.DRILL_MARKS_NO_DRILL_SHAPE
        GS.SMALL_DRILL_SHAPE = pcbnew.DRILL_MARKS_SMALL_DRILL_SHAPE
        GS.FULL_DRILL_SHAPE = pcbnew.DRILL_MARKS_FULL_DRILL_SHAPE
    elif hasattr(pcbnew, 'PCB_PLOT_PARAMS'):
        GS.NO_DRILL_SHAPE = pcbnew.PCB_PLOT_PARAMS.NO_DRILL_SHAPE
        GS.SMALL_DRILL_SHAPE = pcbnew.PCB_PLOT_PARAMS.SMALL_DRILL_SHAPE
        GS.FULL_DRILL_SHAPE = pcbnew.PCB_PLOT_PARAMS.FULL_DRILL_SHAPE
    else:
        GS.NO_DRILL_SHAPE = 0
        GS.SMALL_DRILL_SHAPE = 1
        GS.FULL_DRILL_SHAPE = 2
    # Drill Zeros Format
    GS.DZF_DECIMAL = pcbnew.EXCELLON_WRITER.DECIMAL_FORMAT
    GS.DZF_SUPPRESS_LEADING = pcbnew.EXCELLON_WRITER.SUPPRESS_LEADING
    GS.DZF_SUPPRESS_TRAILING = pcbnew.EXCELLON_WRITER.SUPPRESS_TRAILING
    GS.DZF_KEEP_ZEROS = pcbnew.EXCELLON_WRITER.KEEP_ZEROS
    # DXF Units
    if hasattr(pcbnew, 'DXF_UNITS_MM'):
        GS.DXF_UNITS_MILLIMETERS = pcbnew.DXF_UNITS_MM
        GS.DXF_UNITS_INCHES = pcbnew.DXF_UNITS_INCH
    elif hasattr(pcbnew, 'DXF_UNITS_MILLIMETERS'):
        GS.DXF_UNITS_MILLIMETERS = pcbnew.DXF_UNITS_MILLIMETERS
        GS.DXF_UNITS_INCHES = pcbnew.DXF_UNITS_INCHES
    else:
        GS.DXF_UNITS_MILLIMETERS = 1
        GS.DXF_UNITS_INCHES = 0
    # Pad Fabrication Property
    GS.PFP_NONE = pcbnew.PAD_PROP_NONE
    GS.PFP_BGA = pcbnew.PAD_PROP_BGA
    GS.PFP_FIDUCIAL_GLBL = pcbnew.PAD_PROP_FIDUCIAL_GLBL
    GS.PFP_FIDUCIAL_LOCAL = pcbnew.PAD_PROP_FIDUCIAL_LOCAL
    GS.PFP_TESTPOINT = pcbnew.PAD_PROP_TESTPOINT
    GS.PFP_HEATSINK = pcbnew.PAD_PROP_HEATSINK
    GS.PFP_CASTELLATED = pcbnew.PAD_PROP_CASTELLATED
    GS.PFP_MECHANICAL = pcbnew.PAD_PROP_MECHANICAL if GS.ki9 else GS.PFP_CASTELLATED+1
    GS.PFP_PRESSFIT = pcbnew.PAD_PROP_PRESSFIT if GS.ki10 else GS.PFP_MECHANICAL+1
    # Units
    if hasattr(pcbnew, 'IU_PER_MM'):
        GS.IU_PER_MM = pcbnew.IU_PER_MM
        GS.IU_PER_MILS = pcbnew.IU_PER_MILS
    else:
        GS.IU_PER_MM = pcbnew.pcbIUScale.IU_PER_MM
        GS.IU_PER_MILS = pcbnew.pcbIUScale.IU_PER_MILS
    # Pad Type
    GS.PT_PTH = pcbnew.PAD_ATTRIB_PTH
    GS.PT_NPTH = pcbnew.PAD_ATTRIB_NPTH
    GS.PT_SMD = pcbnew.PAD_ATTRIB_SMD
    GS.PT_EDGE_CONNECTOR = pcbnew.PAD_ATTRIB_CONN
    # Pad Shape
    GS.PSS_CIRCLE = pcbnew.PAD_SHAPE_CIRCLE
    GS.PSS_RECTANGLE = pcbnew.PAD_SHAPE_RECT
    GS.PSS_OVAL = pcbnew.PAD_SHAPE_OVAL
    GS.PSS_TRAPEZOID = pcbnew.PAD_SHAPE_TRAPEZOID
    GS.PSS_ROUNDRECT = pcbnew.PAD_SHAPE_ROUNDRECT
    GS.PSS_CHAMFEREDRECT = pcbnew.PAD_SHAPE_CHAMFERED_RECT
    GS.PSS_CUSTOM = pcbnew.PAD_SHAPE_CUSTOM
    # Text justify
    if GS.ki7:
        GS.HA_LEFT = pcbnew.GR_TEXT_H_ALIGN_LEFT
        GS.HA_RIGHT = pcbnew.GR_TEXT_H_ALIGN_RIGHT
        GS.HA_CENTER = pcbnew.GR_TEXT_H_ALIGN_CENTER
        GS.VA_TOP = pcbnew.GR_TEXT_V_ALIGN_TOP
        GS.VA_CENTER = pcbnew.GR_TEXT_V_ALIGN_CENTER
        GS.VA_BOTTOM = pcbnew.GR_TEXT_V_ALIGN_BOTTOM
    else:
        GS.HA_LEFT = pcbnew.GR_TEXT_HJUSTIFY_LEFT
        GS.HA_RIGHT = pcbnew.GR_TEXT_HJUSTIFY_RIGHT
        GS.HA_CENTER = pcbnew.GR_TEXT_HJUSTIFY_CENTER
        GS.VA_TOP = pcbnew.GR_TEXT_VJUSTIFY_TOP
        GS.VA_CENTER = pcbnew.GR_TEXT_VJUSTIFY_CENTER
        GS.VA_BOTTOM = pcbnew.GR_TEXT_VJUSTIFY_BOTTOM


def get_layers_info_kp():
    kipy = GS.kp
    for i in range(128):
        name = kipy.util.board_layer.canonical_name(i)
        if name == 'Unknown':
            continue
        GS.DEFAULT_LAYER_NAMES[name] = i
        if name.startswith('In') and name.endswith('.Cu'):
            GS.DEFAULT_INNER_LAYER_NAMES.add(name)
            GS.DEFAULT_LAYER_DESC[name] = 'Inner layer '+name[2:-3]
        elif name.startswith('User.'):
            GS.DEFAULT_LAYER_DESC[name] = 'User layer '+name[5:]
    GS.F_Cu = GS.DEFAULT_LAYER_NAMES['F.Cu']
    GS.B_Cu = GS.DEFAULT_LAYER_NAMES['B.Cu']
    GS.F_Adhes = GS.DEFAULT_LAYER_NAMES['F.Adhes']
    GS.B_Adhes = GS.DEFAULT_LAYER_NAMES['B.Adhes']
    GS.F_Paste = GS.DEFAULT_LAYER_NAMES['F.Paste']
    GS.B_Paste = GS.DEFAULT_LAYER_NAMES['B.Paste']
    GS.F_SilkS = GS.DEFAULT_LAYER_NAMES['F.SilkS']
    GS.B_SilkS = GS.DEFAULT_LAYER_NAMES['B.SilkS']
    GS.F_Mask = GS.DEFAULT_LAYER_NAMES['F.Mask']
    GS.B_Mask = GS.DEFAULT_LAYER_NAMES['B.Mask']
    GS.F_Fab = GS.DEFAULT_LAYER_NAMES['F.Fab']
    GS.B_Fab = GS.DEFAULT_LAYER_NAMES['B.Fab']
    GS.Edge_Cuts = GS.DEFAULT_LAYER_NAMES['Edge.Cuts']
    GS.Cmts_User = GS.DEFAULT_LAYER_NAMES['Cmts.User']
    # Available plotter formats
    GS.PLOT_FORMAT_HPGL = 0  # Not longer usable
    GS.PLOT_FORMAT_GERBER = 1
    GS.PLOT_FORMAT_POST = 2
    GS.PLOT_FORMAT_DXF = 3
    GS.PLOT_FORMAT_PDF = 4
    GS.PLOT_FORMAT_SVG = 5
    # Drill Marks
    bj2 = kipy.proto.board.board_jobs_pb2
    GS.NO_DRILL_SHAPE = bj2.PDM_NONE
    GS.SMALL_DRILL_SHAPE = bj2.PDM_SMALL
    GS.FULL_DRILL_SHAPE = bj2.PDM_FULL
    # Drill Zeros Format
    GS.DZF_DECIMAL = bj2.DZF_DECIMAL
    GS.DZF_SUPPRESS_LEADING = bj2.DZF_SUPPRESS_LEADING
    GS.DZF_SUPPRESS_TRAILING = bj2.DZF_SUPPRESS_TRAILING
    GS.DZF_KEEP_ZEROS = bj2.DZF_KEEP_ZEROS
    # Drill Map Format
    GS.PLOT_FMT_TO_DMF = {'ps': bj2.DMF_POSTSCRIPT,
                          'gerber': bj2.DMF_GERBER_X2,
                          'dxf': bj2.DMF_DXF,
                          'svg': bj2.DMF_SVG,
                          'pdf': bj2.DMF_PDF,
                          '': bj2.DMF_UNKNOWN}
    # Drill Gerber Precision
    GS.DGP_4_5 = bj2.DGP_4_5
    GS.DGP_4_6 = bj2.DGP_4_6
    # IPC 2581 Version
    GS.IPC2581V_B = bj2.IPC2581V_B
    GS.IPC2581V_C = bj2.IPC2581V_C
    # Stats Output Format
    GS.SOF_REPORT = bj2.SOF_REPORT
    GS.SOF_JSON = bj2.SOF_JSON
    # ODB++ Compression
    # GS.ODBC_NONE = bj2.ODBC_NONE
    # GS.ODBC_ZIP = bj2.ODBC_ZIP
    # GS.ODBC_TGZ = bj2.ODBC_TGZ
    GS.ODB_COMPRESSION = {'none': bj2.ODBC_NONE, 'zip': bj2.ODBC_ZIP, 'tgz': bj2.ODBC_TGZ}
    # Board 3D Format
    GS.B3D_FORMAT = {'step': bj2.B3D_STEP, 'stpz': bj2.B3D_STEPZ, 'brep': bj2.B3D_BREP, 'xao': bj2.B3D_XAO,
                     'glb': bj2.B3D_GLB, 'vrml': bj2.B3D_VRML, 'ply': bj2.B3D_PLY, 'stl': bj2.B3D_STL,
                     'u3d': bj2.B3D_U3D, 'pdf': bj2.B3D_PDF}
    # Via Type
    bt2 = kipy.proto.board.board_types_pb2
    GS.VIATYPE_THROUGH = bt2.VT_THROUGH             # Through vias always start on F_Cu and end on B_Cu
    GS.VIATYPE_BLIND = bt2.VT_BLIND                 # Blind vias start on an outer layer and end in the middle (Since V10)
    GS.VIATYPE_BURIED = bt2.VT_BURIED               # Buried vias start and end on inner layers (Since V10)
    GS.VIATYPE_MICROVIA = bt2.VT_MICRO              # Microvias, blind/buried vias, can have arbitrary start and end layers,
    #                                                 but also have different size defaults and design rules
    GS.VIATYPE_BLIND_BURIED = bt2.VT_BLIND_BURIED   # Blind/buried vias can have arbitrary start and end layers
    # Pad Type
    GS.PT_PTH = bt2.PT_PTH
    GS.PT_NPTH = bt2.PT_NPTH
    GS.PT_SMD = bt2.PT_SMD
    GS.PT_EDGE_CONNECTOR = bt2.PT_EDGE_CONNECTOR
    # Drill Shape
    GS.DS_CIRCLE = bt2.DS_CIRCLE
    GS.DS_OBLONG = bt2.DS_OBLONG
    GS.DS_UNDEFINED = bt2.DS_UNDEFINED
    # Footprint Mounting Style
    GS.FMS_THROUGH_HOLE = bt2.FMS_THROUGH_HOLE
    GS.FMS_SMD = bt2.FMS_SMD
    GS.FMS_UNSPECIFIED = bt2.FMS_UNSPECIFIED
    GS.FMS_TO_STR = {GS.FMS_THROUGH_HOLE: 'THT', GS.FMS_SMD: 'SMD', GS.FMS_UNSPECIFIED: 'UNSPECIFIED'}
    # Pad Fabrication Property
    GS.PFP_NONE = bt2.PFP_NONE
    GS.PFP_BGA = bt2.PFP_BGA
    GS.PFP_FIDUCIAL_GLOBAL = bt2.PFP_FIDUCIAL_GLOBAL
    GS.PFP_FIDUCIAL_LOCAL = bt2.PFP_FIDUCIAL_LOCAL
    GS.PFP_TESTPOINT = bt2.PFP_TESTPOINT
    GS.PFP_HEATSINK = bt2.PFP_HEATSINK
    GS.PFP_CASTELLATED = bt2.PFP_CASTELLATED
    GS.PFP_MECHANICAL = bt2.PFP_MECHANICAL
    GS.PFP_PRESSFIT = bt2.PFP_PRESSFIT
    # Pad Shape
    GS.PSS_CIRCLE = bt2.PSS_CIRCLE
    GS.PSS_RECTANGLE = bt2.PSS_RECTANGLE
    GS.PSS_OVAL = bt2.PSS_OVAL
    GS.PSS_TRAPEZOID = bt2.PSS_TRAPEZOID
    GS.PSS_ROUNDRECT = bt2.PSS_ROUNDRECT
    GS.PSS_CHAMFEREDRECT = bt2.PSS_CHAMFEREDRECT
    GS.PSS_CUSTOM = bt2.PSS_CUSTOM
    # Units
    ct2 = kipy.proto.common.types.enums_pb2
    GS.U_INCH = ct2.U_INCH
    GS.U_MM = ct2.U_MM
    GS.U_MILS = ct2.U_MILS
    GS.U_METERS = ct2.U_METERS
    GS.U_TENTHS = ct2.U_TENTHS
    # Text justify
    GS.HA_LEFT = ct2.HA_LEFT
    GS.HA_RIGHT = ct2.HA_RIGHT
    GS.HA_CENTER = ct2.HA_CENTER
    GS.VA_TOP = ct2.VA_TOP
    GS.VA_CENTER = ct2.VA_CENTER
    GS.VA_BOTTOM = ct2.VA_BOTTOM
    # Board Origin Type
    bc2 = kipy.proto.board.board_commands_pb2
    GS.BOT_GRID = bc2.BOT_GRID
    GS.BOT_DRILL = bc2.BOT_DRILL
    # KiCad Object Type
    ct = kipy.proto.common.types
    GS.KOT_PCB_SHAPE = ct.KOT_PCB_SHAPE
    GS.KOT_PCB_FOOTPRINT = ct.KOT_PCB_FOOTPRINT
    GS.KOT_PCB_PAD = ct.KOT_PCB_PAD
    GS.KOT_PCB_TRACE = ct.KOT_PCB_TRACE
    GS.KOT_PCB_VIA = ct.KOT_PCB_VIA
    GS.KOT_PCB_TEXT = ct.KOT_PCB_TEXT
    GS.KOT_PCB_TEXTBOX = ct.KOT_PCB_TEXTBOX
    GS.KOT_PCB_TABLE = ct.KOT_PCB_TABLE
    GS.KOT_PCB_TABLECELL = ct.KOT_PCB_TABLECELL
    GS.KOT_PCB_ARC = ct.KOT_PCB_ARC
    GS.KOT_PCB_DIMENSION = ct.KOT_PCB_DIMENSION
    GS.KOT_PCB_ZONE = ct.KOT_PCB_ZONE
    GS.KOT_PCB_BARCODE = ct.KOT_PCB_BARCODE
    GS.KOT_PCB_REFERENCE_IMAGE = ct.KOT_PCB_REFERENCE_IMAGE
    # Units
    GS.IU_PER_MM = kipy.util.units.from_mm(1)
    GS.IU_PER_MILS = kipy.util.units.from_mils(1)


def get_layers_info():
    if GS.pn is not None:
        get_layers_info_pn()
    else:
        get_layers_info_kp()
    GS.ID_2_DEFAULT_NAME = {v: k for k, v in GS.DEFAULT_LAYER_NAMES.items()}
    for k, v in GS.KICAD6_RENAME.items():
        GS.DEFAULT_LAYER_NAMES[v] = GS.DEFAULT_LAYER_NAMES[k]


def detect_kicad():
    import_kicad_api()
    get_kicad_version()
    get_layers_info()
    GS.set_version_pointers()

    # Setup details dependent on the API version
    if GS.ki10 and GS.pn is not None:
        # From pcbnew/pcb_track_types.h
        # pcbnew definitions found in RC1, but not in RC2
        if hasattr(GS.pn, 'VIATYPE_THROUGH'):
            GS.VIATYPE_THROUGH = GS.pn.VIATYPE_THROUGH     # always a through hole via
            GS.VIATYPE_BLIND = GS.pn.VIATYPE_BLIND         # this via can be on internal layers
            GS.VIATYPE_BURIED = GS.pn.VIATYPE_BURIED       # this via can be on internal layers
            GS.VIATYPE_MICROVIA = GS.pn.VIATYPE_MICROVIA   # this via which connect from an external layer
            # to the near neighbor internal layer
        else:
            GS.VIATYPE_THROUGH = 4
            GS.VIATYPE_BLIND = 2
            GS.VIATYPE_BURIED = 3
            GS.VIATYPE_MICROVIA = 1
    GS.footprint_gr_type = 'MGRAPHIC' if not GS.ki8 else 'PCB_SHAPE'
    GS.board_gr_type = 'PCB_SHAPE'
    GS.footprint_update_local_coords = GS.dummy1 if GS.ki8 else GS.footprint_update_local_coords_ki7

    logger.debug('Detected KiCad v{}.{}.{} ({} {})'.format(GS.kicad_version_major, GS.kicad_version_minor,
                 GS.kicad_version_patch, GS.kicad_version, GS.kicad_version_n))

    # Used to look for plug-ins.
    # KICAD_PATH isn't good on my system.
    # The kicad-nightly package overwrites the regular package!!
    GS.kicad_share_path = '/usr/share/kicad'

    # Setup some file/paths according to the KiCad version
    if GS.ki6:
        if GS.ki11:
            # TODO: Anything better?
            GS.kicad_conf_path = os.path.expanduser(f'~/.config/kicad/{GS.kicad_version_major}.{GS.kicad_version_minor}')
        else:
            GS.kicad_conf_path = GS.pn.GetSettingsManager().GetUserSettingsPath()
        if nightly:
            # Nightly Debian packages uses `/usr/share/kicad-nightly/kicad-nightly.env` as an environment extension
            # This script defines KICAD_CONFIG_HOME="$HOME/.config/kicadnightly"
            # So we just patch it, as we patch the name of the binaries
            # No longer needed for 202112021512+6.0.0+rc1+287+gbb08ef2f41+deb11
            # GS.kicad_conf_path = GS.kicad_conf_path.replace('/kicad/', '/kicadnightly/')
            GS.kicad_share_path = GS.kicad_share_path.replace('/kicad/', '/kicad-nightly/')
            GS.kicad_dir = 'kicad-nightly'
            GS.kicad_cli = 'kicad-cli-nightly'
        GS.pro_ext = '.kicad_pro'
        # KiCad 6+ doesn't support the Rescue layer, they can save it to disk, but can't load it
    else:
        # Bug in KiCad (#6989), prints to stderr:
        # `../src/common/stdpbase.cpp(62): assert "traits" failed in Get(test_dir): create wxApp before calling this`
        # Found in KiCad 5.1.8, 5.1.9
        # So we temporarily suppress stderr
        with hide_stderr():
            GS.kicad_conf_path = GS.pn.GetKicadConfigPath()
        GS.pro_ext = '.pro'

    # Dirs to look for plugins
    GS.kicad_plugins_dirs = []
    # /usr/share/kicad/*
    GS.kicad_plugins_dirs.append(os.path.join(GS.kicad_share_path, 'scripting'))
    GS.kicad_plugins_dirs.append(os.path.join(GS.kicad_share_path, 'scripting', 'plugins'))
    GS.kicad_plugins_dirs.append(os.path.join(GS.kicad_share_path, '3rdparty', 'plugins'))  # KiCad 6.0 PCM
    # ~/.config/kicad/*
    GS.kicad_plugins_dirs.append(os.path.join(GS.kicad_conf_path, 'scripting'))
    GS.kicad_plugins_dirs.append(os.path.join(GS.kicad_conf_path, 'scripting', 'plugins'))
    # ~/.kicad_plugins and ~/.kicad
    home = os.path.expanduser('~')
    if home:
        GS.kicad_plugins_dirs.append(os.path.join(home, '.kicad_plugins'))
        GS.kicad_plugins_dirs.append(os.path.join(home, '.kicad', 'scripting'))
        GS.kicad_plugins_dirs.append(os.path.join(home, '.kicad', 'scripting', 'plugins'))
        if GS.kicad_version_major >= 6:
            ver_dir = str(GS.kicad_version_major)+'.'+str(GS.kicad_version_minor)
            if GS.on_macos or GS.on_windows:
                local_share = os.path.join(home, 'Documents', 'KiCad', ver_dir)
            else:
                local_share = os.path.join(home, '.local', 'share', 'kicad', ver_dir)
            GS.kicad_plugins_dirs.append(os.path.join(local_share, 'scripting'))
            GS.kicad_plugins_dirs.append(os.path.join(local_share, 'scripting', 'plugins'))
            GS.kicad_plugins_dirs.append(os.path.join(local_share, '3rdparty', 'plugins'))   # KiCad 6.0 PCM
    if GS.debug_level > 1:
        logger.debug('KiCad config path {}'.format(GS.kicad_conf_path))


def parse_defines(args):
    if args.defs_from_env:
        GS.cli_defines.update(os.environ)
    if args.defs_from_project:
        GS.cli_defines.update(GS.load_pro_variables())
    for define in args.define:
        if '=' not in define:
            GS.exit_with_error(f'Malformed `define` option, must be VARIABLE=VALUE ({define})', EXIT_BAD_ARGS)
        var = define.split('=')[0]
        GS.cli_defines[var] = define[len(var)+1:]


def parse_global_redef(args):
    for redef in args.global_redef:
        if '=' not in redef:
            GS.exit_with_error(f'Malformed global-redef option, must be VARIABLE=VALUE ({redef})', EXIT_BAD_ARGS)
        var = redef.split('=')[0]
        GS.cli_global_defs[var] = redef[len(var)+1:]


class SimpleFilter(object):
    def __init__(self, num: int, regex=''):
        self.number = num
        self._regex = re.compile(regex)
        self.regex = regex
        self.error = ''


def detect_ci_env():
    GS.ci_cd_detected = os.path.isfile('/etc/kiauto_tag') or ('GITLAB_CI' in os.environ) or ('GITHUB_RUN_ID' in os.environ)
    return GS.ci_cd_detected


def apply_warning_filter(args):
    if args.no_warn:
        try:
            log.set_filters([SimpleFilter(int(n)) for n in args.no_warn.split(',')])
        except ValueError:
            GS.exit_with_error(f'-w/--no-warn must specify a comma separated list of numbers ({args.no_warn})', EXIT_BAD_ARGS)
    if detect_ci_env() and not args.warn_ci_cd:
        # Disable warnings we always get on docker images
        logger.debug('Filtering warnings we always get on CI/CD')
        log.set_filters([SimpleFilter(int(n[2:5]), regex=r) for n, r in CI_CD_WARNINGS])


def debug_arguments(args):
    if GS.debug_level > 1:
        logger.debug('Command line arguments:\n'+str(sys.argv))
        logger.debug('Command line parsed:\n'+str(args))


def detect_windows():  # pragma: no cover (Windows)
    if platform.system() != 'Windows':
        return
    # Note: We assume this is the Python from KiCad, but we should check it ...
    GS.on_windows = True
    logger.warning(W_ONWIN+'Running on Windows, this is experimental, please report any problem')


def detect_macos():  # pragma: no cover (Darwin)
    if platform.system() != 'Darwin':
        return
    # Note: We assume this is the Python from KiCad, but we should check it ...
    GS.on_macos = True
    logger.warning(W_ONMAC+'Running on macOS, this is experimental, please report any problem')


def check_needs_convert() -> bool:
    """ Try to convert Altium PCBs to KiCad.
        If successful just use the converted file. """
    if GS.pcb_file is None:
        return False
    ext = os.path.splitext(GS.pcb_fname)[1]
    if ext.lower() != '.pcbdoc':
        return False
    command = GS.check_tool_dep('convert_pcb', 'KiAuto')
    new_name = GS.pcb_basename+'.kicad_pcb'
    cmd = [command, 'convert', '-o', new_name, GS.pcb_file, GS.pcb_dir]
    cmd, _ = GS.add_extra_options(cmd)
    exec_with_retry(cmd, FAILED_EXECUTE)
    GS.set_pcb(os.path.join(GS.pcb_dir, new_name))
    return True


def add_kikit_plugins_dir():
    kikit_plugin_dir = os.path.dirname(os.path.dirname(__file__))
    current_pythonpath = os.environ.get("PYTHONPATH", "")
    existing_paths = current_pythonpath.split(os.pathsep) if current_pythonpath else []
    if kikit_plugin_dir not in existing_paths:
        existing_paths.append(kikit_plugin_dir)
    os.environ['PYTHONPATH'] = os.pathsep.join(existing_paths)


def initialization(args, progress=None):
    detect_windows()
    detect_macos()
    detect_kicad()
    debug_arguments(args)

    # Force iBoM to avoid the use of graphical stuff
    os.environ['INTERACTIVE_HTML_BOM_NO_DISPLAY'] = 'True'
    # Tell git that we don't want interactive stuff
    os.environ['GIT_TERMINAL_PROMPT'] = '0'
    # Add KiKit plug-ins dir
    add_kikit_plugins_dir()

    # Parse global overwrite options
    parse_global_redef(args)

    # Disable auto-download if needed
    if args.no_auto_download:
        dep_downloader.disable_auto_download = True

    # Output dir: relative to CWD (absolute path overrides)
    GS.out_dir = os.path.join(os.getcwd(), args.out_dir)

    # Load output and preflight plugins
    load_actions(progress)


def main():
    set_locale()
    ver = 'KiBot '+__version__+' - '+__copyright__+' - License: '+__license__
    GS.out_dir_in_cmd_line = '-d' in sys.argv or '--out-dir' in sys.argv
    args = docopt(__doc__, version=ver, options_first=True)

    # Set the specified verbosity
    GS.debug_enabled = log.set_verbosity(logger, args.verbose, args.quiet)
    log.debug_level = GS.debug_level = args.verbose
    # We can log all the debug info to a separated file
    if args.log:
        if os.path.isfile(args.log):
            os.remove(args.log)
        else:
            os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
        log.set_file_log(args.log)
        log.debug_level = GS.debug_level = 10
    # The log setup finished, this is our first log message
    logger.debug('KiBot {} verbose level: {} started on {}'.format(__version__, args.verbose, datetime.now()))
    apply_warning_filter(args)
    log.stop_on_warnings = args.stop_on_warnings
    log.dont_stop = args.dont_stop
    log.warn_all = args.warn_all
    logger.debugl(2, f'Command line options: {args}')

    # Now we have the debug level set we can check (and optionally inform) KiCad info
    logger.debug('Start of initialization')
    if args.gui:
        from .GUI.gui import show_splash
        show_splash(initialization, args)
    else:
        initialization(args)
    logger.debug('End of initialization')

    if args.banner is not None:
        try:
            id = int(args.banner)
        except ValueError:
            GS.exit_with_error(f'The banner option needs an integer ({id})', EXIT_BAD_ARGS)
        logger.info(get_banner(id))

    GS.keep_temporals = args.keep_temporals

    if args.help_outputs or args.help_list_outputs:
        print_outputs_help(args.rst, details=args.help_outputs)
        sys.exit(0)
    if args.help_output:
        print_output_help(args.help_output)
        sys.exit(0)
    if args.help_preflights:
        print_preflights_help(args.rst)
        sys.exit(0)
    if args.help_variants:
        print_variants_help(args.rst)
        sys.exit(0)
    if args.help_filters:
        print_filters_help(args.rst)
        sys.exit(0)
    if args.help_global_options:
        print_global_options_help(args.rst)
        sys.exit(0)
    if args.help_dependencies:
        print_dependencies(args.markdown, args.json, args.rst)
        sys.exit(0)
    if args.help_list_rotations:
        print_list_rotations()
        sys.exit(0)
    if args.help_list_offsets:
        print_list_offsets()
        sys.exit(0)
    if args.help_banners:
        for c, b in enumerate(BANNERS):
            logger.info('Banner '+str(c))
            logger.info(b)
        sys.exit(0)
    if args.help_errors:
        print_errors(args.rst)
        sys.exit(0)
    if args.example:
        check_board_file(args.board_file)
        if args.copy_options and not args.board_file:
            GS.exit_with_error('Asked to copy options but no PCB specified.', EXIT_BAD_ARGS)
        create_example(args.board_file, GS.out_dir, args.copy_options, args.copy_and_expand)
        sys.exit(0)
    if args.schema:
        create_schema(GS.out_dir)
        sys.exit(0)

    if GS.ci_cd_detected:
        # Informed here to avoid interference with the various --help* options
        logger.info('CI/CD environment detected')

    if args.quick_start:
        # Some kind of wizard to get usable examples
        generate_examples(args.start, args.dry, args.type)
        sys.exit(0)

    # Determine the YAML file
    plot_config = solve_config(args.plot_config, args.only_names, args.gui or args.internal_check)
    if not args.list or args.config_outs:
        # Determine the SCH file
        GS.set_sch(solve_schematic('.', args.schematic, args.board_file, plot_config))
        if not args.list_variants:
            # Determine the PCB file
            GS.set_pcb(solve_board_file('.', args.board_file))
        # Determine the project file
        GS.set_pro(solve_project_file())
        check_needs_convert()

    # Parse preprocessor defines
    parse_defines(args)

    # Read the config file
    logger.debug('Starting to load the configuration')
    outputs = load_config(plot_config)

    # Is just "list the available targets"?
    if args.list:
        list_pre_and_outs(logger, outputs, args.config_outs, args.only_names, args.only_pre, args.only_groups,
                          args.output_name_first)
        sys.exit(0)

    # Import KiCad variants from the project or from the schematic
    from .var_kicad import KiCad
    # KiCad.add_default()
    if not KiCad.get_from_pro():
        if GS.sch_file:
            KiCad.get_from_sch()

    if args.list_variants:
        list_variants(logger, args.only_names, args.sub_pcbs)
        sys.exit(0)

    if args.makefile:
        # Only create a makefile
        generate_makefile(args.makefile, plot_config, outputs)
    elif args.gui:
        from .GUI.gui import do_gui
        logger.debug('Starting the GUI')
        do_gui(plot_config, args.target, args.invert_sel, args.skip_pre, args.cli_order, args.no_priority)
    elif args.internal_check:
        from .GUI.analyze import analyze
        analyze()
    else:
        if not args.variant and GS.ki10 and GS.global_kicad_default_variant and GS.sch and RegOutput.is_variant('Default'):
            # For KiCad 10 we have a "Default" variant, needed to apply various things
            # This is how KiCad shows in the GUI
            args.variant = ['Default']
        if args.variant:
            # One or more variants specified at the CLI
            if 'ALL' in args.variant:
                variants = list(RegOutput.get_variants().keys())
                if 'NONE' in args.variant:
                    variants.insert(0, 'NONE')
                if not variants:
                    GS.exit_with_error('Asking to generate ALL variants, but no variant defined', EXIT_BAD_ARGS)
                args.variant = variants
            logger.debug(f'Generating variants: {args.variant}')
            # Check the list of variants is valid and find their objects
            solved_variants = {}
            for variant in args.variant:
                if variant == 'NONE':
                    solved_variants[''] = None
                else:
                    try:
                        solved_variants[variant] = RegOutput.check_variant(variant)
                    except KiPlotConfigurationError as e:
                        GS.exit_with_error(str(e), EXIT_BAD_ARGS)
            # Now iterate all of them
            first = True
            for var_name, var_obj in solved_variants.items():
                logger.info(f'Variant `{var_name}`:')
                GS.variant = GS.global_variant = var_name
                GS.solved_global_variant = var_obj
                if first:
                    first = False
                else:
                    # Reset all outputs
                    for o in RegOutput.get_outputs():
                        old_tree = o._tree
                        o.__init__()
                        o.set_tree(old_tree)
                        o.name = old_tree.get('name')
                        o.type = old_tree.get('type')
                    # Preflights aren't "variantic", so skip all of them for the rest of variants
                    args.skip_pre = 'all'
                generate_outputs(args.target, args.invert_sel, args.skip_pre, args.cli_order, args.no_priority,
                                 dont_stop=args.dont_stop)
        else:
            # Do all the job (preflight + outputs)
            if False:
                import cProfile
                logger.error('Start')
                with cProfile.Profile() as pr:
                    generate_outputs(args.target, args.invert_sel, args.skip_pre, args.cli_order, args.no_priority,
                                     dont_stop=args.dont_stop)
                    pr.print_stats(sort='time')
                    pr.print_stats(sort='cumulative')
                logger.error('End')
            else:
                generate_outputs(args.target, args.invert_sel, args.skip_pre, args.cli_order, args.no_priority,
                                 dont_stop=args.dont_stop)
    # Print total warnings
    logger.log_totals()

    if args.fail_on_ignored and (GS.errors_ignored or log.errors_ignored):
        exit(IGNORED_ERRORS)

    if args.fail_on_warnings and logger.got_warnings(args.fail_on_ignored):
        exit(GOT_WARNINGS)


if __name__ == "__main__":
    main()   # pragma: no cover
