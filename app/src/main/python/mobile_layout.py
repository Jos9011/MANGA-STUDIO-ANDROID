"""
mobile_layout.py - Conferência final da diagramação no celular (v1.0.17, layout_guard do PC v0.8.12).

O diagramador do celular centralizava o bloco na caixa que a IA Vision devolve. Quando a caixa estava
deslocada ou o balão é estreito, linhas encostavam no contorno ou saíam da página. Aqui o bloco já
quebrado é conferido na página LIMPA (antes de qualquer texto ser escrito): layout_guard desloca o bloco
o mínimo, ou refaz a quebra mais estreita, para nenhuma linha tocar o contorno nem sair da página.
Fundo escuro ou desenho (a limpeza não achou um balão claro): só garante que fica dentro da página.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import numpy as np

import layout_guard


def page_gray(img_pil):
    """Página em tons de cinza (uint8) para as medidas. Chamar ANTES de escrever qualquer texto."""
    return np.asarray(img_pil.convert("L"))


def is_light_box(gray, box):
    """True se a área segura é um balão claro (aí vale conferir o contorno)."""
    ih, iw = gray.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, x1 = max(0, x0), min(iw, x1)
    y0, y1 = max(0, y0), min(ih, y1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return False
    return float(np.median(gray[y0:y1, x0:x1])) >= layout_guard.LIGHT_THR


def guard(gray, draw, cx, start_y, fitted, box, refit=None):
    """Devolve (cx, start_y, font, lines, line_h, estado). Em erro, devolve o cálculo original."""
    font, lines, line_h = fitted

    def width_of(line, f):
        bb = draw.textbbox((0, 0), line, font=f)
        return bb[2] - bb[0]

    check = is_light_box(gray, box)
    try:
        return layout_guard.guard_block(gray, cx, start_y, fitted, width_of,
                                        refit=refit if check else None, check_ink=check,
                                        y_top=box[1], y_bot=box[3])
    except Exception as e:  # noqa: BLE001 - nunca derruba a página
        print(f"[!] Conferência da diagramação falhou ({type(e).__name__}); mantendo o cálculo antigo.")
        return cx, start_y, font, lines, line_h, "erro"
