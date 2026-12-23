# -*- coding: utf-8 -*-
# Copyright (c) 2020-2026 Salvador E. Tropea
# Copyright (c) 2020-2026 Instituto Nacional de Tecnología Industrial
# License: GPL-3.0
# Project: KiBot (formerly KiPlot)
# Initial `kicad-cli` code by Claude Sonnet 5.6 Medium
import os
from .pre_base import BasePreFlight
from .gs import GS
from .kiplot import run_command
from .misc import PDF_PCB_PRINT, KICAD_VERSION_7_0_1, MISSING_TOOL, W_DEPR, W_NOLAYERS
from .out_base import VariantOptions
from .macros import macros, document, output_class  # noqa: F401
from .drill_marks import add_drill_marks, DRILL_MARKS_MAP
from .layer import Layer
from . import log

logger = log.get_logger()


class Any_PCB_PrintOptions(VariantOptions):
    def __init__(self):
        with document:
            self.output_name = None
            """ {output} """
            self.scaling = 1.0
            """ *Scale factor (0 means autoscaling) """
            self.plot_sheet_reference = True
            """ *Include the title-block """
            self.monochrome = False
            """ Print in black and white """
            self.separated = False
            """ *Print layers in separated pages.
                For SVG on KiCad 11 and newer one file is generated for each layer """
            self.mirror = False
            """ Print mirrored (X axis inverted) """
            self.hide_excluded = False
            """ Hide components in the Fab layer that are marked as excluded by a variant.
                Affected by global options """
            self.title = ''
            """ Text used to replace the sheet title. %VALUE expansions are allowed.
                If it starts with `+` the text is concatenated """
            self.force_edge_cuts = True
            """ Used to disable the edge cuts included on all pages """
            self.color_theme = '_builtin_classic'
            """ Selects the color theme.
                To use the KiCad 6 default colors select `_builtin_default`.
                Usually user colors are stored as `user`, but you can give it another name """
        add_drill_marks(self)
        super().__init__()
        self.get_targets = self._get_targets

    def config(self, parent):
        super().config(parent)
        self.drill_marks = DRILL_MARKS_MAP[self.drill_marks]

    def filter_components(self):
        if not self.will_filter_pcb_components() and self.title == '':
            return GS.pcb_file
        self.filter_pcb_components()
        self.set_title(self.title)
        # Save the PCB to a temporal dir
        fname, pcb_dir = self.save_tmp_dir_board('pdf_pcb_print')
        self.restore_title()
        self.unfilter_pcb_components()
        self._files_to_remove.append(pcb_dir)
        return fname

    def _is_split_svg(self):
        """ SVG has no multi-page support, so with kicad-cli we generate one file per layer """
        return GS.ki11 and self.separated and self._expand_ext == 'svg'

    @staticmethod
    def _split_name(output, layer):
        base, ext = os.path.splitext(output)
        return f'{base}-{layer.suffix}{ext}'

    def _get_targets(self, out_dir):
        targets = super()._get_targets(out_dir)
        if self._is_split_svg():
            return [self._split_name(targets[0], la) for la in self._layers]
        return targets

    def _cli_base_cmd(self, svg):
        cmd = [GS.kicad_cli, 'pcb', 'export', 'svg' if svg else 'pdf',
               '--drill-shape-opt', str(self.drill_marks),
               '--scale', str(self.scaling)]
        # PDF excludes the title block by default, SVG includes it
        if svg:
            if not self.plot_sheet_reference:
                cmd.append('--exclude-drawing-sheet')
        elif self.plot_sheet_reference:
            cmd.append('--include-border-title')
        if self.monochrome:
            cmd.append('--black-and-white')
        if self.mirror:
            cmd.append('--mirror')
        # Without --theme KiCad uses the editor's current theme, so we always specify it
        if self.color_theme:
            cmd.extend(['--theme', self.color_theme])
        if BasePreFlight.get_option('check_zone_fills'):
            cmd.append('--check-zones')
        self.add_kicad_cli_variant(cmd)
        return cmd

    def run_cli(self, output, svg):
        board_name = self.filter_components()
        os.makedirs(os.path.dirname(output), exist_ok=True)
        base_cmd = self._cli_base_cmd(svg)
        layers = [la.layer for la in self._layers]
        edge = ['Edge.Cuts'] if self.force_edge_cuts and 'Edge.Cuts' not in layers else []

        if self._is_split_svg():
            # One run for each layer, so we control the file names
            for la in self._layers:
                page = [la.layer]
                if la.layer != 'Edge.Cuts':
                    page.append('Edge.Cuts')
                run_command(base_cmd + ['--mode-single', '--layers', ','.join(page),
                                        '--output', self._split_name(output, la), board_name])
            return

        if self.separated:
            # One PDF, one page for each layer. The edge is included in all pages
            mode = ['--mode-multipage', '--common-layers', 'Edge.Cuts', '--layers', ','.join(layers)]
        else:
            mode = ['--mode-single', '--layers', ','.join(reversed(layers+edge))]
        run_command(base_cmd + mode + ['--output', output, board_name])

    def run_kiauto(self, output, svg):
        if GS.ki7 and GS.kicad_version_n < KICAD_VERSION_7_0_1 and self.scaling != 0 and self.scaling != 1.0:
            GS.exit_with_error("Scaled printing is broken in KiCad 7.0.0\n"
                               "Please upgrade KiCad to 7.0.1 or newer", MISSING_TOOL)
        command = self.ensure_tool('KiAuto')
        # Output file name
        cmd = [command, 'export', '--output_name', output]
        if BasePreFlight.get_option('check_zone_fills'):
            cmd.append('-f')
        cmd.extend(['--scaling', str(self.scaling), '--pads', str(self.drill_marks)])
        if not self.plot_sheet_reference:
            cmd.append('--no-title')
        if self.monochrome:
            cmd.append('--monochrome')
        if self.separated:
            cmd.append('--separate')
        if self.mirror:
            cmd.append('--mirror')
        if self.color_theme != '_builtin_classic' and self.color_theme:
            cmd.extend(['--color_theme', self.color_theme])
        if svg:
            cmd.append('--svg')
        board_name = self.filter_components()
        cmd.extend([board_name, os.path.dirname(output)])
        # Add the extra options before the layers (so the output dir is the last option)
        cmd = self.add_extra_options(cmd)
        # Add the layers
        cmd.extend([la.layer for la in self._layers])
        if GS.ki6 and self.force_edge_cuts and not self.separated:
            cmd.append('Edge.Cuts')
        # Execute it
        self.exec_with_retry(cmd, PDF_PCB_PRINT)

    def run(self, output, svg=False):
        super().run(self._layers)
        logger.warning(W_DEPR+'The `pdf_pcb_print` and `svg_pcb_print` outputs are deprecated, use `pcb_print` instead')
        if self._parent.layers == ['all'] and not self._parent.get_user_defined('layers'):
            logger.warning(W_NOLAYERS+f'No layers specified for `{self._parent.name}`, including `all`')
        if GS.ki11:
            self.run_cli(output, svg)
        else:
            self.run_kiauto(output, svg)

    def set_layers(self, layers):
        layers = Layer.solve(layers)
        self._layers = layers
        self._expand_id = '+'.join([la.suffix for la in layers])
