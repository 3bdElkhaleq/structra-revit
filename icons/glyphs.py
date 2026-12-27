# -*- coding: utf-8 -*-
"""رسم أيقونة لكل زرار — خطوط مسطحة، كل واحدة مختلفة."""
from iconlib import (canvas, save, L, R, RF, E, EF, A, P, DOT, chevron, SZ)


def g_wall(d):
    L(d, 7, 8, 7, 24); L(d, 13, 8, 13, 24)
    for y in (11, 15, 19, 23):
        L(d, 7, y, 13, y, w=5)
    L(d, 20, 8, 20, 24); L(d, 26, 8, 26, 24)


def g_opening(d):
    L(d, 4, 6, 4, 26); L(d, 10, 6, 10, 26)
    L(d, 10, 6, 26, 6); L(d, 10, 26, 26, 26)
    A(d, 10, 6, 34, 30, 0, 90)


def g_window(d):
    L(d, 3, 8, 3, 24); L(d, 8, 8, 8, 24)
    R(d, 8, 12, 24, 21)
    L(d, 16, 12, 16, 21)
    L(d, 24, 8, 24, 24); L(d, 29, 8, 29, 24)


def g_finish(d):
    R(d, 6, 6, 22, 14)
    L(d, 22, 10, 27, 10)
    L(d, 27, 10, 27, 20)
    L(d, 24, 20, 30, 20)
    L(d, 24, 20, 24, 26)


def g_more(d):
    for cx in (9, 16, 23):
        EF(d, cx, 16, 2.6)
    chevron(d)


def g_grid(d):
    L(d, 6, 6, 6, 26); L(d, 16, 6, 16, 26); L(d, 26, 6, 26, 26)
    L(d, 6, 10, 26, 10); L(d, 6, 22, 26, 22)


def g_levels(d):
    for y in (8, 15, 22):
        L(d, 5, y, 27, y)
        P(d, [(5, y), (8, y - 2.5), (8, y + 2.5)], close=True)


def g_cols_grid(d):
    g_grid(d)
    for x in (6, 16, 26):
        for y in (10, 22):
            RF(d, x - 2.2, y - 2.2, x + 2.2, y + 2.2)


def g_beams_grid(d):
    L(d, 6, 6, 6, 26); L(d, 26, 6, 26, 26)
    RF(d, 4, 13, 28, 19)


def g_slabs_grid(d):
    g_grid(d)
    R(d, 8, 12, 24, 20)


def g_foot_grid(d):
    g_grid(d)
    for x in (6, 26):
        RF(d, x - 3, 7, x + 3, 13)
        RF(d, x - 3, 19, x + 3, 25)


def g_stairs(d):
    P(d, [(5, 26), (5, 20), (11, 20), (11, 14), (17, 14), (17, 8), (25, 8), (25, 26)], close=False)
    L(d, 5, 26, 27, 26)


def g_dwg(d):
    R(d, 5, 5, 23, 27)
    L(d, 12, 12, 12, 22); L(d, 12, 22, 20, 22)
    L(d, 17, 9, 20, 12)


def g_area(d):
    R(d, 5, 6, 27, 26)
    L(d, 5, 26, 27, 6)
    L(d, 9, 10, 13, 10)


def g_tiles(d):
    for x in (5, 16):
        for y in (5, 16):
            R(d, x, y, x + 11, y + 11)


def g_paint(d):
    R(d, 6, 7, 24, 13)
    L(d, 24, 10, 28, 10); L(d, 28, 10, 28, 18)
    L(d, 25, 18, 31, 18)
    L(d, 25, 18, 25, 27)


def g_table(d):
    R(d, 4, 6, 28, 26)
    RF(d, 4, 6, 28, 11)
    L(d, 4, 16, 28, 16); L(d, 4, 21, 28, 21)
    L(d, 12, 11, 12, 26); L(d, 20, 11, 20, 26)


def g_import(d):
    L(d, 16, 5, 16, 19)
    P(d, [(10, 15), (22, 15), (16, 23)], close=True)
    L(d, 5, 26, 27, 26)


def g_excel(d):
    R(d, 4, 5, 22, 27)
    L(d, 9, 12, 17, 20); L(d, 17, 12, 9, 20)
    L(d, 22, 20, 29, 20); P(d, [(26, 16), (26, 24)])


def g_params(d):
    for i, y in enumerate((8, 16, 24)):
        L(d, 4, y, 28, y)
        EF(d, 10 + i * 6, y, 3)


