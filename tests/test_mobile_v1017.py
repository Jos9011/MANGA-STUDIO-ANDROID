"""
tests/test_mobile_v1017.py - v1.0.17: o que veio do PC v0.8.5–v0.8.12 para o celular.
Falha passageira x cota, conferência da diagramação (layout_guard), revisor por página e leitor seguro.
Nada sai para a internet (IA e esperas simuladas).
Regra de Ouro: Coeso, desacoplado e estritamente < 300 linhas.
"""

import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app", "src", "main", "python")))

import mobile_config
import mobile_drive_helper
import mobile_ficha
import mobile_layout
import mobile_page_retry
import mobile_revisor
import mobile_translator
import mobile_typesetter
import quota_wait
from mobile_server import app

CX, CY, RX, RY = 300, 400, 110, 70


class TestTransientErrors(unittest.TestCase):
    def test_classifies_network_and_server_errors(self):
        tr = mobile_page_retry.is_transient_error
        self.assertTrue(tr("Falha em todas as chaves Groq (m): Groq conexão: read timed out"))
        self.assertTrue(tr("Groq 503: busy | Falha em todas as chaves Gemini (g): Gemini 500: internal"))
        self.assertFalse(tr("Groq 503: busy | Gemini bloqueou a página (SAFETY)."))
        self.assertFalse(tr("Gemini 400: invalid argument"))
        self.assertFalse(tr(""))

    def test_retries_after_short_wait_then_gives_up(self):
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("Groq conexão: timed out")
            return 7
        state, msgs = {}, []
        with mock.patch.object(mobile_page_retry.time, "sleep") as sl, \
                mock.patch.object(quota_wait, "wait_for_quota") as qw:
            self.assertEqual(mobile_page_retry.run_with_waits(flaky, {}, state, msgs.append), 7)
            qw.assert_not_called()
        self.assertTrue(sl.called)
        self.assertTrue(any("não é cota" in m for m in msgs))

        def always_down():
            raise RuntimeError("Gemini 502: bad gateway")
        with mock.patch.object(mobile_page_retry.time, "sleep"):
            with self.assertRaises(RuntimeError):
                mobile_page_retry.run_with_waits(always_down, {}, {}, lambda m: None)

    def test_skip_option_still_does_not_wait_for_quota(self):
        def no_quota():
            raise RuntimeError("Gemini 429: quota exceeded")
        with mock.patch.object(quota_wait, "wait_for_quota") as qw:
            with self.assertRaises(RuntimeError):
                mobile_page_retry.run_with_waits(no_quota, {"quota_fallback": "skip"}, {}, lambda m: None)
        qw.assert_not_called()


def _balloon_page():
    img = Image.new("RGB", (600, 800), "white")
    ImageDraw.Draw(img).ellipse((CX - RX, CY - RY, CX + RX, CY + RY), outline=(0, 0, 0), width=3)
    return img


def _text_pixels(before, after):
    a = np.asarray(before.convert("L")).astype(int)
    b = np.asarray(after.convert("L")).astype(int)
    ys, xs = np.where((a - b) > 60)
    return xs, ys


class TestLayoutGuard(unittest.TestCase):
    TEXT = "ESTA FALA AQUI É UM POUCO LONGA PARA ESTE BALÃO"
    BOX = (250, 355, 470, 445)  # caixa da IA deslocada para a direita: passa do contorno

    def _render(self, with_guard):
        page = _balloon_page()
        before = page.copy()
        gray = mobile_layout.page_gray(page) if with_guard else None
        out = mobile_typesetter.render_dialogue_balloon(page, self.TEXT, *self.BOX, gray=gray)
        xs, ys = _text_pixels(before, out)
        inside = ((xs - CX) / (RX - 4.0)) ** 2 + ((ys - CY) / (RY - 4.0)) ** 2 < 1.0
        return len(xs), int((~inside).sum())

    def test_text_stays_inside_the_contour(self):
        n_old, out_old = self._render(False)
        self.assertGreater(out_old, 0, "sem a conferência o texto encostava/saía do contorno")
        n_new, out_new = self._render(True)
        self.assertGreater(n_new, 0)
        self.assertEqual(out_new, 0)

    def test_dark_area_only_keeps_inside_page(self):
        page = Image.new("RGB", (400, 300), (40, 40, 40))
        gray = mobile_layout.page_gray(page)
        self.assertFalse(mobile_layout.is_light_box(gray, (10, 10, 200, 100)))
        mobile_typesetter.render_dialogue_balloon(page, "FALA NA BORDA DA PÁGINA", 330, 20, 420, 80, gray=gray)


