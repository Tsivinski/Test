"""Критерии повторной генерации explainability_data / тепловых карт для существующих документов."""

from __future__ import annotations

from src.models import Document

_OVERLAY_VERSION_RGBA = 5


def document_needs_explainability_refresh(document: Document, *, force: bool = False) -> bool:
    """
    Определяет, нужно ли снова прогнать CheckVerificationPipeline для обновления XAI.

    - Старый формат: непустые ``regions`` без ``attention_overlay_base64`` (ложные полосы с кодами
      вердиктов) — нужно пересчитать.
    - Есть PNG overlay, но без ``heatmap_overlay_version`` >= 5 (устаревший формат маски / семантика) —
      пересчитать.
    - Уже есть overlay версии 5 — не трогаем (кроме ``force``).
    - Новый формат без overlay: ``regions == []``, объект explainability непустой — не гоняем
      повторно (правила-only / нет растра для карты).
    - Нет explainability или ``regions`` отсутствуют/битые — пересчитать.
    """
    if force:
        return True

    data = document.explainability_data if isinstance(document.explainability_data, dict) else {}
    overlay = data.get("attention_overlay_base64")
    if isinstance(overlay, str) and overlay.strip():
        ver = data.get("heatmap_overlay_version")
        if ver is None or (isinstance(ver, int) and ver < _OVERLAY_VERSION_RGBA):
            return True
        return False

    regions = data.get("regions")
    if isinstance(regions, list) and len(regions) > 0:
        return True

    if not data:
        return True

    if isinstance(regions, list) and len(regions) == 0:
        return False

    # regions отсутствует или не список — пересчитать
    return True