def g_bbs(d):
    R(d, 4, 5, 28, 27)
    RF(d, 4, 5, 28, 10)
    for x in (10, 16, 22):
        L(d, x, 10, x, 27)
    for y in (15, 20):
        L(d, 4, y, 28, y)


def g_cut(d):
    L(d, 3, 20, 29, 20)
    L(d, 12, 9, 12, 26); L(d, 20, 9, 20, 26)
    P(d, [(6, 9), (10, 13)]); P(d, [(10, 9), (6, 13)])


def g_details(d):
    E(d, 14, 14, 8)
    L(d, 20, 20, 27, 27)


def g_sections(d):
    R(d, 5, 5, 27, 27)
    L(d, 5, 16, 27, 16)
    L(d, 16, 5, 16, 27)
    EF(d, 16, 16, 1.8)


def g_layout(d):
    R(d, 4, 4, 15, 15); R(d, 17, 4, 28, 15)
    R(d, 4, 17, 15, 28); R(d, 17, 17, 28, 28)


def g_sheet(d):
    P(d, [(6, 4), (20, 4), (26, 10), (26, 28), (6, 28)], close=True)
    P(d, [(20, 4), (20, 10), (26, 10)])


def g_titleblock(d):
    R(d, 4, 5, 28, 27)
    R(d, 15, 18, 28, 27)
    L(d, 15, 22, 28, 22)


def g_barmark(d):
    L(d, 5, 22, 23, 22)
    E(d, 25, 10, 5)
    L(d, 20, 15, 15, 22)


def g_fab(d):
    P(d, [(6, 22), (6, 10), (24, 10)])
    L(d, 6, 26, 26, 26)
    L(d, 24, 6, 24, 14)


def g_rebar(d):
    for y in (8, 15, 22):
        L(d, 4, y, 28, y)
    for x in (9, 16, 23):
        DOT(d, x, 8, 1.8)


def g_footing(d):
    R(d, 5, 12, 27, 26)
    for x in (9, 14, 19, 24):
        L(d, x, 12, x, 26)


def g_footing2(d):
    R(d, 3, 12, 14, 26); R(d, 18, 12, 29, 26)
    L(d, 14, 19, 18, 19)


def g_raft(d):
    R(d, 3, 9, 29, 27)
    for x in (9, 15, 21, 27):
        L(d, x, 9, x, 27)
    L(d, 3, 18, 29, 18)


def g_mieda(d):
    R(d, 3, 14, 29, 22)
    L(d, 3, 18, 29, 18)


def g_column(d):
    R(d, 10, 4, 22, 28)
    for x in (13.5, 18.5):
        L(d, x, 6, x, 26)


def g_beam(d):
    R(d, 3, 11, 29, 22)
    L(d, 3, 15, 29, 15); L(d, 3, 18, 29, 18)


def g_slab(d):
    R(d, 3, 12, 29, 21)
    L(d, 8, 14, 8, 19); L(d, 16, 14, 16, 19); L(d, 24, 14, 24, 19)


def g_slab_flat(d):
    R(d, 3, 12, 29, 21)
    for x in (6, 26):
        RF(d, x - 2, 9, x + 2, 24)


def g_slab_hollow(d):
    R(d, 3, 11, 29, 22)
    for x in (9, 16, 23):
        E(d, x, 16.5, 3)


def g_stairs2(d):
    P(d, [(4, 26), (4, 20), (10, 20), (10, 14), (16, 14), (16, 8), (26, 8)])
    L(d, 4, 26, 28, 26)
    L(d, 24, 4, 24, 12)


def g_cantilever(d):
    L(d, 4, 6, 4, 26)
    for y in (9, 13, 17, 21):
        L(d, 4, y, 9, y - 3)
    RF(d, 9, 13, 28, 19)


def g_retaining(d):
    L(d, 8, 4, 8, 28); L(d, 8, 24, 28, 24)
    for x in (13, 18, 23):
        P(d, [(x, 20), (x - 2, 24), (x + 2, 24)], close=True)


def g_formwork(d):
    R(d, 4, 6, 28, 16)
    L(d, 8, 16, 4, 26); L(d, 16, 16, 12, 26); L(d, 24, 16, 20, 26)


def g_cert(d):
    R(d, 4, 4, 22, 28)
    for y in (11, 16, 21):
        L(d, 8, y, 18, y)
    E(d, 24, 22, 5)
    L(d, 21, 22, 23, 24); L(d, 23, 24, 27, 19)


def g_contract(d):
    L(d, 3, 27, 29, 27)
    RF(d, 6, 14, 12, 27)
    RF(d, 14, 8, 20, 27)
    RF(d, 22, 18, 28, 27)