class TestRevisor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _fake_chat(self, messages, cfg, max_tokens=1500, groq_model=None):
        system = messages[0]["content"]
        if "REVISOR" in system:
            return '{"itens":[{"id":1,"sugestao":"Bom dia!","motivo":"tinha japonês"}]}'
        return '{"itens":[{"id":1,"final":"Bom dia!"}]}'

    def test_fixes_flagged_bubble_and_respects_chapter_limit(self):
        state = {"revisor_dir": os.path.join(self.tmp, ".revisor")}
        cfg = {"revisor_max_baloes": 1}
        regions = [((0, 0, 200, 100), "おはよう!", "おはよう"), ((0, 0, 200, 100), "Tudo bem?", "元気?")]
        with mock.patch.object(mobile_ficha, "chat_text", side_effect=self._fake_chat) as chat:
            out = mobile_revisor.review_page(regions, cfg, state, 1, 800, notify=lambda m: None)
            self.assertEqual(out[0][1], "Bom dia!")
            self.assertEqual(out[1][1], "Tudo bem?")
            self.assertEqual(chat.call_count, 2)  # revisor + escritor
            regions2 = [((0, 0, 200, 100), "こんばんは", "こんばんは")]
            out2 = mobile_revisor.review_page(regions2, cfg, state, 2, 800, notify=lambda m: None)
            self.assertEqual(out2[0][1], "こんばんは")  # limite do capítulo já usado
            self.assertEqual(chat.call_count, 2)

    def test_disabled_and_errors_never_break(self):
        regions = [((0, 0, 200, 100), "おはよう", "おはよう")]
        with mock.patch.object(mobile_ficha, "chat_text") as chat:
            self.assertEqual(mobile_revisor.review_page(regions, {"revisor": False}, {}, 1, 800), regions)
            chat.assert_not_called()
        with mock.patch.object(mobile_ficha, "chat_text", side_effect=RuntimeError("rede")):
            self.assertEqual(mobile_revisor.review_page(regions, {}, {}, 1, 800, notify=lambda m: None)[0][1],
                             "おはよう")

    def test_estimate_max_chars_grows_with_box(self):
        small = mobile_revisor.estimate_max_chars((0, 0, 120, 60), 800)
        big = mobile_revisor.estimate_max_chars((0, 0, 360, 240), 800)
        self.assertLess(small, big)


class TestPageSmoke(unittest.TestCase):
    """process_single_page com a IA simulada: revisor e conferência da diagramação rodam de verdade."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.src = os.path.join(self.tmp, "Obra Ch.1")
        os.makedirs(self.src)
        _balloon_page().save(os.path.join(self.src, "01.png"))
        self.cfg = {"gemini_api_keys": ["AIza-teste"], "output_dir": os.path.join(self.tmp, "out"),
                    "max_image_dim": 600}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_translate_folder_with_revisor_and_guard(self):
        bubble = {"original": "おはよう", "translation": "おはよう!", "box_2d": [355, 250, 445, 470]}
        with mock.patch.object(mobile_config, "load_config", return_value=self.cfg), \
                mock.patch.object(mobile_ficha, "load_chapter_ficha", return_value=None), \
                mock.patch.object(mobile_ficha, "update_after_chapter", return_value=False), \
                mock.patch.object(mobile_translator, "call_vision_api", return_value=[bubble]), \
                mock.patch.object(mobile_ficha, "chat_text", side_effect=TestRevisor._fake_chat.__get__(self)), \
                mock.patch.object(mobile_layout.layout_guard, "guard_block",
                                  wraps=mobile_layout.layout_guard.guard_block) as guard:
            res = mobile_translator.translate_manga_folder(self.src)
        self.assertEqual((res["translated"], res["failed"]), (1, 0))
        self.assertTrue(guard.called)
        self.assertTrue(os.path.isdir(os.path.join(res["output"], ".revisor")))


class TestReaderSecurity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.folder = os.path.join(self.tmp, "Obra <img src=x onerror=alert(1)>")
        os.makedirs(self.folder)
        Image.new("RGB", (20, 20), "white").save(os.path.join(self.folder, "01 a.jpg"))
        with open(os.path.join(self.folder, "leitor.html"), "w", encoding="utf-8") as f:
            f.write("<script>fetch('/api/config')</script>")
        with open(os.path.join(self.folder, "evil.svg"), "w", encoding="utf-8") as f:
            f.write("<svg onload='alert(1)'/>")
        self.mid = "testhash1017"
        mobile_drive_helper.MANGA_PATH_CACHE[self.mid] = self.folder
        self.client = app.test_client()

    def tearDown(self):
        mobile_drive_helper.MANGA_PATH_CACHE.pop(self.mid, None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_reader_is_regenerated_and_escaped(self):
        r = self.client.get(f"/read/{self.mid}/")
        body = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("fetch('/api/config')", body)
        self.assertNotIn("<img src=x", body)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", body)
        self.assertIn('src="01%20a.jpg"', body)

    def test_only_images_served_with_sandbox(self):
        self.assertEqual(self.client.get(f"/read/{self.mid}/evil.svg").status_code, 404)
        self.assertEqual(self.client.get(f"/read/{self.mid}/../x.jpg").status_code, 404)
        r = self.client.get(f"/read/{self.mid}/01 a.jpg")
        self.assertEqual(r.status_code, 200)
        self.assertIn("sandbox", r.headers.get("Content-Security-Policy", ""))
        self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")


if __name__ == "__main__":
    unittest.main()
