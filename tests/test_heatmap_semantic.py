"""Тесты семантической салентности для тепловой карты."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from src.verification.heatmap_semantic import build_semantic_saliency_map


def test_line_propagation_boosts_weak_word_on_same_line() -> None:
    parsed = {
        "amount": "5000",
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (400, 200),
                    "ocr_data": {
                        "text": ["Статус", "zzz"],
                        "conf": [92, 18],
                        "left": [10, 200],
                        "top": [30, 30],
                        "width": [80, 50],
                        "height": [18, 18],
                        "block_num": [0, 0],
                        "par_num": [0, 0],
                        "line_num": [3, 3],
                    },
                }
            ]
        },
    }
    sal, stats = build_semantic_saliency_map(parsed, 400, 200)
    assert sal is not None
    assert sal.shape == (200, 400)
    y0, y1 = 30, 48
    x_lo, x_hi = 200, 260
    region = sal[y0:y1, x_lo:x_hi]
    assert float(np.max(region)) > 0.35
    assert isinstance(stats, dict)


def test_image_size_scaling_not_max_bbox() -> None:
    """При image_size шире max bbox слова не должны сжиматься к углу из-за max_x/max_y."""
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (500, 300),
                    "ocr_data": {
                        "text": ["Банк"],
                        "conf": [85],
                        "left": [400],
                        "top": [250],
                        "width": [60],
                        "height": [20],
                        "block_num": [0],
                        "par_num": [0],
                        "line_num": [0],
                    },
                }
            ]
        }
    }
    sal, _stats = build_semantic_saliency_map(parsed, 500, 300)
    assert sal is not None
    assert float(np.max(sal)) > 0
    yy, xx = np.unravel_index(int(np.argmax(sal)), sal.shape)
    assert xx > 350
    assert yy > 200


def test_visual_row_unifies_two_columns_different_tesseract_lines() -> None:
    """Лейбл и значение на одной визуальной строке, но разные line_num — оба «горячие»."""
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (400, 200),
                    "ocr_data": {
                        "text": ["Статус", "Выполнено"],
                        "conf": [88, 22],
                        "left": [12, 260],
                        "top": [44, 46],
                        "width": [70, 110],
                        "height": [20, 20],
                        "block_num": [0, 0],
                        "par_num": [0, 0],
                        "line_num": [1, 2],
                    },
                }
            ]
        },
    }
    sal, _stats = build_semantic_saliency_map(parsed, 400, 200)
    assert sal is not None
    left = sal[44:64, 12:82]
    right = sal[44:64, 260:370]
    assert float(np.max(left)) > 0.25
    assert float(np.max(right)) > 0.25
    assert abs(float(np.max(left)) - float(np.max(right))) < 0.35


def test_split_phone_tokens_merged_salience(tmp_path: Path) -> None:
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (500, 120),
                    "ocr_data": {
                        "text": ["+7", "950", "4185255"],
                        "conf": [78, 80, 82],
                        "left": [40, 58, 82],
                        "top": [50, 50, 50],
                        "width": [18, 24, 72],
                        "height": [18, 18, 18],
                        "block_num": [0, 0, 0],
                        "par_num": [0, 0, 0],
                        "line_num": [0, 0, 0],
                    },
                }
            ]
        },
    }
    img = Image.new("RGB", (500, 120), (255, 255, 255))
    img.save(tmp_path / "p.png")
    sal, _stats = build_semantic_saliency_map(parsed, 500, 120, raster_path=tmp_path / "p.png")
    assert sal is not None
    core = sal[50:68, 45:150]
    assert float(np.max(core)) > 0.45
    assert float(np.percentile(core, 30)) > 0.2


def test_overlay_noise_token_rejects_gapset_and_debug_markers() -> None:
    from src.verification.heatmap_semantic import _is_overlay_noise_token

    assert _is_overlay_noise_token("TARGET:FAKE_PROOF_FONTS_NOT_MATCH")
    assert _is_overlay_noise_token("  TARGET:FAKE_PROOF_FONTS_NOT_MATCH  ")
    assert _is_overlay_noise_token("modified document test overlay")
    assert not _is_overlay_noise_token("Сумма")
    assert not _is_overlay_noise_token("Озон банк")


def test_stamp_red_blob_in_roi(tmp_path: Path) -> None:
    w, h = 320, 240
    img = Image.new("RGB", (w, h), (250, 250, 250))
    dr = ImageDraw.Draw(img)
    dr.ellipse([220, 180, 300, 230], fill=(200, 40, 40))
    p = tmp_path / "stamp.png"
    img.save(p)
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (w, h),
                    "ocr_data": {
                        "text": [],
                        "conf": [],
                        "left": [],
                        "top": [],
                        "width": [],
                        "height": [],
                    },
                }
            ]
        },
    }
    sal, stats = build_semantic_saliency_map(parsed, w, h, raster_path=p)
    assert sal is not None
    assert stats.get("stamp_layer") is True
    assert stats.get("stamp_red") is True
    corner = sal[int(0.75 * h) :, int(0.6 * w) :]
    assert float(np.max(corner)) > 0.15


def test_gapset_target_split_tokens_skipped() -> None:
    """OCR режет TARGET:FAKE_PROOF_… на части — строка не должна давать saliency выше нормального текста."""
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (720, 220),
                    "ocr_data": {
                        "text": ["TARGET:", "FAKE_PROOF_WRONG", "_LOGO_POSITION", "Сумма"],
                        "conf": [93, 92, 88, 87],
                        "left": [24, 110, 280, 520],
                        "top": [18, 18, 18, 140],
                        "width": [76, 180, 200, 100],
                        "height": [24, 24, 24, 24],
                        "block_num": [0, 0, 0, 0],
                        "par_num": [0, 0, 0, 0],
                        "line_num": [0, 0, 0, 4],
                    },
                }
            ]
        },
    }
    sal, _stats = build_semantic_saliency_map(parsed, 720, 220)
    assert sal is not None
    gap = sal[18:42, 24:120]
    ok = sal[140:164, 520:620]
    assert float(np.max(gap)) < float(np.max(ok)) * 0.55


def test_debug_overlay_phrase_split_tokens_skipped() -> None:
    """OCR режет MODIFIED DOCUMENT TEST OVERLAY по словам — строка целиком исключается из saliency."""
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (640, 200),
                    "ocr_data": {
                        "text": ["MODIFIED", "DOCUMENT", "TEST", "OVERLAY", "Перевод"],
                        "conf": [92, 91, 90, 89, 88],
                        "left": [20, 120, 220, 310, 480],
                        "top": [15, 15, 15, 15, 120],
                        "width": [90, 90, 70, 90, 120],
                        "height": [22, 22, 22, 22, 22],
                        "block_num": [0, 0, 0, 0, 0],
                        "par_num": [0, 0, 0, 0, 0],
                        "line_num": [0, 0, 0, 0, 5],
                    },
                }
            ]
        },
    }
    sal, _stats = build_semantic_saliency_map(parsed, 640, 200)
    assert sal is not None
    dbg = sal[15:37, 20:120]
    ok = sal[120:142, 480:600]
    assert float(np.max(dbg)) < float(np.max(ok)) * 0.55


def test_stamp_blue_blob_in_corner(tmp_path: Path) -> None:
    """Синяя круглая печать (как у Яндекс Банка) в правом нижнем углу."""
    w, h = 320, 240
    img = Image.new("RGB", (w, h), (252, 252, 252))
    dr = ImageDraw.Draw(img)
    dr.ellipse([215, 175, 305, 228], fill=(32, 72, 200))
    p = tmp_path / "stamp_blue.png"
    img.save(p)
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (w, h),
                    "ocr_data": {
                        "text": [],
                        "conf": [],
                        "left": [],
                        "top": [],
                        "width": [],
                        "height": [],
                    },
                }
            ]
        },
    }
    sal, stats = build_semantic_saliency_map(parsed, w, h, raster_path=p)
    assert sal is not None
    assert stats.get("stamp_layer") is True
    assert stats.get("stamp_blue") is True
    corner = sal[int(0.72 * h) :, int(0.55 * w) :]
    assert float(np.max(corner)) > 0.12


def test_stamp_blue_rectangle_bottom_left_detected(tmp_path: Path) -> None:
    """Синяя печать левее старого roi_corner (x < 0.46w) — должна попасть в расширенный ROI."""
    w, h = 400, 280
    img = Image.new("RGB", (w, h), (252, 252, 252))
    dr = ImageDraw.Draw(img)
    dr.rectangle([35, 215, 150, 268], fill=(30, 78, 205))
    p = tmp_path / "stamp_blue_left.png"
    img.save(p)
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (w, h),
                    "ocr_data": {
                        "text": [],
                        "conf": [],
                        "left": [],
                        "top": [],
                        "width": [],
                        "height": [],
                    },
                }
            ]
        },
    }
    sal, stats = build_semantic_saliency_map(parsed, w, h, raster_path=p)
    assert sal is not None
    assert stats.get("stamp_blue") is True
    assert stats.get("stamp_layer") is True
    left = sal[int(0.72 * h) :, 20:180]
    assert float(np.max(left)) > 0.1


def test_zero_conf_stamp_word_gets_nonzero_saliency() -> None:
    """conf=0 на хвосте печати (как у Tesseract в рамках) — токен остаётся и тянется по визуальному ряду."""
    h, w = 800, 600
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (w, h),
                    "ocr_data": {
                        "text": ["Простая", "электронная", "проверена"],
                        "conf": [88, 72, 0],
                        "left": [40, 150, 360],
                        "top": [650, 648, 650],
                        "width": [100, 180, 130],
                        "height": [24, 24, 24],
                        "block_num": [0, 0, 0],
                        "par_num": [0, 0, 0],
                        "line_num": [9, 9, 9],
                    },
                }
            ]
        },
    }
    sal, _stats = build_semantic_saliency_map(parsed, w, h)
    assert sal is not None
    tail = sal[650:674, 350:520]
    assert float(np.max(tail)) > 0.12


def test_low_conf_huge_bbox_filtered_top_not_bottom() -> None:
    """Низкий conf + огромный bbox: вверху отсекаем, внизу (печать) — оставляем."""
    h, w = 400, 500
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (w, h),
                    "ocr_data": {
                        "text": ["NOISE_TOP", "STAMP_OK"],
                        "conf": [12, 12],
                        "left": [10, 40],
                        "top": [5, 280],
                        "width": [480, 400],
                        "height": [360, 110],
                        "block_num": [0, 0],
                        "par_num": [0, 0],
                        "line_num": [0, 20],
                    },
                }
            ]
        },
    }
    sal, _stats = build_semantic_saliency_map(parsed, w, h)
    assert sal is not None
    top_region = sal[5:200, 10:200]
    bottom = sal[340:380, 50:200]
    assert float(np.max(bottom)) > 0.05
    assert float(np.max(top_region)) < float(np.max(bottom)) * 0.35


def test_formal_doc_keyword_boosts_title_word() -> None:
    """Ключевые слова формального документа (заявл…) повышают салентность заголовка."""
    h, w = 600, 800
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (w, h),
                    "ocr_data": {
                        "text": ["ЗАЯВЛЕНИЕ", "прочий"],
                        "conf": [55, 55],
                        "left": [200, 200],
                        "top": [80, 200],
                        "width": [200, 100],
                        "height": [28, 28],
                        "block_num": [0, 0],
                        "par_num": [0, 0],
                        "line_num": [1, 5],
                    },
                }
            ]
        },
    }
    sal, _stats = build_semantic_saliency_map(parsed, w, h)
    assert sal is not None
    title = sal[80:108, 200:400]
    other = sal[200:228, 200:300]
    assert float(np.max(title)) > float(np.max(other)) * 1.15