def g_sub(d):
    E(d, 11, 10, 4)
    A(d, 3, 15, 19, 31, 180, 360)
    RF(d, 20, 16, 24, 26); RF(d, 26, 10, 30, 26)


def g_company(d):
    R(d, 3, 10, 14, 28)
    R(d, 16, 5, 29, 28)
    for y in (14, 19, 24):
        L(d, 6, y, 11, y)
        L(d, 19, y, 26, y)


def g_ir(d):
    R(d, 5, 4, 23, 28)
    P(d, [(9, 17), (12, 21), (19, 12)])


def g_material(d):
    R(d, 6, 12, 26, 27)
    P(d, [(6, 12), (16, 5), (26, 12)])
    L(d, 16, 5, 16, 12)


def g_rfi(d):
    R(d, 4, 4, 22, 28)
    A(d, 9, 8, 17, 16, 180, 20)
    DOT(d, 13, 20, 1.8)


def g_daily(d):
    R(d, 5, 7, 27, 27)
    L(d, 5, 13, 27, 13)
    L(d, 11, 4, 11, 9); L(d, 21, 4, 21, 9)
    EF(d, 16, 20, 2.4)


def g_weekly(d):
    R(d, 4, 7, 28, 27)
    L(d, 4, 13, 28, 13)
    for x in (9, 14, 19, 24):
        L(d, x, 16, x, 24)


def g_revisions(d):
    A(d, 5, 5, 27, 27, 40, 330)
    P(d, [(25, 4), (27, 11), (20, 9)], close=True)


def g_ifc(d):
    P(d, [(16, 4), (27, 10), (16, 16), (5, 10)], close=True)
    L(d, 5, 10, 5, 22); L(d, 27, 10, 27, 22)
    P(d, [(5, 22), (16, 28), (27, 22)])
    L(d, 16, 16, 16, 28)


def g_time(d):
    E(d, 13, 13, 8)
    L(d, 13, 13, 13, 8); L(d, 13, 13, 18, 13)
    E(d, 24, 23, 4)


def g_bcf(d):
    P(d, [(4, 6), (28, 6), (28, 20), (14, 20), (8, 26), (8, 20), (4, 20)], close=True)
    L(d, 9, 11, 23, 11); L(d, 9, 16, 18, 16)


def g_custom(d):
    P(d, [(11, 8), (4, 16), (11, 24)])
    P(d, [(21, 8), (28, 16), (21, 24)])
    L(d, 17, 6, 15, 26)


def g_sheets(d):
    R(d, 4, 8, 24, 28)
    P(d, [(8, 8), (8, 4), (28, 4), (28, 24), (24, 24)])


def g_reports(d):
    R(d, 4, 8, 20, 28)
    for y in (13, 17, 21):
        L(d, 8, y, 16, y)
    E(d, 23, 20, 5)
    L(d, 23, 20, 23, 16); L(d, 23, 20, 27, 20)


GLYPHS = {
    "reports": g_reports,
    "wall": g_wall, "opening": g_opening, "window": g_window, "finish": g_finish,
    "more": g_more, "grid": g_grid, "levels": g_levels, "cols_grid": g_cols_grid,
    "beams_grid": g_beams_grid, "slabs_grid": g_slabs_grid, "foot_grid": g_foot_grid,
    "stairs": g_stairs, "dwg": g_dwg, "area": g_area, "tiles": g_tiles, "paint": g_paint,
    "table": g_table, "import": g_import, "excel": g_excel, "params": g_params,
    "bbs": g_bbs, "cut": g_cut, "details": g_details, "sections": g_sections,
    "layout": g_layout, "sheet": g_sheet, "titleblock": g_titleblock, "barmark": g_barmark,
    "fab": g_fab, "rebar": g_rebar, "footing": g_footing, "footing2": g_footing2,
    "raft": g_raft, "mieda": g_mieda, "column": g_column, "beam": g_beam, "slab": g_slab,
    "slab_flat": g_slab_flat, "slab_hollow": g_slab_hollow, "stairs2": g_stairs2,
    "cantilever": g_cantilever, "retaining": g_retaining, "formwork": g_formwork,
    "cert": g_cert, "contract": g_contract, "sub": g_sub, "company": g_company,
    "ir": g_ir, "material": g_material, "rfi": g_rfi, "daily": g_daily, "weekly": g_weekly,
    "revisions": g_revisions, "ifc": g_ifc, "time": g_time, "bcf": g_bcf,
    "custom": g_custom, "sheets": g_sheets,
}


def make(kind, path):
    im, d = canvas()
    GLYPHS[kind](d)
    save(im, path)
    return path
