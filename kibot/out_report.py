# -*- coding: utf-8 -*-
# Copyright (c) 2022-2026 Salvador E. Tropea
# Copyright (c) 2022-2026 Instituto Nacional de Tecnología Industrial
# License: AGPL-3.0
# Project: KiBot (formerly KiPlot)
"""
Dependencies:
  - name: Pandoc
    role: Create PDF/ODF/DOCX files
    url: https://pandoc.org/
    url_down: https://github.com/jgm/pandoc/releases
    debian: pandoc
    arch: pandoc
    extra_deb: ['texlive', 'texlive-latex-base', 'texlive-latex-recommended']
    extra_arch: ['texlive-core']
    comments: 'In CI/CD environments: the `kicad_auto_test` docker image contains it.'
"""
import math
import os
import re

from .create_pdf import split_pdf
from .gs import GS
from .misc import (W_WRONGEXT, W_UNKPADSH, W_WRONGOAR, W_ECCLASST, W_BLINDVIAS, W_MICROVIAS, W_BURIEDVIAS)
from .registrable import RegOutput
from .out_base import VariantOptions
from .error import KiPlotConfigurationError
from .kiplot import config_output, run_command, get_output_targets, run_output
from .layer import Layer
from .dep_downloader import get_dep_data
from .macros import macros, document, output_class  # noqa: F401
from . import log
from . import __version__
from typing import Sequence

logger = log.get_logger()
INF = float('inf')
# This OAR is the minimum Eurocircuits does without extra charge
EC_SMALL_OAR = GS.from_mm(0.125)
# The minimum drill tool
EC_MIN_DRILL = GS.from_mm(0.1)
YES_NO = ['no', 'yes']


def do_round(v, dig):
    v = round(v+1e-9, dig)
    return v if dig else int(v)


def to_mm(iu, dig=2):
    """ KiCad Internal Units to millimeters """
    if hasattr(iu, 'x'):
        return (do_round(GS.to_mm(iu.x), dig), do_round(GS.to_mm(iu.y), dig))
    return do_round(GS.to_mm(iu), dig)


def to_mils(iu, dig=0):
    """ KiCad Internal Units to mils (1/1000 inch) """
    return do_round(GS.to_mils(iu), dig)


def to_inches(iu, dig=2):
    """ KiCad Internal Units to inches """
    return do_round(GS.to_mils(iu)/1000, dig)


def get_via_width(via):
    w = GS.get_via_width(via)
    if not isinstance(w, list):
        return w
    # Take the smaller pad for a KiCad 9 via
    return min(w)


def get_class_index(val, lst):
    """ Used to search in an Eurocircuits class vector.
        Returns the first match that is >= to val. """
    val = to_mm(val, 3)
    for c, v in enumerate(lst):
        if val >= v:
            return c
    return c+1


def get_pattern_class(track, clearance, oar, case, target=None):
    """ Returns the Eurocircuits Pattern class for a track width, clearance and OAR """
    c1 = (0.25, 0.2, 0.175, 0.150, 0.125, 0.1, 0.09)
    c2 = (0.2, 0.15, 0.15, 0.125, 0.125, 0.1, 0.1)
    ct = get_class_index(track, c1)
    cc = get_class_index(clearance, c1)
    co = get_class_index(oar, c2)
    cf = max(ct, max(cc, co))+3
    if target is not None and cf > target:
        if ct+3 > target:
            logger.warning(W_ECCLASST+"Track too narrow {} mm, should be ≥ {} mm".format(to_mm(track), c1[target-3]))
        if cc+3 > target:
            logger.warning(W_ECCLASST+"Clearance too small {} mm, should be ≥ {} mm".
                           format(to_mm(clearance), c1[target-3]))
        if co+3 > target:
            logger.warning(W_ECCLASST+"OAR too small {} mm, should be ≥ {} mm".format(to_mm(oar), c2[target-3]))
    logger.debug('Eurocircuits Pattern class for `{}` is {} because the clearance is {}, track is {} and OAR is {}'.
                 format(case, cf, to_mm(clearance), to_mm(track), to_mm(oar)))
    return cf


def get_drill_class(drill, case, target=None):
    """ Returns the Eurocircuits Drill class for a drill size.
        This is the real (tool) size. """
    c3 = (0.6, 0.45, 0.35, 0.25, 0.2)
    cd = get_class_index(drill, c3)
    res = chr(ord('A') + cd)
    if target is not None and cd > target:
        logger.warning(W_ECCLASST+"Drill too small {} mm, should be ≥ {} mm".format(to_mm(drill), c3[target]))
    logger.debug('Eurocircuits Drill class for `{}` is {} because the drill is {}'.format(case, res, to_mm(drill)))
    return res


def to_top_bottom(front, bottom) -> str:
    """ Returns a text indicating if the feature is in top/bottom layers """
    if front and bottom:
        return "TOP / BOTTOM"
    elif front:
        return "TOP"
    elif bottom:
        return "BOTTOM"
    return "NONE"


def to_smd_tht(smd, tht) -> str:
    """ Returns a text indicating if the components are SMD/THT """
    if smd and tht:
        return "SMD + THT"
    elif smd:
        return "SMD"
    elif tht:
        return "THT"
    return "NONE"


def to_top_bottom_color(front, bottom):
    """ Returns a text indicating the top/bottom colors """
    f = front.strip().lower()
    b = bottom.strip().lower()
    if f == b:
        return front.capitalize()
    return "Top: "+front.capitalize()+" / Bottom: "+bottom.capitalize()


def solve_edge_connector(val):
    if val == 'no':
        return ''
    if val == 'bevelled':
        return 'yes, bevelled'
    return val


def get_pad_info(pad) -> str:
    return ("Position {} on layer {}, size {} drill size {}".
            format(to_mm(pad.GetPosition()), GS.board.GetLayerName(pad.GetLayer()),
                   to_mm(pad.GetSize(), 4), to_mm(pad.GetDrillSize(), 4)))


def adjust_drill(val, is_pth: bool = True, pad=None):
    """ Add drill_size_increment if this is a PTH hole and round it to global_extra_pth_drill """
    if val == INF:
        return val
    step = GS.from_mm(GS.global_drill_size_increment)
    if is_pth:
        val += GS.from_mm(GS.global_extra_pth_drill)
    res = int((val+step/2)/step)*step
    # if pad:
    #     logger.error(f"{to_mm(val)} -> {to_mm(res)} {get_pad_info(pad)}")
    # else:
    #     logger.error(f"{to_mm(val)} -> {to_mm(res)}")
    return res


def list_nice(names: Sequence[str]):
    if len(names) == 1:
        return '`{}`'.format(names[0])
    res = ''
    for n in names[:-1]:
        res += ', `{}`'.format(n)
    res += ' and `{}`'.format(names[-1])
    return res[2:]


class PadProperty(object):
    pass


