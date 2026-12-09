"""
mobile_revisor.py - Revisor da tradução no celular (v1.0.17, Fase 3 do PC v0.8.11).

No PC o revisor roda uma vez por capítulo, antes da diagramação. No celular cada página é lida, traduzida e
diagramada de uma vez, então aqui ele roda POR PÁGINA, entre a limpeza dos balões e a escrita do texto:
  1. revisor_regras.scan marca os balões com problema (sem gastar cota);
  2. revisor_llm.review: o revisor sugere e o escritor decide, com a Ficha da Obra (mesmo código do PC);
  3. a nova versão só entra se resolver problema sem criar outro.
O limite "revisor_max_baloes" (30) vale para o capítulo inteiro. Qualquer erro é engolido.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os

import ficha_obra
import lider_capitulo
import mobile_ficha
import revisor_llm
import revisor_regras

CHAR_W = 0.68      # largura média de uma letra maiúscula da Anime Ace em relação ao tamanho da fonte
LINE_H = 1.22


def estimate_max_chars(box, page_w):
    """Quantos caracteres cabem no balão com a letra padrão do diagramador do celular."""
    x0, y0, x1, y1 = box
    fs = max(16, min(30, int(round(page_w * 0.021))))
    per_line = max(1, int((x1 - x0) * 0.92 / (fs * CHAR_W)))
    lines = max(1, int((y1 - y0) * 0.92 / (fs * LINE_H)))
    return max(4, per_line * lines)


def _clean(text):
    t = str(text or "").strip().strip('"“”').strip()
    return "" if len(t) > 400 else t


def review_page(regions, cfg, state, page_num, page_w, notify=None):
    """regions: [(box, tradução, original)]. Devolve a lista com as traduções aceitas pelo revisor."""
    try:
        return _review(regions, cfg, state, page_num, page_w, notify)
    except Exception as e:  # noqa: BLE001 - o revisor nunca quebra a tradução
        print(f"[!] [Revisor] Página {page_num} ignorada ({type(e).__name__}: {e}).")
        return regions


def _review(regions, cfg, state, page_num, page_w, notify):
    if not regions or not revisor_llm.enabled(cfg):
        return regions
    ficha = (state.get("ficha_ctx") or {}).get("ficha")
    items = [{"orig": orig, "trans": trans, "max_chars": estimate_max_chars(box, page_w), "page": page_num}
             for box, trans, orig in regions if str(orig or "").strip()]
    flagged = revisor_regras.scan(items, ficha, ficha_obra.mentions, ficha_obra.normalize_key)
    cache_dir = state.get("revisor_dir") or ""
    seen = revisor_llm.load_state(cache_dir) if cache_dir else {}
    flagged = [it for it in flagged if seen.get(it["orig"]) != (it.get("trans") or "")]
    if not flagged:
        return regions
    log = notify or print
    used = int(state.get("_revisor_used", 0))
    room = max(0, revisor_llm._max_items(cfg) - used)
    if room <= 0:
        if not state.get("_revisor_full"):
            state["_revisor_full"] = True
            log("Revisor: limite de balões do capítulo atingido (revisor_max_baloes); seguindo sem revisar.")
        return regions
    flagged = flagged[:room]
    state["_revisor_used"] = used + len(flagged)
    log(f"Revisor: página {page_num}, {len(flagged)} balão(ões) com problema ({revisor_regras.summary(flagged)}).")

    model = cfg.get("revisor_model") or cfg.get("lider_model") or lider_capitulo.DEFAULT_LEADER_MODEL

    def reviewer_call(messages, max_tokens):
        return mobile_ficha.chat_text(messages, cfg, max_tokens=max_tokens, groq_model=model)

    def writer_call(messages, max_tokens):
        return mobile_ficha.chat_text(messages, cfg, max_tokens=max_tokens)

    by_orig = {it["orig"]: it for it in flagged}

    def recheck(orig, text):
        return revisor_regras.check_bubble(orig, text, by_orig[orig].get("max_chars"), ficha,
                                           ficha_obra.mentions, ficha_obra.normalize_key)

    block_fn = (lambda texts: ficha_obra.build_prompt_block(ficha, texts)) if ficha else None
    accepted, report = revisor_llm.review(flagged, reviewer_call, writer_call, lambda o, t: _clean(t),
                                          recheck, block_fn, log=print)
    for orig in report.pop("vistos", []):
        seen[orig] = accepted.get(orig, by_orig[orig].get("trans") or "")
    if cache_dir:
        revisor_llm.save_state(cache_dir, seen)
    if accepted:
        log(f"Revisor: página {page_num}, {len(accepted)} balão(ões) corrigido(s).")
    return [(box, accepted.get(str(orig or "").strip(), trans), orig) for box, trans, orig in regions]


def state_dir(output_folder):
    """Pasta oculta dentro da saída (não entra no CBZ, no leitor nem na lista de páginas)."""
    return os.path.join(output_folder, ".revisor")
