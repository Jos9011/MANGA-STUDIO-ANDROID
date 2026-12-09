"""
mobile_page_retry.py - Decide o que fazer quando a IA Vision falha numa página (v1.0.17).

Cota esgotada (429/quota) -> espera a cota renovar (quota_wait), como antes.
Falha passageira (sem conexão, timeout, servidor 5xx) -> antes a página ficava no idioma original na hora;
agora espera 1 min e tenta de novo, no máximo MAX_SHORT_WAITS vezes seguidas (mesma ideia da v0.8.6 do PC:
falha de rede não é falta de cota). Página recusada ou resposta ruim -> segue sem esperar.
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import math
import re
import time

import quota_wait

QUOTA_HINTS = ("429", "quota", "rate limit", "rate_limit", "resource_exhausted", "too many requests", "limit exceeded")
_TRANSIENT_HINTS = ("conexão", "connection", "timed out", "timeout", "temporarily", "unavailable", "overloaded")
_SERVER_CODE = re.compile(r"\b(5\d\d|408)\b")
SHORT_WAIT = 60
MAX_SHORT_WAITS = 3
STEP = 30


def is_quota_error(err):
    """Todas as IAs falharam por cota/limite (e não por página recusada ou resposta ruim)."""
    low = str(err).lower()
    return any(h in low for h in QUOTA_HINTS)


def is_transient_error(err):
    """True só se TODOS os provedores falharam por rede/servidor (o erro junta cada um com ' | ')."""
    parts = [p.strip().lower() for p in str(err or "").split(" | ") if p.strip()]
    if not parts:
        return False
    return all(any(h in p for h in _TRANSIENT_HINTS) or _SERVER_CODE.search(p) for p in parts)


def short_wait(state, reason, sleep=None, interval=SHORT_WAIT, step=STEP):
    """Espera curta avisando na tela. O aviso passa pelo hook de progresso, onde o botão Parar é conferido."""
    sleep = sleep or time.sleep
    hook = state.get("_progress_hook")
    print(f"[*] IA instável agora ({reason or 'rede/servidor'}). Não é falta de cota; tentando de novo.")
    remaining = interval
    while remaining > 0:
        if hook:
            hook(f"Sem resposta da IA (rede ou servidor, não é cota): tentando de novo em {math.ceil(remaining)} s.")
        chunk = min(step, remaining)
        sleep(chunk)
        remaining -= chunk


def run_with_waits(attempt_fn, cfg, state, notify):
    """Chama attempt_fn() até dar certo, esperando cota ou instabilidade conforme o erro."""
    attempt, short = 0, 0
    while True:
        try:
            result = attempt_fn()
            return result
        except Exception as e:
            state["_progress_hook"] = notify
            skip = str(cfg.get("quota_fallback", "wait")).lower() in ("skip", "google")
            if is_quota_error(e):
                if skip or not quota_wait.should_wait(cfg, state):
                    raise
                # 1ª espera curta (pode ser só o limite por minuto); depois, de 10 em 10 minutos
                quota_wait.wait_for_quota(state, str(e)[:160], interval=60 if attempt == 0 else quota_wait.INTERVAL)
                attempt += 1
            elif is_transient_error(e) and short < MAX_SHORT_WAITS:
                short += 1
                short_wait(state, str(e)[:160])
            else:
                raise