class ReportOptions(VariantOptions):
    def __init__(self):
        with document:
            self.output = GS.def_global_output
            """ *Output file name (%i='report', %x='txt') """
            self.template = 'full'
            """ *[full,full_svg,simple,testpoints,total_components,total_components_dnp,*] Name for one of the internal
                templates or a custom template file.
                Environment variables and ~ are allowed.
                The `total_components` template can be used to include a table containing components count
                in your PCB. Take a look at the `docs/samples/Component_Count_Table/` in the repo.
                Note: when converting to PDF PanDoc can fail on some Unicode values (use `simple_ASCII`).
                Note: the testpoint variables uses the `testpoint` fabrication attribute of pads """
            self.convert_from = 'markdown'
            """ Original format for the report conversion. Current templates are `markdown`. See `do_convert` """
            self.convert_to = 'pdf'
            """ *Target format for the report conversion. See `do_convert` """
            self.do_convert = False
            """ *Run `Pandoc` to convert the report. Note that Pandoc must be installed.
                The conversion is done assuming the report is in `convert_from` format.
                The output file will be in `convert_to` format.
                The available formats depends on the `Pandoc` installation """
            self.converted_output = GS.def_global_output
            """ Converted output file name (%i='report', %x=`convert_to`).
                Note that the extension should match the `convert_to` value """
            self.eurocircuits_class_target = '10F'
            """ Which Eurocircuits class are we aiming at """
            self.eurocircuits_reduce_holes = 0.45
            """ When computing the Eurocircuits category: Final holes sizes smaller or equal to this given
                diameter can be reduced to accommodate the correct annular ring values.
                Use 0 to disable it """
            self.alloy_specific_gravity = 7.4
            """ Specific gravity of the alloy used for the solder paste, in g/cm3.
                The 7.4 is the standard for lead-free (i.e. SAC305) for 63 Sn/37 Pb 8.4 is standard.
                Used to compute solder paste usage """
            self.flux_specific_gravity = 1.0
            """ Specific gravity of the flux used for the solder paste, in g/cm3.
                Usually between 1 and 1.1, the 1.0 is the most common case.
                Used to compute solder paste usage """
            self.solder_paste_metal_amount = 87.75
            """ [0,100] Amount of metal in the solder paste (percentage).
                For tin-lead 90 is more common.
                Used to compute solder paste usage """
            self.stencil_thickness = 0.12
            """ Stencil thickness in mm. Used to compute solder paste usage """
            self.mm_digits = 2
            """ Number of digits for values expressed in mm """
            self.mils_digits = 0
            """ Number of digits for values expressed in mils """
            self.in_digits = 2
            """ Number of digits for values expressed in inches """
            self.display_trailing_zeros = False
            """ Display trailing zeros """
            self.csv_remove_leading_spaces = False
            """ Remove any leading spaces/tabs at the end of each separator.
                Used por templates that generates CSV files where elements are aligned for easier reading """
            self.remove_split_pdfs = 'auto'
            """ [auto,yes,no] When we use PDF files they are split because `pandoc` can't deal with more than
                one page. You can delete them after converting the output. The `auto` value will do it when
                `do_convert` is enabled """
            self.collect_images = 'auto'
            """ [auto,yes,no] When enabled we look for outputs that can generate useful images.
                They are  `pdf_pcb_print`, `pcb_print`, `svg_pcb_print`, `pdf_sch_print`, `svg_sch_print`
                and may be others. They are executed in order to get their outputs and make them available
                using the `schematic_pdfs`, `schematic_svgs`, `layer_pdfs` and `layer_svgs` images.
                The problem is when a `pcb_print` output needs a table generated by a `report` output.
                This can lead to a 'chicken and the egg' problem.
                The `auto` option only enables the search when the output isn't a `csv`. """
        super().__init__()
        self._expand_id = 'report'
        self._expand_ext = 'txt'
        # Extra help for PanDoc
        dep = get_dep_data('report', 'PanDoc')
        deb_text = 'In Debian/Ubuntu environments: install '+list_nice([dep.deb_package]+dep.extra_deb)
        self._help_do_convert += ".\n"+'\n'.join(dep.comments)+'\n'+deb_text
        self._shown_defined = False

    def config(self, parent):
        super().config(parent)
        self.to_ascii = False
        if self.template.endswith('_ASCII'):
            self.template = self.template[:-6]
            self.to_ascii = True
        if self.template.lower() in ('full', 'simple', 'full_svg', 'testpoints', 'total_components'):
            self.template = os.path.abspath(os.path.join(GS.get_resource_path('report_templates'),
                                            'report_'+self.template.lower()+'.txt'))
        if not os.path.isabs(self.template):
            self.template = os.path.expandvars(os.path.expanduser(self.template))
        if not os.path.isfile(self.template):
            raise KiPlotConfigurationError("Missing report template: `{}`".format(self.template))
        m = re.match(r'(\d+)([A-F])', self.eurocircuits_class_target)
        if not m:
            raise KiPlotConfigurationError("Malformed Eurocircuits class, must be a number and a letter (<=10F)")
        self._ec_pat = int(m.group(1))
        if self._ec_pat < 3 or self._ec_pat > 10:
            raise KiPlotConfigurationError("Eurocircuits Pattern class out of range [3,10]")
        self._ec_drl = ord(m.group(2))-ord('A')

    def do_replacements(self, line, defined):
        """ Replace `${VAR}` patterns """
        context = {k: getattr(self, k) for k in dir(self) if k[0] != '_' and not callable(getattr(self, k))}
        for var in re.findall(r'\$\{([^\s\}]+)\}', line):
            if var[0] == '_':
                # Prevent access to internal data
                continue
            units = None
            var_ori = var
            m = re.match(r'^(%[^,]+),(.*)$', var)
            pattern = None
            capitalize = False
            if m:
                pattern = m.group(1)
                var = m.group(2)
            # Handle `_outpath` with optional indexing
            if var.endswith('_outpath') or '_outpath_' in var:
                base_var = var
                index = None
                idx_match = re.match(r'^(.*)_outpath_(\d+)$', var)
                if idx_match:
                    base_var = idx_match.group(1) + '_outpath'
                    index = int(idx_match.group(2)) - 1  # Convert 1-based to 0-based index

                output_name = base_var[:-8]  # Strip `_outpath`
                try:
                    targets, _, _ = get_output_targets(output_name, self._parent)
                    target = None
                    if isinstance(targets, list):
                        if index is not None:
                            if 0 <= index < len(targets):
                                target = targets[index]
                            else:
                                logger.warning(f"Index {index + 1} out of range for `{var_ori}`")
                        else:
                            target = targets[0]
                    else:
                        target = targets
                    if target is not None:
                        target_rel = os.path.relpath(target, os.path.join(GS.out_dir, self._parent.dir))
                        line = line.replace(f'${{{var_ori}}}', target_rel)
                except Exception as e:
                    logger.warning(f"Error processing _outpath for `{var_ori}`: {str(e)}")
                continue
            if var.endswith('_mm'):
                units = to_mm
                digits = self.mm_digits
                var = var[:-3]
            elif var.endswith('_in'):
                units = to_inches
                digits = self.in_digits
                var = var[:-3]
            elif var.endswith('_mils'):
                units = to_mils
                digits = self.mils_digits
                var = var[:-5]
            elif var.endswith('_cap'):
                capitalize = True
                var = var[:-4]
            val = None
            if var in defined:
                val = defined[var]
            else:
                try:
                    val = eval(var, {}, context)
                except NameError:
                    # Don't stop on undefined values, report and go on
                    pass
                except Exception as e:
                    raise KiPlotConfigurationError('wrong expression: `{}`\nPython says: `{}`'.format(var, str(e)))
            if val is not None:
                if val == INF:
                    val = 'N/A'
                elif units is not None and isinstance(val, (int, float)):
                    val = units(val, digits)
                    if self.display_trailing_zeros:
                        val = f"{val:.{digits}f}"
                if capitalize and isinstance(val, str):
                    val = val.upper()
                if pattern is not None:
                    clear = False
                    if 's' in pattern:
                        val = str(val)
                    else:
                        try:
                            val = float(val)
                        except ValueError:
                            val = 0
                            clear = True
                    rep = pattern % val
                    if clear:
                        rep = ' '*len(rep)
                else:
                    rep = str(val)
                line = line.replace('${'+var_ori+'}', rep)
            else:
                logger.non_critical_error('Unable to expand `{}`'.format(var))
                if not self._shown_defined:
                    self._shown_defined = True
                    logger.non_critical_error('Defined values: {}'.format([v for v in defined.keys() if v[0] != '_']))

        if self.csv_remove_leading_spaces:
            separator = self._parent.get_csv_separator()
            parts = line.split(separator)
            parts = [part.lstrip(' \t') for part in parts]
            line = separator.join(parts)

        return line

    def context_defined_tracks(self, line):
        """ Replace iterator for the `defined_tracks` context """
        text = ''
        for t in sorted(self._track_sizes):
            if not t:
                continue  # KiCad 6
            text += self.do_replacements(line, {'track': t})
        return text

    def context_used_tracks(self, line):
        """ Replace iterator for the `used_tracks` context """
        text = ''
        for t in sorted(self._tracks_m.keys()):
            text += self.do_replacements(line, {'track': t, 'count': self._tracks_m[t],
                                         'defined': YES_NO[t in self._tracks_defined]})
        return text

    def context_defined_vias(self, line):
        """ Replace iterator for the `defined_vias` context """
        text = ''
        for v in self._via_sizes_sorted:
            text += self.do_replacements(line, {'pad': v[1], 'drill': v[0]})
        return text

    def context_used_vias(self, line):
        """ Replace iterator for the `used_vias` context """
        text = ''
        if not self._vias_m:
            return text
        for v in self._vias_m:
            d = v[1]
            h = v[0]
            aspect = round(self.thickness/d, 1)
            # IPC-2222 Table 9.4
            producibility_level = 'C'
            if aspect < 9:
                if aspect < 5:
                    producibility_level = 'A'
                else:
                    producibility_level = 'B'
            defined = {'pad': v[1], 'drill': v[0]}
            defined['count'] = self._vias[v]
            defined['aspect'] = aspect
            defined['producibility_level'] = producibility_level
            defined['defined'] = YES_NO[(h, d) in self._vias_defined]
            text += self.do_replacements(line, defined)
        return text

    def context_hole_sizes_no_vias(self, line):
        """ Replace iterator for the `hole_sizes_no_vias` context """
        text = ''
        for d in sorted(self._drills.keys()):
            text += self.do_replacements(line, {'drill': d, 'count': self._drills[d]})
        return text

    def context_oval_hole_sizes(self, line):
        """ Replace iterator for the `oval_hole_sizes` context """
        text = ''
        for d in sorted(self._drills_oval.keys()):
            text += self.do_replacements(line, {'drill_1': d[0], 'drill_2': d[1], 'count': self._drills_oval[d]})
        return text

    def context_drill_tools(self, line):
        """ Replace iterator for the `drill_tools` context """
        text = ''
        for d in sorted(self._drills_real.keys()):
            text += self.do_replacements(line, {'drill': d, 'count': self._drills_real[d]})
        return text

    def context_stackup(self, line):
        """ Replace iterator for the `stackup` context """
        text = ''
        for s in self._stackup:
            context = {}
            for k in dir(s):
                val = getattr(s, k)
                if k[0] != '_' and not callable(val):
                    context[k] = val if val is not None else ''
            text += self.do_replacements(line, context)
        return text

    def _context_images(self, line, images):
        """ Replace iterator for the various contexts that expands images """
        text = ''
        for s in images:
            context = {'path': s[0], 'comment': s[1], 'new_line': '\n'}
            text += self.do_replacements(line, context)
        return text

    def context_nets_without_testpoint(self, line):
        """ Replace iterator for the `nets_without_testpoint` context """
        text = ''
        for s in self._nets_without_testpoint:
            context = {'net': s}
            text += self.do_replacements(line, context)
        return text

    def context_nets_with_one_testpoint(self, line):
        """ Replace iterator for the `nets_with_one_testpoint` context """
        text = ''
        for n, pads in self._nets_with_tp.items():
            if len(pads) > 1:
                continue
            context = {'net': n, 'pad': pads[0]}
            text += self.do_replacements(line, context)
        return text

    def context_nets_with_many_testpoints(self, line):
        """ Replace iterator for the `nets_with_many_testpoints` context """
        text = ''
        for n, pads in self._nets_with_tp.items():
            if len(pads) == 1:
                continue
            context = {'net': n, 'pads': ", ".join(pads)}
            text += self.do_replacements(line, context)
        return text

    def context_layer_pdfs(self, line):
        """ Replace iterator for the `layer_pdfs` context """
        return self._context_images(line, self._layer_pdfs)

    def context_layer_svgs(self, line):
        """ Replace iterator for the `layer_svgs` context """
        return self._context_images(line, self._layer_svgs)

    def context_schematic_pdfs(self, line):
        """ Replace iterator for the `schematic_pdfs` context """
        return self._context_images(line, self._schematic_pdfs)

    def context_schematic_svgs(self, line):
        """ Replace iterator for the `schematic_svgs` context """
        return self._context_images(line, self._schematic_svgs)

    def _context_individual_images(self, line, images):
        """ Replace iterator for the various contexts that expands one image """
        text = ''
        context = {'new_line': '\n'}
        for s in images:
            context['path_'+s[2]] = s[0]
            context['comment_'+s[2]] = s[1]
        text += self.do_replacements(line, context)
        return text

    def context_layer_pdf(self, line):
        """ Replace iterator for the `layer_pdf` context """
        return self._context_individual_images(line, self._layer_pdfs)

    def context_layer_svg(self, line):
        """ Replace iterator for the `layer_svg` context """
        return self._context_individual_images(line, self._layer_svgs)

    def context_schematic_pdf(self, line):
        """ Replace iterator for the `schematic_pdf` context """
        return self._context_individual_images(line, self._schematic_pdfs)

    def context_schematic_svg(self, line):
        """ Replace iterator for the `schematic_svg` context """
        return self._context_individual_images(line, self._schematic_svgs)

    @staticmethod
    def is_pure_smd(m):
        is_smd, is_tht, _, _, _, _ = GS.fp_get_attributes(m)
        return is_smd and not is_tht

    @staticmethod
    def is_not_virtual(m) -> bool:
        _, _, _, _, no_pos, _ = GS.fp_get_attributes(m)
        return not no_pos

    def measure_pcb(self, board):
        x1, y1, x2, y2 = GS.compute_pcb_boundary(board)
        if x1 is None:
            self.bb_w = self.bb_h = INF
        else:
            self.bb_w = x2-x1
            self.bb_h = y2-y1

    def compute_oar(self, pad, hole):
        """ Compute the OAR and the corrected OAR for Eurocircuits """
        oar_ec = oar = (pad-hole)/2
        if oar < EC_SMALL_OAR and oar > 0 and hole < GS.from_mm(self.eurocircuits_reduce_holes):
            # This hole is classified as "via hole" and has a problematic OAR
            hole_ec = max(adjust_drill(pad-2*EC_SMALL_OAR, is_pth=False), EC_MIN_DRILL)
            oar_ec = (pad-hole_ec)/2
            if GS.debug_level > 2:
                logger.debug('Adjusting drill from {} to {} to get an OAR of {}'.
                             format(to_mm(hole), to_mm(hole_ec), to_mm(oar_ec)))
        else:
            hole_ec = hole
        return oar, oar_ec, hole_ec

    def analyze_oar(self, oar_t, oar_ec_t, is_pth: bool, min_oar, pad, dr_x_real, dr_y_real, pad_sz, dr):
        """ Check the computed OAR and choose if we use it or not.
            Inform anomalies to the user. """
        if oar_t > 0:
            if is_pth:
                # For plated holes we always use it and report anomalies
                self.oar_pads = min(self.oar_pads, oar_t)
                self.oar_pads_ec = min(self.oar_pads_ec, oar_ec_t)
                if oar_t < min_oar:
                    logger.warning(W_WRONGOAR+"Really small OAR detected ({} mm) for pad {} using drill tool ({}, {})".
                                   format(to_mm(oar_t, 4), get_pad_info(pad), to_mm(dr_x_real), to_mm(dr_y_real)))
                    if pad_sz == dr:
                        logger.warning(W_WRONGOAR+"Try adjusting the drill size to an available drill tool")
            else:
                # For non plated holes KiCad doesn't even create a pad if pad_sz == dr
                if pad_sz != dr:
                    self.oar_pads = min(self.oar_pads, oar_t)
                    self.oar_pads_ec = min(self.oar_pads_ec, oar_ec_t)
        elif oar_t < 0:
            # The negative value can be a result of converting the drill size to a real drill size
            # So we inform it only if the pad and drill are different
            if pad_sz != dr and is_pth:
                logger.warning(W_WRONGOAR+"Negative OAR detected for pad "+get_pad_info(pad))
        elif oar_t == 0 and is_pth:
            logger.warning(W_WRONGOAR+"Plated pad without copper "+get_pad_info(pad))

    def get_board_thickness(self, board) -> int:
        if GS.pn:
            return self._ds.GetBoardThickness()
        # TODO: KiCad has a separated value, not currently available in the API (#157)
        return sum((la.thickness for la in board.get_stackup().layers))

    def collect_data(self, board):
        self.extra_pth_drill = GS.from_mm(GS.global_extra_pth_drill)
        ###########################################################
        # Board size
        ###########################################################
        # The value returned by ComputeBoundingBox(True) adds the drawing width!
        bb = GS.compute_pcb_boundary(board, False)
        self.bb_w_d = bb[2] - bb[0]
        self.bb_h_d = bb[3] - bb[1]
        self.measure_pcb(board)

        self._ds = board.GetDesignSettings() if GS.pn else board.get_design_rules()
        ###########################################################
        # Board thickness
        ###########################################################
        self.thickness = self.get_board_thickness(board)
        ###########################################################
        # Number of layers
        ###########################################################
        self.layers = len(Layer.get_copper())
        ###########################################################
        # Solder mask layers
        ###########################################################
        technical = set(Layer.get_technical().values())
        fmask = GS.F_Mask in technical
        bmask = GS.B_Mask in technical
        self.solder_mask = to_top_bottom(fmask, bmask)
        ###########################################################
        # Silk screen
        ###########################################################
        fsilk = GS.F_SilkS in technical
        bsilk = GS.B_SilkS in technical
        self.silk_screen = to_top_bottom(fsilk, bsilk)
        ###########################################################
        # Clearance
        ###########################################################
        if GS.pn:
            self.clearance = self._ds.GetSmallestClearanceValue()
            self.h2h = self._ds.m_HoleToHoleMin if not GS.ki5 else None
            self.c2h = self._ds.m_HoleClearance if not GS.ki5 else None
            self.c2e = self._ds.m_CopperEdgeClearance if not GS.ki5 else None
        else:
            constraints = self._ds.rules.constraints
            self.clearance = constraints.min_clearance
            self.h2h = constraints.hole_to_hole_min
            self.c2h = constraints.hole_clearance
            self.c2e = constraints.copper_edge_clearance
        ###########################################################
        # Track width (min)
        ###########################################################
        self.track_d = self._ds.m_TrackMinWidth if GS.pn else constraints.min_track_width
        self.oar_vias = self.oar_vias_ec = self.track = INF
        self._vias = {}
        self._vias_ec = {}
        self._tracks_m = {}
        self._drills_real = {}
        self._drills_ec = {}
        self.thru_vias_count = self.blind_vias_count = self.buried_vias_count = self.micro_vias_count = self.vias_count = 0
        for t in GS.get_tracks(board):
            w = GS.track_get_width(t)
            self.track = min(w, self.track)
            self._tracks_m[w] = self._tracks_m.get(w, 0) + 1
        for via in GS.get_vias(board):
            via_id = (GS.via_get_drill(via), get_via_width(via))
            self._vias[via_id] = self._vias.get(via_id, 0) + 1
            d = adjust_drill(via_id[0])
            oar, oar_ec, d_ec = self.compute_oar(via_id[1], d)
            via_id_ec = (d_ec, via_id[1])
            self._vias_ec[via_id_ec] = self._vias.get(via_id_ec, 0) + 1
            self.oar_vias = min(self.oar_vias, oar)
            self.oar_vias_ec = min(self.oar_vias_ec, oar_ec)
            self._drills_real[d] = self._drills_real.get(d, 0) + 1
            self._drills_ec[d_ec] = self._drills_ec.get(d_ec, 0) + 1
            self.vias_count += 1
            via_t = GS.via_get_type(via)
            if via_t == GS.VIATYPE_THROUGH:
                self.thru_vias_count += 1
            elif not GS.ki10 and via_t == GS.VIATYPE_BLIND_BURIED:
                self.blind_vias_count += 1
            elif GS.ki10 and via_t == GS.VIATYPE_BLIND:
                self.blind_vias_count += 1
            elif GS.ki10 and via_t == GS.VIATYPE_BURIED:
                self.buried_vias_count += 1
            elif via_t == GS.VIATYPE_MICROVIA:
                self.micro_vias_count += 1
        self.track_min = min(self.track_d, self.track)
        ###########################################################
        # Drill (min)
        ###########################################################
        modules = GS.get_modules_board(board)
        self._drills = {}
        self._drills_oval = {}
        self.oar_pads = self.oar_pads_ec = self.pad_drill = self.pad_drill_real = self.pad_drill_real_ec = INF
        self.pad_drill_pth = self.pad_drill_pth_real = INF
        self.pad_drill_npth = self.pad_drill_npth_real = INF
        self.slot_pth = self.slot_npth = INF
        self.top_smd = self.top_tht = self.bot_smd = self.bot_tht = 0
        self.top_smd_dnp = self.top_tht_dnp = self.bot_smd_dnp = self.bot_tht_dnp = 0
        self.top_smd_dnc = self.top_tht_dnc = self.bot_smd_dnc = self.bot_tht_dnc = 0
        self.top_smd_exc = self.top_tht_exc = self.bot_smd_exc = self.bot_tht_exc = 0
        top_layer = GS.F_Cu
        bottom_layer = GS.B_Cu
        npth_attrib = GS.PT_NPTH
        min_oar = GS.from_mm(0.1)
        pad_properties = []
        for m in modules:
            ref = GS.fp_get_reference(m)
            comp = self._comps_hash.get(ref, None) if self._comps and self._comps_hash else None
            layer = GS.fp_get_layer(m)
            if layer == top_layer:
                if self.is_pure_smd(m):
                    self.top_smd += 1
                    if comp:
                        if not comp.included:
                            self.top_smd_exc += 1
                        else:
                            if not comp.fitted:
                                self.top_smd_dnp += 1
                            if comp.fixed:
                                self.top_smd_dnc += 1
                elif self.is_not_virtual(m):
                    self.top_tht += 1
                    if comp:
                        if not comp.included:
                            self.top_tht_exc += 1
                        else:
                            if not comp.fitted:
                                self.top_tht_dnp += 1
                            if comp.fixed:
                                self.top_tht_dnc += 1
            elif layer == bottom_layer:
                if self.is_pure_smd(m):
                    self.bot_smd += 1
                    if comp:
                        if not comp.included:
                            self.bot_smd_exc += 1
                        else:
                            if not comp.fitted:
                                self.bot_smd_dnp += 1
                            if comp.fixed:
                                self.bot_smd_dnc += 1
                elif self.is_not_virtual(m):
                    self.bot_tht += 1
                    if comp:
                        if not comp.included:
                            self.bot_tht_exc += 1
                        else:
                            if not comp.fitted:
                                self.bot_tht_dnp += 1
                            if comp.fixed:
                                self.bot_tht_dnc += 1
            pads = GS.fp_get_pads(m)
            for pad in pads:
                # Pad properties
                p = PadProperty()
                p.fab_property = GS.pad_get_fab_property(pad)
                p.net = GS.pad_get_net_name(pad)
                p.name = ref+'.'+GS.pad_get_number(pad)
                pad_properties.append(p)
                dr = GS.pad_get_drill_size(pad)
                if not dr.x:
                    continue
                self.pad_drill = min(dr.x, self.pad_drill)
                self.pad_drill = min(dr.y, self.pad_drill)
                # Compute the drill size to get it after plating
                is_pth = GS.pad_get_attribute(pad) != npth_attrib
                if is_pth:
                    self.pad_drill_pth = min(dr.x, self.pad_drill_pth)
                    self.pad_drill_pth = min(dr.y, self.pad_drill_pth)
                else:
                    self.pad_drill_npth = min(dr.x, self.pad_drill_npth)
                    self.pad_drill_npth = min(dr.y, self.pad_drill_npth)

                dr_x_real = adjust_drill(dr.x, is_pth, pad)
                dr_y_real = adjust_drill(dr.y, is_pth, pad)
                self.pad_drill_real = min(dr_x_real, self.pad_drill_real)
                self.pad_drill_real = min(dr_y_real, self.pad_drill_real)

                if is_pth:
                    self.pad_drill_pth_real = min(dr_x_real, self.pad_drill_pth_real)
                    self.pad_drill_pth_real = min(dr_y_real, self.pad_drill_pth_real)
                else:
                    self.pad_drill_npth_real = min(dr_x_real, self.pad_drill_npth_real)
                    self.pad_drill_npth_real = min(dr_y_real, self.pad_drill_npth_real)

                if dr.x == dr.y:
                    self._drills[dr.x] = self._drills.get(dr.x, 0) + 1
                    self._drills_real[dr_x_real] = self._drills_real.get(dr_x_real, 0) + 1
                else:
                    if dr.x < dr.y:
                        m = (dr.x, dr.y)
                        d = dr.x
                        d_r = dr_x_real
                    else:
                        m = (dr.y, dr.x)
                        d = dr.y
                        d_r = dr_y_real
                    self._drills_oval[m] = self._drills_oval.get(m, 0) + 1
                    if is_pth:
                        self.slot_pth = min(self.slot_pth, m[0])
                    else:
                        self.slot_npth = min(self.slot_npth, m[0])
                    # print('{} @ {}'.format(dr, pad.GetPosition()))
                    self._drills_real[d_r] = self._drills_real.get(d_r, 0) + 1
                pad_sz = GS.pad_get_size(pad, GS.F_Cu)
                oar_x, oar_ec_x, dr_x_ec = self.compute_oar(pad_sz.x, dr_x_real)
                oar_y, oar_ec_y, dr_y_ec = self.compute_oar(pad_sz.y, dr_y_real)
                dr_ec = min(dr_x_ec, dr_y_ec)
                self._drills_ec[dr_ec] = self._drills_ec.get(dr_ec, 0) + 1
                self.pad_drill_real_ec = min(dr_ec, self.pad_drill_real_ec)
                oar_t = min(oar_x, oar_y)
                oar_ec_t = min(oar_ec_x, oar_ec_y)
                self.analyze_oar(oar_t, oar_ec_t, is_pth, min_oar, pad, dr_x_real, dr_y_real, pad_sz, dr)
        self.slot = min(self.slot_pth, self.slot_npth)
        self._vias_m = sorted(self._vias.keys())
        self._vias_ec_m = sorted(self._vias_ec.keys())
        # Via Pad size
        self.via_pad_d = self._ds.m_ViasMinSize if GS.pn else constraints.min_via_size
        self.via_pad = self._vias_m[0][1] if self._vias_m else INF
        self.via_pad_min = min(self.via_pad_d, self.via_pad)
        # Via Drill size
        self._vias_m = sorted(self._vias.keys())
        min_drill = self._ds.m_MinThroughDrill if GS.pn else constraints.min_through_drill
        self.via_drill_d = min_drill
        self.via_drill = self._vias_m[0][0] if self._vias_m else INF
        self.via_drill_min = min(self.via_drill_d, self.via_drill)
        self.via_drill_real_ec = self.via_drill_ec = self._vias_ec_m[0][0] if self._vias_ec_m else INF
        self.via_drill_ec_min = min(self.via_drill_d, self.via_drill_ec)
        # Via Drill size before platting
        self.via_drill_real_d = adjust_drill(self.via_drill_d)
        self.via_drill_real = adjust_drill(self.via_drill)
        self.via_drill_real_min = adjust_drill(self.via_drill_min)
        self.via_drill_real_ec_min = adjust_drill(self.via_drill_ec_min)
        # Pad Drill
        # No minimum defined (so no _d)
        self.pad_drill_min = min_drill
        self.pad_drill_pth_min = min_drill
        self.pad_drill_npth_min = min_drill
        self.pad_drill_real_min = adjust_drill(min_drill, False)
        self.pad_drill_pth_real_min = adjust_drill(min_drill, True)
        self.pad_drill_npth_real_min = adjust_drill(min_drill, False)
        self.pad_drill_real_ec_min = adjust_drill(min_drill, False)
        # Drill overall
        self.drill_d = min(self.via_drill_d, self.pad_drill)
        self.drill_pth_d = min(self.via_drill_d, self.pad_drill_pth)
        self.drill = min(self.via_drill, self.pad_drill)
        self.drill_pth = min(self.via_drill, self.pad_drill_pth)
        self.drill_npth = self.pad_drill_npth
        self.drill_min = min(self.via_drill_min, self.pad_drill_min)
        self.drill_pth_min = min(self.via_drill_min, self.pad_drill_pth_min)
        self.drill_npth_min = self.pad_drill_npth_min
        # Drill overall size minus 0.1 mm
        self.drill_real_d = min(self.via_drill_real_d, self.pad_drill_real)
        self.drill_pth_real_d = min(self.via_drill_real_d, self.pad_drill_pth_real)
        self.drill_real = min(self.via_drill_real, self.pad_drill_real)
        self.drill_pth_real = min(self.via_drill_real, self.pad_drill_pth_real)
        self.drill_npth_real = self.pad_drill_npth_real
        self.drill_real_min = min(self.via_drill_real_min, self.pad_drill_real_min)
        self.drill_pth_real_min = min(self.via_drill_real_min, self.pad_drill_pth_real_min)
        self.drill_npth_real_min = self.pad_drill_npth_real_min
        self.drill_real_ec_d = min(self.via_drill_real_d, self.pad_drill_real_ec)
        self.drill_real_ec = min(self.via_drill_real_ec, self.pad_drill_real_ec)
        self.drill_real_ec_min = min(self.via_drill_real_ec_min, self.pad_drill_real_ec_min)
        self.top_comp_type = to_smd_tht(self.top_smd, self.top_tht)
        self.bot_comp_type = to_smd_tht(self.bot_smd, self.bot_tht)
        self.top_total = self.top_smd + self.top_tht
        self.top_total_dnp = self.top_smd_dnp + self.top_tht_dnp
        self.top_total_dnc = self.top_smd_dnc + self.top_tht_dnc
        self.top_total_exc = self.top_smd_exc + self.top_tht_exc
        self.bot_total = self.bot_smd + self.bot_tht
        self.bot_total_dnp = self.bot_smd_dnp + self.bot_tht_dnp
        self.bot_total_dnc = self.bot_smd_dnc + self.bot_tht_dnc
        self.bot_total_exc = self.bot_smd_exc + self.bot_tht_exc
        self.total_smd = self.top_smd + self.bot_smd
        self.total_smd_dnp = self.top_smd_dnp + self.bot_smd_dnp
        self.total_smd_dnc = self.top_smd_dnc + self.bot_smd_dnc
        self.total_smd_exc = self.top_smd_exc + self.bot_smd_exc
        self.total_tht = self.top_tht + self.bot_tht
        self.total_tht_dnp = self.top_tht_dnp + self.bot_tht_dnp
        self.total_tht_dnc = self.top_tht_dnc + self.bot_tht_dnc
        self.total_tht_exc = self.top_tht_exc + self.bot_tht_exc
        self.total_all = self.total_tht + self.total_smd
        self.total_all_dnp = self.total_tht_dnp + self.total_smd_dnp
        self.total_all_dnc = self.total_tht_dnc + self.total_smd_dnc
        self.total_all_exc = self.total_tht_exc + self.total_smd_exc
        ###########################################################
        # Vias
        ###########################################################
        if GS.ki10:
            self.micro_vias = YES_NO[GS.global_allow_microvias]
            self.blind_vias = YES_NO[GS.global_allow_blind_vias and GS.global_allow_blind_buried_vias]
            self.buried_vias = YES_NO[GS.global_allow_buried_vias and GS.global_allow_blind_buried_vias]
        elif GS.ki7:
            self.micro_vias = YES_NO[GS.global_allow_microvias]
            self.blind_vias = YES_NO[GS.global_allow_blind_buried_vias]
        else:
            self.micro_vias = YES_NO[self._ds.m_MicroViasAllowed]
            self.blind_vias = YES_NO[self._ds.m_BlindBuriedViaAllowed]
        if self.blind_vias == 'no' and self.blind_vias_count:
            via_name = "Blind" if GS.ki10 else "Buried/blind"
            logger.warning(W_BLINDVIAS+f"{via_name} vias not allowed, but found {self.blind_vias_count}")
        if GS.ki10 and self.buried_vias == 'no' and self.buried_vias_count:
            logger.warning(W_BURIEDVIAS+f"Buried vias not allowed, but found {self.buried_vias_count}")
        if self.micro_vias == 'no' and self.micro_vias_count:
            logger.warning(W_MICROVIAS+f"Micro vias not allowed, but found {self.micro_vias_count}")
        self.uvia_pad = self._ds.m_MicroViasMinSize if GS.pn else constraints.min_microvia_size
        self.uvia_drill = self._ds.m_MicroViasMinDrill if GS.pn else constraints.min_microvia_drill
        via_sizes = GS.get_predefined_via_sizes(board)
        self._vias_defined = set()
        self._via_sizes_sorted = []
        self.oar_vias_d = self.oar_vias_ec_d = INF
        for v in sorted(via_sizes, key=lambda x: (x.m_Diameter, x.m_Drill)):
            d = v.m_Diameter
            h = v.m_Drill
            if not d and not h:
                continue  # KiCad 6
            oar, oar_ec, _ = self.compute_oar(d, adjust_drill(h))
            self.oar_vias_d = min(self.oar_vias_d, oar)
            self.oar_vias_ec_d = min(self.oar_vias_ec_d, oar_ec)
            self._vias_defined.add((h, d))
            self._via_sizes_sorted.append((h, d))
        ###########################################################
        # Outer Annular Ring
        ###########################################################
        self.oar_pads_min = self.oar_pads
        self.oar_d = min(self.oar_vias_d, self.oar_pads)
        self.oar = min(self.oar_vias, self.oar_pads)
        self.oar_min = min(self.oar_d, self.oar)
        self.oar_vias_min = min(self.oar_vias_d, self.oar_vias)
        # Eurocircuits OAR
        self.oar_pads_ec_min = self.oar_pads_ec
        self.oar_ec_d = min(self.oar_vias_ec_d, self.oar_pads_ec)
        self.oar_ec = min(self.oar_vias_ec, self.oar_pads_ec)
        self.oar_ec_min = min(self.oar_ec_d, self.oar_ec)
        self.oar_vias_ec_min = min(self.oar_vias_ec_d, self.oar_vias_ec)
        ###########################################################
        # Eurocircuits class
        # https://www.eurocircuits.com/pcb-design-guidelines-classification/
        ###########################################################
        # Pattern class
        self.pattern_class_min = get_pattern_class(self.track_min, self.clearance, self.oar_ec_min, 'minimum')
        self.pattern_class = get_pattern_class(self.track, self.clearance, self.oar_ec, 'measured', self._ec_pat)
        self.pattern_class_d = get_pattern_class(self.track_d, self.clearance, self.oar_ec_d, 'defined')
        # Drill class
        self.drill_class_min = get_drill_class(self.drill_real_ec_min, 'minimum')
        self.drill_class = get_drill_class(self.drill_real_ec, 'measured', self._ec_drl)
        self.drill_class_d = get_drill_class(self.drill_real_ec_d, 'defined')
        ###########################################################
        # General stats
        ###########################################################
        self._track_sizes = GS.get_predefined_track_widths(board)
        self._tracks_defined = set(self._track_sizes)
        ###########################################################
        # Solder paste stats
        # https://www.indium.com/blog/calculating-solder-paste-usage.php#ixzz246lOB9HY
        # https://github.com/mfussi/kicad-solderpaste-usage
        ###########################################################
        self.paste_pads_front = self.paste_pads_bottom = 0
        self.paste_pads_front_area = self.paste_pads_bottom_area = 0
        for m in modules:
            for pad in GS.fp_get_pads(m):
                on_top = GS.pad_is_on_layer(board, pad, GS.F_Paste)
                on_bottom = GS.pad_is_on_layer(board, pad, GS.B_Paste)
                if not on_top and not on_bottom:
                    continue
                layer = GS.F_Cu if on_top else GS.B_Cu
                shape = GS.pad_get_shape(pad, layer)
                size = GS.pad_get_size(pad, layer)
                if GS.ki9 and GS.pn:
                    # TODO: Not implemented in KiPy (#160)
                    area = GS.to_mm(GS.to_mm(pad.GetEffectivePolygon(layer).Area()))
                elif GS.ki6 and GS.pn:
                    area = GS.to_mm(GS.to_mm(pad.GetEffectivePolygon().Area()))
                elif shape == GS.PSS_CIRCLE:
                    radius = GS.to_mm(size.x/2)
                    area = math.pi*radius*radius
                elif shape == GS.PSS_RECTANGLE:
                    area = GS.to_mm(size.x)*GS.to_mm(size.y)
                elif shape == GS.PSS_OVAL:
                    if size.x > size.y:
                        dia_major = GS.to_mm(size.x)
                        dia_minor = GS.to_mm(size.y)
                    else:
                        dia_major = GS.to_mm(size.y)
                        dia_minor = GS.to_mm(size.x)
                    area = dia_major*dia_minor
                    # Adjust the area, here the dia_minor is the diameter for a circle
                    area -= (1-math.pi/4)*dia_minor*dia_minor
                elif shape == GS.PSS_TRAPEZOID:
                    delta = GS.pad_get_trapezoid_delta(pad, layer)
                    if delta.x:
                        a = GS.to_mm(size.y-delta.y)
                        b = GS.to_mm(size.y+delta.y)
                        h = GS.to_mm(size.x)
                    else:
                        a = GS.to_mm(size.x-delta.x)
                        b = GS.to_mm(size.x+delta.x)
                        h = GS.to_mm(size.y)
                    area = a*b/2*h
                elif shape == GS.PSS_ROUNDRECT:
                    area = GS.to_mm(size.x)*GS.to_mm(size.y)
                    # Adjust the corners area
                    if GS.pn:
                        radius = GS.to_mm(pad.GetRoundRectCornerRadius())
                    else:
                        radius = GS.to_mm(min(size.x, size.y)*GS.pad_get_corner_rounding_ratio(pad, layer))
                    # Taking the 4 corners:
                    # - We computed a square: 2*radius*2*radius = 4*radius
                    # - But we should compute a circle: PI*radius*radius
                    area -= (4-math.pi)*radius*radius
                elif shape == GS.PSS_CHAMFEREDRECT:
                    area = GS.to_mm(size.x)*GS.to_mm(size.y)
                    sz = GS.pad_get_chamfer_ratio(pad, layer)*GS.to_mm(min(size.x, size.y))
                    corners = GS.pad_get_chamfer_positions(pad, layer)
                    n_corners = 1 if corners.top_left else 0
                    n_corners += 1 if corners.top_right else 0
                    n_corners += 1 if corners.bottom_left else 0
                    n_corners += 1 if corners.bottom_right else 0
                    area -= n_corners*sz*sz/2
                elif shape == GS.PSS_CUSTOM and GS.pn:
                    poly = pad.GetCustomShapeAsPolygon()
                    area = GS.to_mm(GS.to_mm(poly.Area()))
                else:
                    logger.warning(f"{W_UNKPADSH}Unknown shape for pad `{GS.pad_get_number(pad)}` of "
                                   f"`{GS.fp_get_reference(m)}` "+get_pad_info(pad))
                if on_top:
                    self.paste_pads_front += 1
                    self.paste_pads_front_area += area
                else:
                    self.paste_pads_bottom += 1
                    self.paste_pads_bottom_area += area
        self._paste_pads_front_vol = self.paste_pads_front_area * self.stencil_thickness
        self._paste_pads_bottom_vol = self.paste_pads_bottom_area * self.stencil_thickness
        amount_of_metal = self.solder_paste_metal_amount/100.0
        # Greely Formula
        self.solder_paste_gravity = ((self.alloy_specific_gravity * self.flux_specific_gravity) /
                                     (((1.0 - amount_of_metal) * self.alloy_specific_gravity) +
                                     (amount_of_metal * self.flux_specific_gravity)))
        self.solder_paste_front = (self._paste_pads_front_vol / 100.0) * self.solder_paste_gravity
        self.solder_paste_bottom = (self._paste_pads_bottom_vol / 100.0) * self.solder_paste_gravity
        self.paste_pads = self.paste_pads_front + self.paste_pads_bottom
        self.paste_pads_area = self.paste_pads_front_area + self.paste_pads_bottom_area
        self.solder_paste = self.solder_paste_front + self.solder_paste_bottom
        ###########################################################
        # Testpoints report
        ###########################################################
        nets = GS.get_nets_by_name(board)
        self.testpoint_pads = 0
        self.total_pads = len(pad_properties)
        nets_with_tp = {}
        for p in pad_properties:
            if p.fab_property == GS.PFP_TESTPOINT:
                self.testpoint_pads += 1
                nets_with_tp[p.net] = nets_with_tp.get(p.net, [])+[p.name]
        self.total_nets = len(nets) - (1 if '' in nets else 0)
        self.nets_with_testpoint = len(nets_with_tp)
        self.testpoint_coverage = (self.nets_with_testpoint/self.total_nets)*100 if self.total_nets else 0
        self._nets_without_testpoint = [str(n) for n in nets.keys() if str(n) and str(n) not in nets_with_tp]
        self._nets_with_tp = nets_with_tp

    def eval_conditional(self, line):
        context = {k: getattr(self, k) for k in dir(self) if k[0] != '_' and not callable(getattr(self, k))}
        res = None
        text = line[2:].strip()
        logger.debug('- Evaluating `{}`'.format(text))
        try:
            res = eval(text, {}, context)
        except Exception as e:
            raise KiPlotConfigurationError('wrong conditional: `{}`\nPython says: `{}`'.format(text, str(e)))
        logger.debug('- Result `{}`'.format(res))
        return res

    def get_kicad_vars(self):
        vars = {}
        vars['KICAD_VERSION'] = 'KiCad E.D.A. '+GS.kicad_version+' + KiBot v'+__version__
        GS.load_pcb_title_block()
        for num in range(9):
            vars['COMMENT'+str(num+1)] = GS.pcb_com[num]
        vars['COMPANY'] = GS.pcb_comp
        vars['ISSUE_DATE'] = GS.pcb_date
        vars['REVISION'] = GS.pcb_rev
        vars['TITLE'] = GS.pcb_title
        vars['FILENAME'] = GS.pcb_basename+'.kicad_pcb'
        return vars

    def do_template(self, template_file, output_file):
        text = ''
        logger.debug("Report template: `{}`".format(template_file))
        # Collect the thing we could expand
        defined = {}
        defined.update(os.environ)
        defined.update(self.get_kicad_vars())
        defined.update(GS.load_pro_variables())
        defined.update(self.__dict__)
        with open(template_file, "rt") as f:
            skip_next = False
            for line in f:
                if skip_next:
                    skip_next = False
                    continue
                done = False
                if line[0] == '#':
                    if line.startswith('#?'):
                        skip_next = not self.eval_conditional(line)
                        done = True
                        line = ''
                    elif ':' in line:
                        context = line[1:].split(':')[0]
                        logger.debug("- Report context: `{}`".format(context))
                        name = 'context_'+context
                        if hasattr(self, name):
                            # Contexts are members called context_*
                            line = getattr(self, name)(line[len(context)+2:])
                            done = True
                        else:
                            raise KiPlotConfigurationError("Unknown context: `{}`".format(context))
                if not done:
                    # Just replace using any data member (_* excluded)
                    line = self.do_replacements(line, defined)
                text += line
        logger.debug("Report output: `{}`".format(output_file))
        if self.to_ascii:
            # PanDoc has problems with this Unicode
            text = text.replace('≥', '>=')
        with open(output_file, "wt") as f:
            f.write(text)

    def expand_converted_output(self, out_dir):
        aux = self._expand_ext
        self._expand_ext = str(self.convert_to)
        res = self._parent.expand_filename(out_dir, self.converted_output)
        self._expand_ext = aux
        return res

    def get_targets(self, out_dir):
        files = [self._parent.expand_filename(out_dir, self.output)]
        if self.do_convert:
            files.append(self.expand_converted_output(out_dir))
        return files

    def convert(self, fname):
        if not self.do_convert:
            return
        command = self.ensure_tool('PanDoc')
        dir_out = os.path.dirname(os.path.abspath(fname))
        out = self.expand_converted_output(dir_out)
        logger.debug('Converting the report to: {}'.format(out))
        resources = '--resource-path='+dir_out
        # Pandoc 2.2.1 doesn't support "--to pdf"
        if not out.endswith('.'+self.convert_to):
            logger.warning(W_WRONGEXT+'The conversion tool detects the output format using the extension')
        cmd = [command, '--from', self.convert_from, resources, fname, '-o', out]
        run_command(cmd)

    def do_collect_images(self, fname):
        """ Collect the PCB layers and schematic prints """
        self._layer_pdfs = []
        self._layer_svgs = []
        self._schematic_pdfs = []
        self._schematic_svgs = []
        split_pdfs = []
        if self.collect_images == 'no' or (self.collect_images == 'auto' and fname.lower().endswith('csv')):
            # If we are generating a CSV we don't need images
            return split_pdfs
        base_dir = os.path.dirname(fname)
        for o in RegOutput.get_outputs():
            dest = None
            if o.type == 'pdf_pcb_print' or o.type == 'pcb_print':
                dest = self._layer_pdfs
            elif o.type == 'svg_pcb_print':
                dest = self._layer_svgs
            elif o.type == 'pdf_sch_print':
                dest = self._schematic_pdfs
            elif o.type == 'svg_sch_print':
                dest = self._schematic_svgs
            if dest is not None:
                if not o._configured:
                    config_output(o)
                if o.type == 'pcb_print' and o.options.format != 'PDF':
                    if o.options.format == 'SVG':
                        dest = self._layer_svgs
                    else:
                        continue
                out_files = o.get_targets(o.expand_dirname(os.path.join(GS.out_dir, o.dir)))
                is_pcb_print_svg = o.type == 'pcb_print' and o.options.format == 'SVG'
                if any(not os.path.isfile(f) for f in out_files):
                    run_output(o)
                if any(not os.path.isfile(f) for f in out_files):
                    missing = [f for f in out_files if not os.path.isfile(f)]
                    raise KiPlotConfigurationError(f'Output `{o}` failed to generate: {missing}')
                for n, of in enumerate(out_files):
                    rel_path = os.path.relpath(of, base_dir)
                    comment = o.comment
                    if is_pcb_print_svg and o.options.pages[n].sheet:
                        comment += ' '+o.options.pages[n].sheet
                    # Split PDFs, otherwise we get the first page
                    if of.endswith('.pdf'):
                        split = split_pdf(of)
                        if len(split) > 1:
                            split_pdfs.extend(split)
                            for pdf_page, pdf_name in enumerate(split):
                                dest.append((os.path.relpath(pdf_name, base_dir), comment+f" page {pdf_page+1}", o.name))
                            continue
                    dest.append((rel_path, comment, o.name))
        self.layer_pdfs = len(self._layer_pdfs) > 0
        self.layer_svgs = len(self._layer_svgs) > 0
        self.schematic_pdfs = len(self._schematic_pdfs) > 0
        self.schematic_svgs = len(self._schematic_svgs) > 0
        return split_pdfs

    def run(self, fname):
        super().run(fname)
        self.pcb_material = GS.global_pcb_material
        self.solder_mask_color = GS.global_solder_mask_color
        self.solder_mask_color_top = GS.global_solder_mask_color_top
        self.solder_mask_color_bottom = GS.global_solder_mask_color_bottom
        self.solder_mask_color_text = to_top_bottom_color(GS.global_solder_mask_color_top, GS.global_solder_mask_color_bottom)
        self.silk_screen_color = GS.global_silk_screen_color
        self.silk_screen_color_top = GS.global_silk_screen_color_top
        self.silk_screen_color_bottom = GS.global_silk_screen_color_bottom
        self.silk_screen_color_text = to_top_bottom_color(GS.global_silk_screen_color_top, GS.global_silk_screen_color_bottom)
        self.pcb_finish = GS.global_pcb_finish
        self.edge_connector = solve_edge_connector(GS.global_edge_connector)
        self.castellated_pads = GS.global_castellated_pads
        self.edge_plating = GS.global_edge_plating
        self.copper_thickness = GS.global_copper_thickness
        self.impedance_controlled = GS.global_impedance_controlled
        self.stackup = 'yes' if GS.stackup else ''
        self._stackup = GS.stackup if GS.stackup else []
        filtered = self.filter_pcb_components()
        self.collect_data(GS.board)
        if filtered:
            self.unfilter_pcb_components()
        split_pdfs = self.do_collect_images(fname)
        self.do_template(self.template, fname)
        self.convert(fname)
        if self.remove_split_pdfs == 'yes' or (self.remove_split_pdfs == 'auto' and self.do_convert):
            for pdf_name in split_pdfs:
                os.remove(pdf_name)


@output_class
class Report(BaseOutput):  # noqa: F821
    """ Design report
        Generates a report about the design.
        Mainly oriented to be sent to the manufacturer or check PCB details.
        You can expand internal values, KiCad text variables and environment
        variables using `${VARIABLE}`.
        You can also use `${V1+V2}` or similar using Python operators """
    def __init__(self):
        super().__init__()
        with document:
            self.options = ReportOptions
            """ *[dict={}] Options for the `report` output """
        self._category = 'PCB/docs'

    @staticmethod
    def get_conf_examples(name: str, layers):
        pandoc = GS.check_tool(name, 'PanDoc')
        gb = {}
        outs = [gb]
        gb['name'] = 'report_simple'
        gb['comment'] = 'Simple design report'
        gb['type'] = name
        gb['output_id'] = '_simple'
        gb['options'] = {'template': 'simple_ASCII'}
        if pandoc:
            gb['options']['do_convert'] = True
        gb = {}
        gb['name'] = 'report_full'
        gb['comment'] = 'Full design report'
        gb['type'] = name
        gb['options'] = {'template': 'full_SVG'}
        if pandoc:
            gb['options']['do_convert'] = True
        outs.append(gb)
        return outs
